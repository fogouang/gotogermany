/**
 * composables/useTestDafSprechen.ts
 * ===================================
 * Sprechen TestDaF en mode enregistré, déroulé fidèle au TestDaF digital.
 * Tout le déroulé vit ici ; la page ne fait que l'affichage.
 *
 * Chaque Aufgabe suit ses phases, envoyées par le serveur :
 *   consigne lue (mp3) -> préparation, graphique ou Beitrag -> question
 *   -> parole enregistrée, coupée à la fin du temps.
 * Sans mp3 de consigne, un temps de lecture estimé la remplace.
 * Entre deux Aufgaben : 10 secondes de transition.
 * « AUFGABE » passe à la suivante, « Beenden » termine l'épreuve
 * (la page demande confirmation avant).
 *
 * Appels API : TestdafSprechenService (client généré), configuré via
 * authStore._ensureApiConfig() comme le reste de l'app.
 * Backend : app/modules/testdaf_sprechen.
 */

import { computed, ref, watch } from "vue";
import { OpenAPI, TestdafSprechenService } from "#shared/api";
import type { GradingResponse, TestDafTaskOut } from "#shared/api";
import { createBrowserAudioIO } from "~/composables/audioIO";

export type TestDafStage =
  | "intro"
  | "starting"
  | "running"
  | "transition"
  | "grading"
  | "result"
  | "error";
export type TestDafStepKind =
  | "read"
  | "instructions"
  | "stimulus"
  | "prep"
  | "prompt"
  | "speak";
export type TestDafCircleIcon = "grafik" | "listen" | "read" | "prep" | "speak";
export type TestDafErrorCode =
  | "mic"
  | "insufficient_credits"
  | "start"
  | "finish";

/** Une étape jouée par le navigateur. */
export interface TestDafStep {
  kind: TestDafStepKind;
  /** Durée imposée, ou durée de l'audio (0 si inconnue) */
  seconds: number;
  /** Support affiché à partir de cette étape */
  show: string | null;
  /** Audios à jouer à la suite */
  sources: string[];
  /** Cercle sous la bande de consigne (null : pas de cercle, comme à l'examen) */
  icon: TestDafCircleIcon | null;
}

// Taux d'échantillonnage des trames PCM16 fournies par audioIO
const CAPTURE_SAMPLE_RATE = 16000;
const TRANSITION_SECONDS = 10;
// Garde-fou si un audio ne signale jamais sa fin
const AUDIO_MARGIN_SECONDS = 15;
const AUDIO_FALLBACK_SECONDS = 90;

// Sans mp3 de consigne : temps de lecture selon la longueur (2,5 mots/s), borné
const READ_MIN_SECONDS = 15;
const READ_MAX_SECONDS = 45;
const READ_WORDS_PER_SECOND = 2.5;

// Niveau micro : gain d'affichage, seuil de voix (RMS) et délai avant l'alerte
const MIC_LEVEL_GAIN = 8;
const MIC_VOICE_RMS = 0.01;
const MIC_SILENCE_SECONDS = 5;

