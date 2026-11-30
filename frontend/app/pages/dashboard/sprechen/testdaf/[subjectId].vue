<script setup lang="ts">
/**
 * pages/dashboard/sprechen/testdaf/[subjectId].vue
 * ==================================================
 * Sprechen TestDaF en mode enregistré, écran fidèle au TestDaF digital.
 * Tout le déroulé (phases, audio, enregistrement, API) est dans
 * useTestDafSprechen ; la page assemble les écrans.
 */
import AppDialog from "~/components/ui/AppDialog.vue";
import TestdafTransition from "~/components/testdaf/TestdafTransition.vue";
import TdSprechenIntro from "~/components/testdaf/sprechen/TdSprechenIntro.vue";
import TdSprechenNotice from "~/components/testdaf/sprechen/TdSprechenNotice.vue";
import TdSprechenShell from "~/components/testdaf/sprechen/TdSprechenShell.vue";
import TdSprechenStage from "~/components/testdaf/sprechen/TdSprechenStage.vue";
import TdSprechenResult from "~/components/testdaf/sprechen/TdSprechenResult.vue";
import { useTestDafSprechen } from "~/composables/useTestDafSprechen";
import TdSprechenStatus from "~/components/testdaf/sprechen/TdSprechenStatus.vue";

// Plein écran, comme à l'examen
definePageMeta({ layout: false });

const { t } = useI18n();
const route = useRoute();
const localePath = useLocalePath();
const { imageUrl } = useTestdafFormat();

const subjectId = route.params.subjectId as string;

const {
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
  start,
  nextAufgabe,
  finishModule,
  abandon,
} = useTestDafSprechen(subjectId);

const examLabel = computed(() => (level.value ? `TestDaF ${level.value}` : "TestDaF"));

const errorText = computed(() => {
  switch (errorCode.value) {
    case "mic":
      return t("testdaf_sprechen.mic_error");
    case "insufficient_credits":
      return t("sprechen_subject.insufficient_credits");
    case "finish":
      return t("testdaf_sprechen.finish_error");
    default:
      return t("testdaf_sprechen.start_error");
  }
});

// ── Navigation ──
const goToList = () => navigateTo(localePath("/dashboard/sprechen"));
const redo = () => window.location.reload();

// ── Confirmation « AUFGABE » / « Beenden » ──
const confirmKind = ref<"next" | "finish" | null>(null);

const confirmVisible = computed({
  get: () => confirmKind.value !== null,
  set: (v: boolean) => {
    if (!v) confirmKind.value = null;
  },
});

const confirmTitle = computed(() =>
  confirmKind.value === "next" ? t("testdaf.confirm.next_title") : t("testdaf.confirm.finish_title"),
);
const confirmText = computed(() =>
  confirmKind.value === "next" ? t("testdaf.confirm.next_text") : t("testdaf.confirm.submit_text"),
);

function onConfirm() {
  const kind = confirmKind.value;
  confirmKind.value = null;
  if (kind === "next") nextAufgabe();
  else if (kind === "finish") finishModule();
}

// L'Aufgabe a pu se terminer pendant que la fenêtre était ouverte
watch(stage, (s) => {
  if (s !== "running") confirmKind.value = null;
});

onBeforeUnmount(() => {
  abandon(true);
  // Taille du texte réglée par la barre d'outils : remise à zéro en sortant
  document.documentElement.style.fontSize = "";
});

useHead({ title: t("testdaf_sprechen.page_title") });
</script>

<template>
  <div class="relative h-screen bg-white font-testdaf text-td-text">
    <TdSprechenIntro
      v-if="stage === 'intro' || stage === 'starting'"
      :busy="stage === 'starting'"
      @begin="start"
      @leave="goToList"
    />

    <TdSprechenNotice
      v-else-if="stage === 'error'"
      key="error"
      icon="pi-exclamation-circle"
      :title="errorText"
      :action-label="t('testdaf_sprechen.back')"
      :right-label="examLabel"
      @action="goToList"
    />

    <TdSprechenNotice
      v-else-if="stage === 'grading'"
      key="grading"
      loading
      :title="t('testdaf_sprechen.grading_title')"
      :text="t('testdaf_sprechen.grading_subtitle')"
      :right-label="examLabel"
    />

    <TestdafTransition
      v-else-if="stage === 'transition'"
      :done-number="taskIndex + 1"
      :next-number="taskIndex + 2"
      :next-name="nextTask?.name || ''"
      :seconds-left="transitionLeft"
    />

    <TdSprechenShell
      v-else-if="stage === 'running' && currentTask"
      :right-label="examLabel"
      :aufgabe="taskIndex + 1"
      :aufgabe-count="tasks.length"
      :situation="currentTask.situation"
      :instructions="currentTask.instructions"
      :context-image="imageUrl(currentTask.context_image)"
      :steps="steps"
      :step-index="stepIndex"
      :seconds-left="secondsLeft"
      @next="confirmKind = 'next'"
      @finish="confirmKind = 'finish'"
    >
      <template #status>
        <TdSprechenStatus :step="currentStep" :recording="recording" :mic-level="micLevel" />
      </template>

      <TdSprechenStage
        :key="currentTask.teil_number"
        :task="currentTask"
        :visible="visible"
        :recording="recording"
        :mic-silent="micSilent"
        :upload-warning="uploadWarning"
      />
    </TdSprechenShell>

    <TdSprechenResult v-else-if="stage === 'result' && result" :result="result" @redo="redo" @leave="goToList" />

    <AppDialog
      v-model:visible="confirmVisible"
      :title="confirmTitle"
      icon="pi pi-exclamation-triangle"
      :confirm-label="t('testdaf.confirm.confirm')"
      :cancel-label="t('testdaf.confirm.cancel')"
      @confirm="onConfirm"
    >
      <p class="text-sm">{{ confirmText }}</p>
    </AppDialog>
  </div>
</template>