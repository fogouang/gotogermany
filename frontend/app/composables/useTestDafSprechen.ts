/**
 * composables/useTestDafSprechen.ts
 * ===================================
 * Sprechen TestDaF en mode enregistré, fidèle au TestDaF digital.
 * Tout le déroulé vit ici ; la page ne fait que l'affichage.
 *
 * Pour chaque tâche : lecture de la consigne, graphique à regarder,
 * déclaration audio du camarade, préparation imposée (le chrono ne part
 * qu'après la lecture), question de l'interlocuteur, puis
 * enregistrement coupé à la fin du temps de parole. Les 7 tâches
 * s'enchaînent sans pause, comme à l'examen.
 *
 * Appels API : TestdafSprechenService (client généré), configuré via
 * authStore._ensureApiConfig() comme le reste de l'app.
 * Backend : app/modules/testdaf_sprechen.
 */

import { computed, ref } from "vue";
import { OpenAPI, TestdafSprechenService } from "#shared/api";
import type { GradingResponse, TestDafTaskOut } from "#shared/api";
import { createBrowserAudioIO } from "~/composables/audioIO";

export type TestDafStage =
  | "intro"
  | "starting"
  | "running"
  | "grading"
  | "result"
  | "error";
export type TestDafPhase =
  | "read"
  | "grafik"
  | "listen"
  | "prep"
  | "question"
  | "speaking";
export type TestDafErrorCode =
  | "mic"
  | "insufficient_credits"
  | "start"
  | "finish";

// Taux d'échantillonnage des trames PCM16 fournies par audioIO : le même
// que pour l'oral Gemini (live_client.GEMINI_INPUT_SAMPLE_RATE).
const CAPTURE_SAMPLE_RATE = 16000;
const QUESTION_AUDIO_MAX_SECONDS = 30;

// Lecture de la consigne avant la préparation : durée selon la longueur
// du texte à lire (environ 2,5 mots par seconde), bornée
const READ_MIN_SECONDS = 15;
const READ_MAX_SECONDS = 45;
const READ_WORDS_PER_SECOND = 2.5;

// Niveau micro : gain d'affichage, seuil de voix (RMS) et délai avant l'alerte « rien n'est capté »
const MIC_LEVEL_GAIN = 8;
const MIC_VOICE_RMS = 0.01;
const MIC_SILENCE_SECONDS = 5;

// PCM16 mono -> WAV (format lu directement par Gemini, contrairement au webm)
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

