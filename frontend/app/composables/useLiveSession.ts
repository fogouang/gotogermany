/**
 * useLiveSession.ts
 * ==================
 * Owns the WebSocket connection to the live_session audio-bridge
 * endpoint (examinateur réel, pas d'IA) and the client-side state
 * machine that mirrors LiveSessionStatus on the backend.
 *
 * Unlike useSprechenSession, there is no turn-taking state
 * (agent_speaking / student_turn) — audio flows both ways
 * continuously once the session is "live", exactly like a normal
 * phone call. Capture starts when we enter "live" and stops when we
 * leave it.
 *
 * Audio capture/playback is deliberately NOT implemented here — it's
 * injected via the same shape as SprechenAudioIO (audioIO.ts), so the
 * existing mic/playback implementation is reused as-is.
 *
 * Chat : relais texte brut, PAS de persistance côté backend. Un message
 * envoyé est ajouté localement tout de suite (pas d'écho serveur).
 *
 * Mode groupe : plusieurs participants distants. Chacun a sa propre file
 * audio et son propre lecteur vidéo (createPeerAudio / createPeerVideo),
 * identifiés par leur slot. En groupe, le backend préfixe chaque frame
 * binaire d'1 octet de slot ; en solo, rien ne change.
 */

import { computed, ref, shallowRef, type Ref } from "vue";
import type {
  LiveChatMessage,
  LiveParticipant,
  LiveSessionConnectionStatus,
  LiveSessionOutboundEvent,
  LiveSessionRole,
  PreparationStartedEvent,
} from "#shared/liveSessionWebSocketTypes"; // ADJUST if the real path differs
import type { LiveVideoCapture, LiveVideoPlayback } from "./useLiveVideo";

export type { LiveSessionConnectionStatus, LiveSessionRole };
export type ChatMessage = LiveChatMessage;

// Préfixe d'un octet sur chaque message binaire envoyé, pour distinguer
// audio et vidéo dans le même flux WebSocket.
const MESSAGE_TYPE_AUDIO = 0;
const MESSAGE_TYPE_VIDEO = 1;

const EXAMINER_SLOT = 0;

function withTypePrefix(type: number, bytes: Uint8Array): Uint8Array {
  const out = new Uint8Array(bytes.length + 1);
  out[0] = type;
  out.set(bytes, 1);
  return out;
}

// Combien de temps sans dépasser le seuil avant de considérer que la
// personne a arrêté de parler.
const SPEAKING_DECAY_MS = 400;

// Amplitude RMS (0-1) au-dessus de laquelle on considère qu'il y a de la voix.
const SPEAKING_RMS_THRESHOLD = 0.02;

// Porte de bruit : sous ce seuil, le paquet n'est pas transmis du tout.
const NOISE_GATE_RMS_THRESHOLD = 0.006;

/** Calcule le niveau RMS (0-1) d'un chunk audio PCM16 brut. */
function pcm16RmsLevel(bytes: Uint8Array): number {
  const pcm16 = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 2);
  if (pcm16.length === 0) return 0;
  let sumSquares = 0;
  for (let i = 0; i < pcm16.length; i++) {
    const normalized = pcm16[i]! / 0x8000;
    sumSquares += normalized * normalized;
  }
  return Math.sqrt(sumSquares / pcm16.length);
}

export interface LiveSessionAudioIO {
  startCapture(onChunk: (bytes: Uint8Array) => void): Promise<void>;
  stopCapture(): void;
  playChunk(bytes: Uint8Array): void;
  stopPlayback(): void;
}

/** File de lecture audio d'UN participant distant. */
export interface PeerAudioOutput {
  playChunk(bytes: Uint8Array): void;
  stopPlayback(): void;
}