// PCM16 mono -> WAV (format lu directement par Gemini)
function buildWav(chunks: Uint8Array[], sampleRate: number): Blob {
  const dataLength = chunks.reduce((sum, c) => sum + c.byteLength, 0);
  const buffer = new ArrayBuffer(44 + dataLength);
  const view = new DataView(buffer);
  const writeString = (offset: number, value: string) => {
    for (let i = 0; i < value.length; i++)
      view.setUint8(offset + i, value.charCodeAt(i));
  };
  writeString(0, "RIFF");
  view.setUint32(4, 36 + dataLength, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, dataLength, true);
  let offset = 44;
  for (const chunk of chunks) {
    new Uint8Array(buffer, offset, chunk.byteLength).set(chunk);
    offset += chunk.byteLength;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

function readSecondsFor(task: TestDafTaskOut) {
  const words = [task.situation ?? "", task.instructions ?? ""]
    .join(" ")
    .split(/\s+/)
    .filter(Boolean).length;
  return Math.min(
    READ_MAX_SECONDS,
    Math.max(READ_MIN_SECONDS, Math.round(words / READ_WORDS_PER_SECOND)),
  );
}

/** Phases du serveur -> étapes jouées, avec l'icône de cercle de l'examen. */
export function stepsOf(
  task: TestDafTaskOut,
  audioUrl: (p?: string | null) => string,
): TestDafStep[] {
  const phases = task.phases ?? [];
  const steps: TestDafStep[] = [];

  if (!phases.some((p) => p.type === "instructions_audio")) {
    steps.push({ kind: "read", seconds: readSecondsFor(task), show: null, sources: [], icon: null });
  }

  phases.forEach((p, i) => {
    const sources = p.audio_path ? [audioUrl(p.audio_path)] : [...(p.audio_urls ?? [])];
    const audioSeconds = Math.round(p.duration_seconds ?? 0);
    const show = p.show ?? null;

    switch (p.type) {
      case "instructions_audio":
        steps.push({ kind: "instructions", seconds: audioSeconds, show, sources, icon: null });
        break;
      case "stimulus_audio":
        steps.push({ kind: "stimulus", seconds: audioSeconds, show, sources, icon: "listen" });
        break;
      case "prompt_audio":
        steps.push({ kind: "prompt", seconds: audioSeconds, show, sources, icon: null });
        break;
      case "prep": {
        // Graphique à regarder avant le Beitrag (Aufgabe 4), texte à lire (Aufgabe 3)
        const beforeListening = phases.slice(i + 1).some((q) => q.type === "stimulus_audio");
        const icon: TestDafCircleIcon =
          show === "grafik" && beforeListening
            ? "grafik"
            : show === "stimulus_text" && task.stimulus_hidden_after_seconds != null
              ? "read"
              : "prep";
        steps.push({ kind: "prep", seconds: p.seconds ?? 0, show, sources: [], icon });
        break;
      }
      case "speak":
        steps.push({ kind: "speak", seconds: p.seconds ?? task.speak_seconds, show, sources: [], icon: "speak" });
        break;
    }
  });
  return steps;
}

export function useTestDafSprechen(subjectId: string) {
  const authStore = useAuthStore();
  const tokenCookie = useCookie("access_token");
  const audioIO = createBrowserAudioIO({ muteMicWhilePlaying: false });
  const { audioUrl } = useTestdafFormat();
  // Volume réglé par la barre d'outils TestDaF
  const volume = useState("td-volume", () => 1);

  // ── État exposé ──
  const stage = ref<TestDafStage>("intro");
  const errorCode = ref<TestDafErrorCode | null>(null);
  const sessionId = ref<string | null>(null);
  const level = ref("");
  const tasks = ref<TestDafTaskOut[]>([]);
  const taskIndex = ref(0);
  const stepIndex = ref(0);
  const secondsLeft = ref(0);
  const transitionLeft = ref(TRANSITION_SECONDS);
  const recording = ref(false);
  const uploadWarning = ref(false);
  const result = ref<GradingResponse | null>(null);
  const micLevel = ref(0);
  const micSilent = ref(false);

  const currentTask = computed(() => tasks.value[taskIndex.value] ?? null);
  const nextTask = computed(() => tasks.value[taskIndex.value + 1] ?? null);
  const steps = computed(() => (currentTask.value ? stepsOf(currentTask.value, audioUrl) : []));
  const currentStep = computed(() => steps.value[stepIndex.value] ?? null);

  /** Supports visibles : affichés dès leur première étape, et le restent.
   * Exception : le texte chronométré (Aufgabe 3) disparaît après son temps. */
  const visible = computed(() => {
    const shown = new Set<string>();
    const task = currentTask.value;
    if (!task) return shown;
    steps.value.slice(0, stepIndex.value + 1).forEach((s) => s.show && shown.add(s.show));
    if (task.stimulus_hidden_after_seconds != null && currentStep.value?.show !== "stimulus_text") {
      shown.delete("stimulus_text");
    }
    return shown;
  });

  // ── État interne ──
  let aborted = false;
  let skipTask = false; // « AUFGABE » : fin de l'Aufgabe en cours
  let endRequested = false; // « Beenden » : fin de l'épreuve
  let currentAudio: HTMLAudioElement | null = null;
  let stopAudio: (() => void) | null = null;
  let capturedChunks: Uint8Array[] = [];
  let uploads: Promise<void>[] = [];
  let lastVoiceAt = 0;

  watch(volume, (v) => {
    if (currentAudio) currentAudio.volume = v;
  });

  // Trame PCM16 : gardée pour le WAV, et niveau sonore (RMS) pour la jauge
  function onCapturedChunk(chunk: ArrayBuffer | Uint8Array) {
    const bytes = new Uint8Array(chunk);
    capturedChunks.push(bytes);
    const samples = new Int16Array(bytes.buffer, 0, Math.floor(bytes.byteLength / 2));
    if (!samples.length) return;
    let sum = 0;
    for (let i = 0; i < samples.length; i++) {
      const v = samples[i]! / 32768;
      sum += v * v;
    }
    const rms = Math.sqrt(sum / samples.length);
    // Montée immédiate, descente douce : la jauge suit la voix sans clignoter
    micLevel.value = Math.max(Math.min(1, rms * MIC_LEVEL_GAIN), micLevel.value * 0.85);
    if (rms >= MIC_VOICE_RMS) {
      lastVoiceAt = Date.now();
      micSilent.value = false;
    }
  }

  function checkSilence() {
    micLevel.value *= 0.9;
    micSilent.value = Date.now() - lastVoiceAt > MIC_SILENCE_SECONDS * 1000;
  }

  const token = () => tokenCookie.value ?? undefined;

  // ── Outils de déroulé ──
  const tick = () => new Promise((resolve) => setTimeout(resolve, 200));

  async function countdown(seconds: number, onTick?: () => void) {
    const end = Date.now() + seconds * 1000;
    while (!aborted) {
      secondsLeft.value = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      onTick?.();
      if (secondsLeft.value <= 0 || skipTask) return;
      await tick();
    }
  }

  function playOne(url: string, maxSeconds: number, onTime: (t: number) => void): Promise<void> {
    return new Promise((resolve) => {
      const audio = new Audio(url);
      audio.volume = volume.value;
      currentAudio = audio;
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        audio.pause();
        if (currentAudio === audio) currentAudio = null;
        stopAudio = null;
        resolve();
      };
      const timer = setTimeout(done, maxSeconds * 1000);
      stopAudio = done;
      audio.ontimeupdate = () => onTime(audio.currentTime);
      audio.onended = done;
      audio.onerror = done;
      audio.play().catch(done);
    });
  }

  async function playStep(step: TestDafStep) {
    secondsLeft.value = step.seconds;
    const maxSeconds = (step.seconds || AUDIO_FALLBACK_SECONDS) + AUDIO_MARGIN_SECONDS;
    for (const url of step.sources) {
      if (aborted || skipTask) return;
      await playOne(url, maxSeconds, (t) => {
        if (step.seconds) secondsLeft.value = Math.max(0, Math.ceil(step.seconds - t));
      });
    }
    secondsLeft.value = 0;
  }

  async function uploadRecording(teilNumber: number, wav: Blob) {
    const send = () =>
      TestdafSprechenService.uploadTestdafRecordingApiV1TestdafSprechenSessionsSessionIdTasksTeilNumberRecordingPost(
        sessionId.value!,
        teilNumber,
        // Le générateur type les fichiers en string ; le Blob part tel quel dans le FormData
        { file: wav as unknown as string },
        token(),
      );
    try {
      await send();
    } catch {
      try {
        await send(); // une nouvelle tentative
      } catch {
        uploadWarning.value = true;
      }
    }
  }

  async function speakStep(step: TestDafStep, task: TestDafTaskOut) {
    capturedChunks = [];
    micLevel.value = 0;
    micSilent.value = false;
    lastVoiceAt = Date.now();
    recording.value = true;
    await audioIO.startCapture(onCapturedChunk);
    await countdown(step.seconds, checkSilence);
    audioIO.stopCapture();
    recording.value = false;
    micLevel.value = 0;
    micSilent.value = false;
    if (aborted || !capturedChunks.length) return;
    // Même interrompue par « AUFGABE », la réponse déjà dite est envoyée
    uploads.push(uploadRecording(task.teil_number, buildWav(capturedChunks, CAPTURE_SAMPLE_RATE)));
  }

  // ── Déroulé ──
  async function runTask(task: TestDafTaskOut) {
    skipTask = false;
    const list = steps.value;
    for (let i = 0; i < list.length; i++) {
      if (aborted || skipTask) return;
      stepIndex.value = i;
      const step = list[i]!;
      if (step.kind === "speak") await speakStep(step, task);
      else if (step.sources.length) await playStep(step);
      else if (step.kind === "read" || step.kind === "prep") await countdown(step.seconds);
    }
  }

  async function runTransition() {
    stage.value = "transition";
    const end = Date.now() + TRANSITION_SECONDS * 1000;
    while (!aborted) {
      transitionLeft.value = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      if (transitionLeft.value <= 0) return;
      await tick();
    }
  }

  async function finishExam() {
    stage.value = "grading";
    await Promise.allSettled(uploads);
    try {
      authStore._ensureApiConfig();
      result.value =
        await TestdafSprechenService.finishTestdafSessionApiV1TestdafSprechenSessionsSessionIdFinishPost(
          sessionId.value!,
          token(),
        );
      stage.value = "result";
    } catch {
      errorCode.value = "finish";
      stage.value = "error";
    }
    void authStore.fetchUser();
  }

  async function runExam() {
    for (let i = 0; i < tasks.value.length; i++) {
      if (aborted) return;
      taskIndex.value = i;
      stepIndex.value = 0;
      stage.value = "running";
      await runTask(tasks.value[i]!);
      if (aborted) return;
      if (endRequested || i === tasks.value.length - 1) break;
      await runTransition();
    }
    if (aborted) return;
    await finishExam();
  }

  // ── Actions ──
  async function start() {
    stage.value = "starting";
    errorCode.value = null;

    // Micro vérifié AVANT de débiter les crédits
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((track) => track.stop());
    } catch {
      errorCode.value = "mic";
      stage.value = "error";
      return;
    }

    try {
      authStore._ensureApiConfig();
      const response =
        await TestdafSprechenService.startTestdafSessionApiV1TestdafSprechenSessionsPost(
          { subject_id: subjectId },
          token(),
        );
      sessionId.value = response.session_id;
      level.value = response.level;
      tasks.value = response.tasks;
    } catch (error: any) {
      console.error("TestDaF start error:", error);
      errorCode.value = error?.status === 402 ? "insufficient_credits" : "start";
      stage.value = "error";
      return;
    }

    aborted = false;
    endRequested = false;
    uploads = [];
    void authStore.fetchUser(); // solde de crédits à jour
    stage.value = "running";
    void runExam();
  }

  /** « AUFGABE » : termine l'Aufgabe en cours (la réponse déjà dite est gardée). */
  function nextAufgabe() {
    if (stage.value !== "running") return;
    skipTask = true;
    stopAudio?.();
  }

  /** « Beenden » : termine l'épreuve, les Aufgaben restantes ne sont pas jouées. */
  function finishModule() {
    if (stage.value !== "running") return;
    endRequested = true;
    skipTask = true;
    stopAudio?.();
  }

  function stopEverything() {
    aborted = true;
    stopAudio?.();
    currentAudio?.pause();
    currentAudio = null;
    audioIO.stopCapture();
    recording.value = false;
  }

  /** Abandon : crédits rendus côté serveur. keepalive=true quand la page
   * se ferme (le client généré ne sait pas faire de requête keepalive). */
  function abandon(keepalive = false) {
    const id = sessionId.value;
    const inProgress = stage.value === "running" || stage.value === "transition";
    stopEverything();
    if (!id || !inProgress) return;
    if (keepalive) {
      void fetch(`${OpenAPI.BASE}/api/v1/testdaf-sprechen/sessions/${id}/abandon`, {
        method: "POST",
        headers: tokenCookie.value ? { Authorization: `Bearer ${tokenCookie.value}` } : undefined,
        keepalive: true,
      }).catch(() => {});
      return;
    }
    authStore._ensureApiConfig();
    void TestdafSprechenService.abandonTestdafSessionApiV1TestdafSprechenSessionsSessionIdAbandonPost(
      id,
      token(),
    ).catch(() => {});
  }

  return {
    // état
    stage,
    errorCode,
    level,
    tasks,
    taskIndex,
    currentTask,
    nextTask,
    steps,
    stepIndex,
    currentStep,
    visible,
    secondsLeft,
    transitionLeft,
    recording,
    uploadWarning,
    result,
    micLevel,
    micSilent,
    // actions
    start,
    nextAufgabe,
    finishModule,
    abandon,
  };
}