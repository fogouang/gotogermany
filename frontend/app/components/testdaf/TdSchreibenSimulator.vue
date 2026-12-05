<!-- app/components/testdaf/TdSchreibenSimulator.vue -->
<template>
  <!-- Simulateur Schreiben TestDaF : même écran que l'examen, chrono indicatif -->
  <div class="relative h-full bg-white font-testdaf text-td-text">
    <TestdafShell
      module-name="Schreiben"
      :right-label="rightLabel"
      :aufgabe="index + 1"
      :aufgabe-count="tasks.length"
      :instructions="instructionsOf(task)"
      :remaining="remaining[index] ?? 0"
      context-image=""
      :show-volume="false"
      :show-marker="false"
      :next-number="otherNumber"
      :busy="correcting"
      @next="switchAufgabe"
      @finish="confirmOpen = true"
    >
      <div :key="index" class="h-full px-8 pb-4">
        <TdFreitext
          :teil="teilOf(task)"
          :questions="[questionOf(index, task)]"
          :answers="answersMap"
          @answer="onAnswer"
        />
      </div>
    </TestdafShell>

    <!-- Erreur de correction -->
    <div
      v-if="error && !correcting"
      class="absolute inset-x-0 top-3 z-30 mx-auto flex w-fit max-w-xl items-start gap-3 border border-td-red/40 bg-white px-4 py-3 shadow"
    >
      <i class="pi pi-exclamation-circle mt-0.5 text-td-red" />
      <div class="text-sm">
        <p class="font-bold text-td-red">{{ t("simulator_subject.error_title") }}</p>
        <p class="mt-0.5 text-gray-600">{{ error }}</p>
      </div>
      <button type="button" class="ml-2 text-sm font-bold text-td-blue underline" @click="emit('correct')">
        {{ t("simulator_subject.retry") }}
      </button>
    </div>

    <!-- Correction en cours -->
    <div v-if="correcting" class="absolute inset-0 z-40 flex flex-col items-center justify-center gap-3 bg-white/85">
      <i class="pi pi-spin pi-spinner text-4xl text-td-blue" />
      <p class="font-bold">{{ t("simulator_subject.correcting") }}</p>
      <p class="text-sm text-gray-600">{{ t("simulator_subject.correcting_sub") }}</p>
    </div>

    <AppDialog
      v-model:visible="confirmOpen"
      :title="t('simulator_subject.td_confirm_title')"
      icon="pi pi-sparkles"
      :confirm-label="credits > 0 ? t('simulator_subject.correct_btn') : t('simulator_subject.buy_credits')"
      :cancel-label="t('testdaf.confirm.cancel')"
      @confirm="onConfirm"
    >
      <p class="text-sm">
        {{
          credits > 0
            ? t("simulator_subject.td_confirm_text", { n: credits, w1: wordsOf(0), w2: wordsOf(1) })
            : t("simulator_subject.no_credits_hint")
        }}
      </p>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import AppDialog from "~/components/ui/AppDialog.vue";
import TestdafShell from "~/components/testdaf/TestdafShell.vue";
import TdFreitext from "~/components/testdaf/TdFreitext.vue";

const props = defineProps<{
  tasks: any[];
  answers: string[];
  rightLabel: string;
  correcting: boolean;
  error: string | null;
  credits: number;
}>();

const emit = defineEmits<{
  "update-answer": [index: number, text: string];
  correct: [];
  buy: [];
}>();

const { t } = useI18n();

// 30 minutes par Aufgabe, comme à l'examen ; ici le chrono est indicatif
const AUFGABE_SECONDS = 30 * 60;

const index = ref(0);
const confirmOpen = ref(false);
const remaining = ref<number[]>(props.tasks.map(() => AUFGABE_SECONDS));

const task = computed(() => props.tasks[index.value] ?? {});

// Entraînement : le bouton rouge passe à l'autre Aufgabe (aller et retour)
const otherNumber = computed(() => {
  if (props.tasks.length < 2) return null;
  return index.value === props.tasks.length - 1 ? 1 : index.value + 2;
});

function switchAufgabe() {
  if (otherNumber.value) index.value = otherNumber.value - 1;
}

// Chrono de l'Aufgabe affichée seulement
let tick: ReturnType<typeof setInterval> | null = null;
onMounted(() => {
  tick = setInterval(() => {
    if (props.correcting) return;
    const left = remaining.value[index.value] ?? 0;
    if (left > 0) remaining.value[index.value] = left - 1;
  }, 1000);
});
onBeforeUnmount(() => {
  if (tick) clearInterval(tick);
  // Taille du texte réglée par la barre d'outils : remise à zéro en sortant
  document.documentElement.style.fontSize = "";
});

// Les données du simulateur, présentées comme une Aufgabe de l'examen
const instructionsOf = (tk: any) => String(tk?.scenario || tk?.instruction || "");

const teilOf = (tk: any) => ({
  config: { title: tk?.title, stimulus_text: tk?.stimulus_text, grafik: tk?.grafik },
});

const questionOf = (i: number, tk: any) => ({
  id: `sim-${i}`,
  content: {
    stimulus_text: tk?.stimulus_text,
    grafik: tk?.grafik,
    statements: tk?.statements || [],
    fragestellung: tk?.fragestellung,
    thema: tk?.thema,
  },
});

const answersMap = computed(() =>
  Object.fromEntries(props.answers.map((text, i) => [`sim-${i}`, { user_answer: { text } }])),
);

function onAnswer(questionId: string, value: any) {
  const i = Number(questionId.replace("sim-", ""));
  if (!Number.isNaN(i)) emit("update-answer", i, String(value?.text ?? ""));
}

const wordsOf = (i: number) => {
  const text = (props.answers[i] || "").trim();
  return text ? text.split(/\s+/).filter(Boolean).length : 0;
};

function onConfirm() {
  confirmOpen.value = false;
  if (props.credits > 0) emit("correct");
  else emit("buy");
}
</script>