export interface UseLiveSessionOptions {
  liveSessionId: string;
  role: LiveSessionRole;
  wsBaseUrl: string;
  /** Capture micro locale. Sert aussi de lecture si createPeerAudio est absent. */
  audioIO: LiveSessionAudioIO;
  accessToken: string;
  videoCapture?: LiveVideoCapture;
  /** Lecteur vidéo unique (solo). En groupe, utiliser createPeerVideo. */
  videoPlayback?: LiveVideoPlayback;
  /** Une file audio par participant distant (indispensable en groupe,
   * sinon les voix s'enchaînent dans la même file et se hachent). */
  createPeerAudio?: () => PeerAudioOutput;
  /** Un lecteur vidéo par participant distant. */
  createPeerVideo?: () => LiveVideoPlayback;
  createWebSocket?: (url: string) => WebSocket;
}

interface PeerMedia {
  audio: PeerAudioOutput;
  video: LiveVideoPlayback | null;
  videoEl: HTMLVideoElement | null;
}

export function useLiveSession(options: UseLiveSessionOptions) {
  const status: Ref<LiveSessionConnectionStatus> = ref("idle");
  const preparationInfo = shallowRef<PreparationStartedEvent | null>(null);
  const peerLeft = ref(false);
  const errorMessage = ref<string | null>(null);
  const chatMessages = ref<LiveChatMessage[]>([]);

  // ── Participants ──
  const participants = ref<LiveParticipant[]>([]);
  const isGroup = ref(false);
  const mySlot = computed(() => {
    if (options.role === "examiner") return EXAMINER_SLOT;
    return participants.value.find((p) => p.live_session_id === options.liveSessionId)?.slot ?? 1;
  });
  const iAmReady = computed(
    () => participants.value.find((p) => p.slot === mySlot.value)?.ready ?? false,
  );
  // En solo, les frames n'ont pas de slot : elles viennent forcément de l'autre partie
  const soloPeerSlot = options.role === "student" ? EXAMINER_SLOT : 1;

  function patchParticipant(slot: number, patch: Partial<LiveParticipant>): void {
    participants.value = participants.value.map((p) => (p.slot === slot ? { ...p, ...patch } : p));
  }

  // Flux caméra local, exposé une fois getUserMedia terminé (plus de sondage côté page)
  const localVideoStream = shallowRef<MediaStream | null>(null);

  // ── Indicateurs de parole ──
  const localSpeaking = ref(false);
  const speakingSlots = ref<number[]>([]);
  const peerSpeaking = computed(() => speakingSlots.value.length > 0);
  let localSpeakingTimer: ReturnType<typeof setTimeout> | null = null;
  const peerSpeakingTimers = new Map<number, ReturnType<typeof setTimeout>>();

  function markLocalSpeaking(): void {
    localSpeaking.value = true;
    if (localSpeakingTimer) clearTimeout(localSpeakingTimer);
    localSpeakingTimer = setTimeout(() => {
      localSpeaking.value = false;
    }, SPEAKING_DECAY_MS);
  }

  function clearPeerSpeaking(slot: number): void {
    const timer = peerSpeakingTimers.get(slot);
    if (timer) clearTimeout(timer);
    peerSpeakingTimers.delete(slot);
    speakingSlots.value = speakingSlots.value.filter((s) => s !== slot);
  }

  function markPeerSpeaking(slot: number): void {
    if (!speakingSlots.value.includes(slot)) {
      speakingSlots.value = [...speakingSlots.value, slot];
    }
    const existing = peerSpeakingTimers.get(slot);
    if (existing) clearTimeout(existing);
    peerSpeakingTimers.set(
      slot,
      setTimeout(() => clearPeerSpeaking(slot), SPEAKING_DECAY_MS),
    );
  }

  function resetSpeakingIndicators(): void {
    if (localSpeakingTimer) clearTimeout(localSpeakingTimer);
    localSpeakingTimer = null;
    localSpeaking.value = false;
    peerSpeakingTimers.forEach((timer) => clearTimeout(timer));
    peerSpeakingTimers.clear();
    speakingSlots.value = [];
  }

  // ── Lecture par participant distant ──
  const peers = new Map<number, PeerMedia>();

  function getPeer(slot: number): PeerMedia {
    let peer = peers.get(slot);
    if (!peer) {
      peer = {
        audio: options.createPeerAudio?.() ?? options.audioIO,
        video: options.createPeerVideo?.() ?? options.videoPlayback ?? null,
        videoEl: null,
      };
      peers.set(slot, peer);
    }
    return peer;
  }

  function stopPeer(slot: number): void {
    const peer = peers.get(slot);
    if (!peer) return;
    peer.audio.stopPlayback();
    peer.video?.stop();
    peers.delete(slot);
    clearPeerSpeaking(slot);
  }

  function stopAllPeers(): void {
    for (const slot of [...peers.keys()]) stopPeer(slot);
    options.audioIO.stopPlayback();
    options.videoPlayback?.stop();
  }

  /** Branche le lecteur vidéo d'un participant sur sa balise <video>.
   * Idempotent : ne recrée pas le flux si la balise n'a pas changé. */
  function attachPeerVideo(slot: number, el: HTMLVideoElement | null): void {
    if (!el) return;
    const peer = getPeer(slot);
    if (peer.videoEl === el) return;
    peer.videoEl = el;
    peer.video?.attach(el);
  }

  // ── Médias locaux ──
  function startLocalMedia(): void {
    options.audioIO
      .startCapture((chunk) => {
        const level = pcm16RmsLevel(chunk);
        if (level > SPEAKING_RMS_THRESHOLD) markLocalSpeaking();
        if (level < NOISE_GATE_RMS_THRESHOLD) return;
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(withTypePrefix(MESSAGE_TYPE_AUDIO, chunk) as BufferSource);
        }
      })
      .catch((err) => {
        console.error("Mic capture failed:", err);
        status.value = "error";
        errorMessage.value = "Impossible d'accéder au microphone. Vérifiez les permissions.";
      });

    if (options.videoCapture) {
      const capture = options.videoCapture;
      capture
        .startCapture((chunk) => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(withTypePrefix(MESSAGE_TYPE_VIDEO, new Uint8Array(chunk)) as BufferSource);
          }
        })
        .then(() => {
          localVideoStream.value = capture.getLocalStream();
        })
        .catch((err) => {
          // La vidéo est optionnelle : un échec caméra ne fait jamais tomber l'audio.
          console.error("Video capture failed:", err);
        });
    }
  }

  function stopLocalMedia(): void {
    options.audioIO.stopCapture();
    options.videoCapture?.stopCapture();
    localVideoStream.value = null;
  }

  const createWs = options.createWebSocket ?? ((url: string) => new WebSocket(url));
  let ws: WebSocket | null = null;
  let sessionEndedCleanly = false;

  function endLocally(): void {
    peerLeft.value = true;
    sessionEndedCleanly = true;
    status.value = "ended";
    resetSpeakingIndicators();
    stopLocalMedia();
    stopAllPeers();
  }

  function handlePeerLeft(role?: LiveSessionRole, slot?: number): void {
    if (slot !== undefined) {
      patchParticipant(slot, { connected: false, ready: false });
      stopPeer(slot);
    }
    // Ancien backend (sans role) ou départ de l'examinateur : fin pour tous
    if (role === undefined || role === "examiner") {
      endLocally();
      return;
    }
    // Un candidat part : rien à faire pour les autres candidats.
    if (options.role !== "examiner") return;
    // Côté examinateur : en solo c'est la fin ; en groupe, seulement si
    // plus aucun candidat n'est connecté pendant le live.
    if (!isGroup.value) {
      endLocally();
      return;
    }
    const someoneLeft = participants.value.some((p) => p.role === "student" && p.connected);
    if (status.value === "live" && !someoneLeft) endLocally();
  }

  function handleTextMessage(raw: string): void {
    let msg: LiveSessionOutboundEvent;
    try {
      msg = JSON.parse(raw);
    } catch {
      return;
    }

    switch (msg.type) {
      case "preparation_started":
        preparationInfo.value = msg;
        status.value = "preparing";
        break;

      case "participants":
        participants.value = msg.participants;
        isGroup.value = msg.is_group;
        for (const p of msg.participants) {
          if (!p.connected && p.slot !== mySlot.value) stopPeer(p.slot);
        }
        break;

      case "student_ready":
        patchParticipant(msg.slot, { ready: true });
        break;

      case "live_started":
        if (status.value === "live") break; // renvoi (connexion tardive) : déjà en cours
        preparationInfo.value = null;
        status.value = "live";
        startLocalMedia();
        break;

      case "chat_message":
        chatMessages.value.push({
          text: msg.text,
          from: msg.from,
          slot: msg.slot ?? (msg.from === "examiner" ? EXAMINER_SLOT : soloPeerSlot),
          at: Date.now(),
        });
        break;

      case "peer_left":
        handlePeerLeft(msg.role, msg.slot);
        break;
    }
  }

  function handleBinaryMessage(data: ArrayBuffer): void {
    if (status.value !== "live") return;

    const view = new Uint8Array(data);
    let offset = 0;
    let slot = soloPeerSlot;
    if (isGroup.value) {
      if (view.length < 2) return;
      slot = view[0]!;
      offset = 1;
    }
    if (view.length < offset + 1) return;

    const messageType = view[offset];
    const payload = data.slice(offset + 1);
    const peer = getPeer(slot);

    if (messageType === MESSAGE_TYPE_VIDEO) {
      peer.video?.pushChunk(payload);
      return;
    }

    const bytes = new Uint8Array(payload);
    if (pcm16RmsLevel(bytes) > SPEAKING_RMS_THRESHOLD) markPeerSpeaking(slot);
    peer.audio.playChunk(bytes);
  }

  function connect(): void {
    if (ws) return;
    status.value = "connecting";
    errorMessage.value = null;
    peerLeft.value = false;
    sessionEndedCleanly = false;
    chatMessages.value = [];
    participants.value = [];
    isGroup.value = false;

    const socket = createWs(
      `${options.wsBaseUrl}/ws/${options.liveSessionId}/${options.role}?token=${encodeURIComponent(options.accessToken)}`,
    );
    socket.binaryType = "arraybuffer";

    socket.onmessage = (event: MessageEvent) => {
      if (typeof event.data === "string") handleTextMessage(event.data);
      else handleBinaryMessage(event.data as ArrayBuffer);
    };

    socket.onerror = () => {
      status.value = "error";
      errorMessage.value = "Connection error";
    };

    socket.onclose = (event: CloseEvent) => {
      stopLocalMedia();
      stopAllPeers();
      resetSpeakingIndicators();
      if (!sessionEndedCleanly) {
        status.value = "error";
        errorMessage.value = errorMessage.value ?? `Connexion interrompue (code ${event.code}).`;
      } else {
        status.value = "ended";
      }
      ws = null;
    };

    ws = socket;
  }

  /** Candidat uniquement, pendant la préparation. */
  function sendReadyToStart(): void {
    if (options.role !== "student") return;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    if (status.value !== "preparing") return;
    ws.send(JSON.stringify({ type: "ready_to_start" }));
  }

  /** Examinateur uniquement : démarre sans attendre tous les candidats. */
  function sendStartLive(): void {
    if (options.role !== "examiner") return;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    if (status.value === "live" || status.value === "ended") return;
    ws.send(JSON.stringify({ type: "start_live" }));
  }

  function sendChatMessage(text: string): void {
    const trimmed = text.trim();
    if (!trimmed) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ type: "chat_message", text: trimmed }));
    chatMessages.value.push({ text: trimmed, from: options.role, slot: mySlot.value, at: Date.now() });
  }

  function endSession(): void {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    sessionEndedCleanly = true;
    ws.send(JSON.stringify({ type: "end_session" }));
  }

  function disconnect(): void {
    stopLocalMedia();
    stopAllPeers();
    resetSpeakingIndicators();
    ws?.close();
    ws = null;
  }

  return {
    // state
    status,
    preparationInfo,
    peerLeft,
    errorMessage,
    localSpeaking,
    peerSpeaking,
    speakingSlots,
    chatMessages,
    participants,
    isGroup,
    mySlot,
    iAmReady,
    localVideoStream,
    // actions
    connect,
    sendReadyToStart,
    sendStartLive,
    sendChatMessage,
    endSession,
    disconnect,
    attachPeerVideo,
  };
}