export function useTestDafSprechen(subjectId: string) {
  const authStore = useAuthStore();
  const tokenCookie = useCookie("access_token");
  const audioIO = createBrowserAudioIO({ muteMicWhilePlaying: false });

  // ── État exposé ──
  const stage = ref<TestDafStage>("intro");
  const errorCode = ref<TestDafErrorCode | null>(null);
  const sessionId = ref<string | null>(null);
  const tasks = ref<TestDafTaskOut[]>([]);
  const taskIndex = ref(0);
  const phase = ref<TestDafPhase>("prep");
  const secondsLeft = ref(0);
  const phaseTotal = ref(0);
  const textVisible = ref(true);
  const uploadWarning = ref(false);
  const result = ref<GradingResponse | null>(null);

  // Niveau du micro pendant la parole (0 à 1) et alerte si rien n'est capté
  const micLevel = ref(0);
  const micSilent = ref(false);

  const currentTask = computed(() => tasks.value[taskIndex.value] ?? null);
  const showCountdown = computed(() =>
    ["read", "grafik", "prep", "speaking"].includes(phase.value),
  );
  const progressPercent = computed(() =>
    phaseTotal.value
      ? Math.round(
          ((phaseTotal.value - secondsLeft.value) / phaseTotal.value) * 100,
        )
      : 0,
  );

  // ── État interne ──
  let aborted = false;
  let stopRequested = false;
  let currentAudio: HTMLAudioElement | null = null;
  let capturedChunks: Uint8Array[] = [];
  const uploads: Promise<void>[] = [];

  let lastVoiceAt = 0;

  // Trame PCM16 : on la garde pour le WAV et on en tire le niveau sonore (RMS)
  function onCapturedChunk(chunk: ArrayBuffer | Uint8Array) {
    const bytes = new Uint8Array(chunk);
    capturedChunks.push(bytes);
    const samples = new Int16Array(
      bytes.buffer,
      0,
      Math.floor(bytes.byteLength / 2),
    );
    if (!samples.length) return;
    let sum = 0;
    for (let i = 0; i < samples.length; i++) {
      const v = samples[i]! / 32768;
      sum += v * v;
    }
    const rms = Math.sqrt(sum / samples.length);
    // Montée immédiate, descente douce : la jauge suit la voix sans clignoter
    micLevel.value = Math.max(
      Math.min(1, rms * MIC_LEVEL_GAIN),
      micLevel.value * 0.85,
    );
    if (rms >= MIC_VOICE_RMS) {
      lastVoiceAt = Date.now();
      micSilent.value = false;
    }
  }

  // Appelé à chaque tick du chrono de parole
  function checkSilence() {
    micLevel.value *= 0.9;
    micSilent.value = Date.now() - lastVoiceAt > MIC_SILENCE_SECONDS * 1000;
  }

  const token = () => tokenCookie.value ?? undefined;

  // ── Outils de déroulé ──
  const tick = () => new Promise((resolve) => setTimeout(resolve, 200));

  async function countdown(
    seconds: number,
    onTick?: () => void,
    stopEarly?: () => boolean,
  ) {
    phaseTotal.value = seconds;
    const end = Date.now() + seconds * 1000;
    while (!aborted) {
      secondsLeft.value = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      onTick?.();
      if (secondsLeft.value <= 0 || stopEarly?.()) return;
      await tick();
    }
  }

  function playUrl(url: string, maxSeconds: number): Promise<void> {
    return new Promise((resolve) => {
      const audio = new Audio(url);
      currentAudio = audio;
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        resolve();
      };
      const timer = setTimeout(done, maxSeconds * 1000);
      audio.onended = done;
      audio.onerror = done;
      audio.play().catch(done);
    });
  }

  async function uploadRecording(teilNumber: number, wav: Blob) {
    const send = () =>
      TestdafSprechenService.uploadTestdafRecordingApiV1TestdafSprechenSessionsSessionIdTasksTeilNumberRecordingPost(
        sessionId.value!,
        teilNumber,
        // Le générateur type les fichiers en string (OpenAPI 3.1 de FastAPI) ;
        // le client généré envoie bien le Blob tel quel dans le FormData.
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

  // Temps de lecture de la consigne (situation + tâche, + texte de l'annonce
  // en tâche 7). Le texte chronométré de la tâche 3 n'est pas compté ici :
  // il a ses propres 4 minutes.
  function readSecondsFor(task: TestDafTaskOut, textHasOwnTimer: boolean) {
    const toRead = [
      task.situation ?? "",
      task.instructions ?? "",
      textHasOwnTimer ? "" : (task.stimulus_text ?? ""),
    ].join(" ");
    const words = toRead.split(/\s+/).filter(Boolean).length;
    return Math.min(
      READ_MAX_SECONDS,
      Math.max(READ_MIN_SECONDS, Math.round(words / READ_WORDS_PER_SECOND)),
    );
  }

  // ── Déroulé d'une tâche ──
  async function runTask(task: TestDafTaskOut) {
    const hideAfter = task.stimulus_hidden_after_seconds ?? null;
    const textHasOwnTimer = !!task.stimulus_text && hideAfter != null;

    // 0. Lecture de la consigne : aucun chrono de préparation pendant ce temps.
    //    Le texte de la tâche 3 n'apparaît qu'ensuite, avec ses 4 minutes.
    if (aborted) return;
    phase.value = "read";
    textVisible.value = !!task.stimulus_text && !textHasOwnTimer;
    stopRequested = false;
    await countdown(readSecondsFor(task, textHasOwnTimer), undefined, () => stopRequested);
    if (aborted) return;
    textVisible.value = !!task.stimulus_text;

    // 1. Graphique à regarder (il reste affiché ensuite)
    if (task.grafik && task.grafik_seconds) {
      phase.value = "grafik";
      await countdown(task.grafik_seconds);
    }

    // 2. Déclaration du camarade (tâches 4 et 6)
    const statementUrls = task.statement_audio_urls ?? [];
    if (statementUrls.length && !aborted) {
      phase.value = "listen";
      phaseTotal.value = 0;
      for (const url of statementUrls) {
        if (aborted) return;
        await playUrl(url, (task.listen_seconds ?? 60) + 15);
      }
    }

    // 3. Préparation imposée (le texte de la tâche 3 disparaît à la fin de son temps)
    if (aborted) return;
    phase.value = "prep";
    const prepStart = Date.now();
    const updateText = () => {
      if (hideAfter != null && (Date.now() - prepStart) / 1000 >= hideAfter)
        textVisible.value = false;
    };
    await countdown(task.prep_seconds, updateText);
    if (hideAfter != null) textVisible.value = false;

    // 4. Question de l'interlocuteur
    if (task.question_audio_url && !aborted) {
      phase.value = "question";
      phaseTotal.value = 0;
      await playUrl(task.question_audio_url, QUESTION_AUDIO_MAX_SECONDS);
    }

    // 5. Enregistrement, coupé à la fin du temps de parole
    if (aborted) return;
    phase.value = "speaking";
    stopRequested = false;
    capturedChunks = [];
    micLevel.value = 0;
    micSilent.value = false;
    lastVoiceAt = Date.now();
    await audioIO.startCapture(onCapturedChunk);
    await countdown(task.speak_seconds, checkSilence, () => stopRequested);
    audioIO.stopCapture();
    micLevel.value = 0;
    micSilent.value = false;
    if (aborted) return;

    uploads.push(
      uploadRecording(
        task.teil_number,
        buildWav(capturedChunks, CAPTURE_SAMPLE_RATE),
      ),
    );
  }

  async function runExam() {
    for (let i = 0; i < tasks.value.length; i++) {
      if (aborted) return;
      taskIndex.value = i;
      await runTask(tasks.value[i]!);
    }
    if (aborted) return;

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
      tasks.value = response.tasks;
    } catch (error: any) {
      // Affiche la vraie cause dans la console du navigateur (F12 > Console)
      console.error("TestDaF start error:", error);
      errorCode.value =
        error?.status === 402 ? "insufficient_credits" : "start";
      stage.value = "error";
      return;
    }

    void authStore.fetchUser(); // solde de crédits à jour
    stage.value = "running";
    void runExam();
  }

  function finishSpeakingEarly() {
    stopRequested = true;
  }

  // Fin de lecture de la consigne : lance la préparation tout de suite
  function skipReading() {
    if (phase.value === "read") stopRequested = true;
  }

  function stopEverything() {
    aborted = true;
    currentAudio?.pause();
    currentAudio = null;
    audioIO.stopCapture();
  }

  /** Abandon : crédits rendus côté serveur. keepalive=true quand la page
   * se ferme (le client généré ne sait pas faire de requête keepalive,
   * d'où le fetch direct dans ce seul cas). */
  function abandon(keepalive = false) {
    const id = sessionId.value;
    if (!id || stage.value !== "running") {
      stopEverything();
      return;
    }
    stopEverything();
    if (keepalive) {
      void fetch(
        `${OpenAPI.BASE}/api/v1/testdaf-sprechen/sessions/${id}/abandon`,
        {
          method: "POST",
          headers: tokenCookie.value
            ? { Authorization: `Bearer ${tokenCookie.value}` }
            : undefined,
          keepalive: true,
        },
      ).catch(() => {});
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
    tasks,
    taskIndex,
    currentTask,
    phase,
    secondsLeft,
    showCountdown,
    progressPercent,
    textVisible,
    uploadWarning,
    result,
    micLevel,
    micSilent,
    // actions
    start,
    finishSpeakingEarly,
    skipReading,
    abandon,
  };
}