/**
 * useLiveRoom.ts
 * ===============
 * Tout ce que les deux salles live (candidat et examinateur) faisaient en
 * double : création des flux audio/vidéo, connexion, micro et caméra,
 * chrono du direct, compte à rebours de prépa, compteur de messages non lus.
 * Les pages ne gardent que leur mise en page.
 */
import { computed, onBeforeUnmount, ref, watch } from "vue";
import type { LiveParticipant, LiveSessionRole } from "#shared/liveSessionWebSocketTypes";
import { createBrowserAudioIO } from "./audioIO";
import { createLiveVideoCapture, createLiveVideoPlayback } from "./useLiveVideo";
import { useLiveSession } from "./useLiveSession";

// Voix humaine à humaine : même taux en capture et en lecture, sinon la voix
// rejouée est accélérée.
const SAMPLE_RATE = 16000;

function formatClock(totalSeconds: number): string {
  const m = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const s = String(totalSeconds % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export function useLiveRoom(options: { liveSessionId: string; role: LiveSessionRole }) {
  const config = useRuntimeConfig();
  const tokenCookie = useCookie("access_token");
  const apiBase = String(config.public.apiBaseUrl || "http://localhost:8001");

  const audioIO = createBrowserAudioIO({ captureSampleRate: SAMPLE_RATE, playbackSampleRate: SAMPLE_RATE });
  const videoCapture = createLiveVideoCapture();

  const live = useLiveSession({
    liveSessionId: options.liveSessionId,
    role: options.role,
    wsBaseUrl: `${apiBase.replace(/^http/, "ws")}/api/v1/live-session`,
    accessToken: tokenCookie.value ?? "",
    audioIO,
    videoCapture,
    // Une file audio et un lecteur vidéo par participant distant
    createPeerAudio: () =>
      createBrowserAudioIO({ captureSampleRate: SAMPLE_RATE, playbackSampleRate: SAMPLE_RATE }),
    createPeerVideo: () => createLiveVideoPlayback(),
  });

  // ── Micro / caméra ──
  const micEnabled = ref(true);
  const cameraEnabled = ref(true);

  function applyCamera() {
    live.localVideoStream.value?.getVideoTracks().forEach((track) => {
      track.enabled = cameraEnabled.value;
    });
  }

  function toggleMic() {
    micEnabled.value = !micEnabled.value;
    audioIO.getLocalStream()?.getAudioTracks().forEach((track) => {
      track.enabled = micEnabled.value;
    });
  }

  function toggleCamera() {
    cameraEnabled.value = !cameraEnabled.value;
    applyCamera();
  }

  // Caméra coupée avant que le flux existe : appliqué dès qu'il est prêt
  watch(live.localVideoStream, applyCamera);

  // ── Participants ──
  const remoteParticipants = computed<LiveParticipant[]>(() => {
    const others = live.participants.value.filter((p) => p.slot !== live.mySlot.value && p.connected);
    if (others.length || live.participants.value.length) return others;
    // Filet de sécurité si la liste n'est pas encore arrivée
    const peerIsExaminer = options.role === "student";
    return [
      {
        slot: peerIsExaminer ? 0 : 1,
        role: peerIsExaminer ? "examiner" : "student",
        user_id: "",
        name: null,
        connected: true,
      },
    ];
  });

  const connectedStudents = computed(() =>
    live.participants.value.filter((p) => p.role === "student" && p.connected),
  );
  const readyCount = computed(() => connectedStudents.value.filter((p) => p.ready).length);

  // ── Chrono du direct ──
  const elapsedSeconds = ref(0);
  let elapsedInterval: ReturnType<typeof setInterval> | null = null;
  const elapsedTime = computed(() => formatClock(elapsedSeconds.value));

  watch(live.status, (status) => {
    if (status === "live" && !elapsedInterval) {
      elapsedSeconds.value = 0;
      elapsedInterval = setInterval(() => elapsedSeconds.value++, 1000);
    } else if (status !== "live" && elapsedInterval) {
      clearInterval(elapsedInterval);
      elapsedInterval = null;
    }
  });

  // ── Compte à rebours de prépa (informatif) ──
  const prepSecondsLeft = ref(0);
  let prepInterval: ReturnType<typeof setInterval> | null = null;
  const prepTimeLeft = computed(() => formatClock(prepSecondsLeft.value));

  watch(live.preparationInfo, (info) => {
    if (!info) return;
    prepSecondsLeft.value = info.duration_minutes * 60;
    if (prepInterval) clearInterval(prepInterval);
    prepInterval = setInterval(() => {
      if (prepSecondsLeft.value > 0) prepSecondsLeft.value--;
    }, 1000);
  });

  // ── Onglets + messages non lus ──
  const activeSideTab = ref("chat");
  const lastSeenChatCount = ref(0);
  const unreadChatCount = computed(() =>
    Math.max(0, live.chatMessages.value.length - lastSeenChatCount.value),
  );

  watch(
    () => live.chatMessages.value.length,
    (count) => {
      if (activeSideTab.value === "chat") lastSeenChatCount.value = count;
    },
  );
  watch(activeSideTab, (tab) => {
    if (tab === "chat") lastSeenChatCount.value = live.chatMessages.value.length;
  });

  onBeforeUnmount(() => {
    if (elapsedInterval) clearInterval(elapsedInterval);
    if (prepInterval) clearInterval(prepInterval);
    live.disconnect();
  });

  return {
    live,
    micEnabled,
    cameraEnabled,
    toggleMic,
    toggleCamera,
    remoteParticipants,
    connectedStudents,
    readyCount,
    elapsedTime,
    prepTimeLeft,
    activeSideTab,
    unreadChatCount,
  };
}