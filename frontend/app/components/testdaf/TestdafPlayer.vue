<template>
  <div class="relative h-screen bg-white font-testdaf text-td-text">
    <div
      v-if="stage === 'loading'"
      class="flex h-full items-center justify-center"
    >
      <ProgressSpinner style="width: 56px; height: 56px" strokeWidth="3" />
    </div>

    <TestdafModuleIntro
      v-else-if="stage === 'intro' && introModule"
      :module="introModule"
      :teile="introTeile"
      :teil-seconds="teilSeconds"
      :oral-link="introIndex === 0 ? oralLink : null"
      :busy="busy"
      @begin="beginModule"
    />

    <TestdafTransition
      v-else-if="stage === 'transition'"
      :done-number="positionOf(transitionTarget - 1)"
      :next-number="positionOf(transitionTarget)"
      :next-name="
        aufgabeName(
          blocks[transitionTarget]?.teil,
          blocks[transitionTarget]?.module?.slug,
        )
      "
      :seconds-left="transitionLeft"
    />

    <TestdafShell
      v-else-if="stage === 'aufgabe' && teil"
      :module-name="module?.name || ''"
      :right-label="store.examName"
      :aufgabe="positionOf(index)"
      :aufgabe-count="moduleBlocks.length"
      :instructions="teil.instructions"
      :remaining="remaining"
      :context-image="imageUrl(teil.config?.context_image)"
      :show-volume="isHoren"
      :show-marker="!isHoren && teil.config?.renderer === 'saetze_markieren'"
      :next-number="isLastOfModule ? null : positionOf(index) + 1"
      :busy="busy"
      @next="confirmKind = 'next'"
      @finish="confirmKind = 'finish'"
    >
      <TestdafHoerenAufgabe
        v-if="isHoren"
        :key="`hoeren-${teil.id}`"
        :teil="teil"
        :questions="teilQuestions"
        :answers="store.answers"
        :elapsed="elapsed"
        @answer="onAnswer"
      />
      <div v-else :key="`body-${teil.id}`" class="h-full px-8 pb-4">
        <TestdafTeilBody
          :teil="teil"
          :questions="teilQuestions"
          :answers="store.answers"
          @answer="onAnswer"
        />
      </div>
    </TestdafShell>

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

    <div
      v-if="submitting"
      class="absolute inset-0 z-50 flex flex-col items-center justify-center gap-4 bg-white/85"
    >
      <ProgressSpinner style="width: 56px; height: 56px" strokeWidth="3" />
      <p class="text-sm">{{ t("testdaf.player.submitting") }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import AppDialog from "~/components/ui/AppDialog.vue";
import TestdafShell from "~/components/testdaf/TestdafShell.vue";
import TestdafModuleIntro from "~/components/testdaf/TestdafModuleIntro.vue";
import TestdafTransition from "~/components/testdaf/TestdafTransition.vue";
import TestdafTeilBody from "~/components/testdaf/TestdafTeilBody.vue";
import TestdafHoerenAufgabe from "~/components/testdaf/TestdafHoerenAufgabe.vue";
import { useTestdafAudio } from "~/composables/useTestdafAudio";

const props = defineProps<{ oralLink: string | null; submitting: boolean }>();
const emit = defineEmits<{
  submit: [payload: { auto: boolean; questionIds: string[] }];
}>();

const { t } = useI18n();
const store = useSessionStore();
const { imageUrl, aufgabeName } = useTestdafFormat();
const {
  blocks,
  index,
  current,
  remaining,
  elapsed,
  teilSeconds,
  start,
  load,
  markDone,
  questionsOf,
} = useTestdafBlocks();
const flushAll = provideTestdafFlush();
const { unlockAudio } = useTestdafAudio();

const TRANSITION_SECONDS = 10;

const stage = ref<"loading" | "intro" | "aufgabe" | "transition">("loading");
const introIndex = ref(0);
const transitionTarget = ref(0);
const transitionLeft = ref(TRANSITION_SECONDS);
const busy = ref(false);
const ended = ref(false);
const confirmKind = ref<"next" | "finish" | null>(null);
let transitionTimer: ReturnType<typeof setInterval> | null = null;

const isHorenSlug = (slug?: string) =>
  ["hor", "hoer", "hör"].some((p) => (slug || "").toLowerCase().includes(p));

const teil = computed(() => current.value?.teil ?? null);
const module = computed(() => current.value?.module ?? null);
const isHoren = computed(() => isHorenSlug(module.value?.slug));
const teilQuestions = computed(() => questionsOf(teil.value));
const moduleBlocks = computed(() =>
  blocks.value.filter((b) => b.mi === current.value?.mi),
);

// Numéro de l'Aufgabe dans son module (1 à 7)
const positionOf = (i: number) => {
  const target = blocks.value[i];
  if (!target) return 0;
  return blocks.value.slice(0, i + 1).filter((b) => b.mi === target.mi).length;
};

const isLastOfModule = computed(() => {
  const next = blocks.value[index.value + 1];
  return !next || next.mi !== current.value?.mi;
});
const isLastModule = computed(
  () => !blocks.value.some((b) => b.mi > (current.value?.mi ?? 0)),
);

const introModule = computed(
  () => blocks.value[introIndex.value]?.module ?? null,
);
const introTeile = computed(() => {
  const mi = blocks.value[introIndex.value]?.mi;
  return blocks.value.filter((b) => b.mi === mi).map((b) => b.teil);
});

// ── Réponses ──────────────────────────────────────────

const onAnswer = (questionId: string, value: any) =>
  store.saveAnswer(questionId, value);

async function saveCurrent() {
  flushAll();
  await nextTick();
  const ids = teilQuestions.value
    .map((q: any) => q.id)
    .filter((id: string) => store.answers[id]);
  if (ids.length) await store.saveBulkAnswers(ids);
}

// ── Enchaînement ──────────────────────────────────────

function clearTransition() {
  if (transitionTimer) {
    clearInterval(transitionTimer);
    transitionTimer = null;
  }
}

function startTransition(target: number) {
  clearTransition();
  transitionTarget.value = target;
  transitionLeft.value = TRANSITION_SECONDS;
  stage.value = "transition";
  transitionTimer = setInterval(async () => {
    transitionLeft.value--;
    if (transitionLeft.value > 0) return;
    clearTransition();
    await start(target);
    stage.value = "aufgabe";
  }, 1000);
}

function finishExam(auto: boolean) {
  ended.value = true;
  stage.value = "loading";
  emit("submit", {
    auto,
    questionIds: teilQuestions.value.map((q: any) => q.id),
  });
}

async function goNext(target: number, auto: boolean) {
  if (target >= blocks.value.length) {
    finishExam(auto);
    return;
  }
  if (blocks.value[target]?.mi !== blocks.value[target - 1]?.mi) {
    introIndex.value = target;
    stage.value = "intro";
    return;
  }
  startTransition(target);
}

/** Fin d'une Aufgabe : temps écoulé (auto) ou bouton « AUFGABE n ». */
async function endAufgabe(auto: boolean) {
  if (busy.value || ended.value) return;
  busy.value = true;
  try {
    await saveCurrent();
    markDone(index.value);
    await goNext(index.value + 1, auto);
  } finally {
    busy.value = false;
  }
}

/** « Beenden » : ferme les Aufgaben restantes du module, sans retour possible. */
async function endModule() {
  if (busy.value || ended.value) return;
  busy.value = true;
  try {
    await saveCurrent();
    const mi = current.value?.mi;
    let last = index.value;
    while (blocks.value[last + 1]?.mi === mi) last++;
    if (last >= blocks.value.length - 1) {
      markDone(last);
      finishExam(false);
      return;
    }
    stage.value = "loading";
    for (let i = index.value + 1; i <= last; i++) await start(i);
    markDone(last);
    await goNext(last + 1, false);
  } finally {
    busy.value = false;
  }
}

async function beginModule() {
  if (isHorenSlug(introModule.value?.slug)) unlockAudio();
  busy.value = true;
  try {
    await start(introIndex.value);
    stage.value = "aufgabe";
  } finally {
    busy.value = false;
  }
}

watch(remaining, (r) => {
  if (stage.value === "aufgabe" && !busy.value && r <= 0) endAufgabe(true);
});

// ── Confirmation ──────────────────────────────────────

const confirmVisible = computed({
  get: () => confirmKind.value !== null,
  set: (v: boolean) => {
    if (!v) confirmKind.value = null;
  },
});

const confirmTitle = computed(() =>
  confirmKind.value === "next"
    ? t("testdaf.confirm.next_title")
    : t("testdaf.confirm.finish_title"),
);

const confirmText = computed(() => {
  if (confirmKind.value === "next") return t("testdaf.confirm.next_text");
  return isLastModule.value
    ? t("testdaf.confirm.submit_text")
    : t("testdaf.confirm.finish_text");
});

function onConfirm() {
  const kind = confirmKind.value;
  confirmKind.value = null;
  if (kind === "next") endAufgabe(false);
  else if (kind === "finish") endModule();
}

// ── Démarrage / reprise ───────────────────────────────

onMounted(async () => {
  const res = await load();
  if (!res.started) {
    introIndex.value = 0;
    stage.value = "intro";
    return;
  }
  if (!res.expired) {
    stage.value = "aufgabe";
    return;
  }
  // Aufgabe terminée pendant l'absence : on passe à la suite
  markDone(index.value);
  await goNext(index.value + 1, true);
});

onBeforeUnmount(clearTransition);
</script>
