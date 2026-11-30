<template>
  <!-- Aufgabe 2 : texte, graphique et rédaction côte à côte -->
  <div v-if="hasSource" class="grid h-full grid-cols-3 gap-8">
    <TestdafTextPanel :title="cfg.title" :text="sourceText" />
    <div class="h-full overflow-y-auto">
      <GrafikChart v-if="grafik?.labels?.length" :grafik="grafik" />
    </div>
    <div class="flex h-full flex-col">
      <div class="flex min-h-0 flex-1 border border-gray-400">
        <TestdafUmlautBar />
        <div class="flex min-w-0 flex-1 flex-col">
          <p v-if="header" class="px-2 pt-1 text-[0.92rem] italic">{{ header }}</p>
          <textarea v-bind="AREA" :value="draft" @input="onInput(($event.target as HTMLTextAreaElement).value)" @blur="flush" />
        </div>
      </div>
      <p class="pt-2 text-[0.92rem]">{{ t("testdaf.player.words", { n: words }) }}</p>
    </div>
  </div>

  <!-- Aufgabe 1 : rédaction seule (avec les avis des participants s'il y en a) -->
  <div v-else class="mx-auto flex h-full max-w-3xl flex-col">
    <div v-if="statements.length" class="mb-4 space-y-2">
      <div v-for="(s, i) in statements" :key="i" class="border border-gray-300 bg-td-band px-3 py-2 text-[0.92rem]">
        <p v-if="s.name" class="font-bold">{{ s.name }}</p>
        <p>{{ s.text }}</p>
      </div>
    </div>
    <div class="flex min-h-0 max-h-104 flex-1 border border-gray-400">
      <TestdafUmlautBar />
      <div class="flex min-w-0 flex-1 flex-col">
        <p v-if="header" class="px-2 pt-1 text-[0.92rem] italic">{{ header }}</p>
        <textarea v-bind="AREA" :value="draft" @input="onInput(($event.target as HTMLTextAreaElement).value)" @blur="flush" />
      </div>
    </div>
    <p class="pt-2 text-[0.92rem]">{{ t("testdaf.player.words", { n: words }) }}</p>
  </div>
</template>

<script setup lang="ts">
import GrafikChart from "~/components/session/GrafikChart.vue";
import TestdafTextPanel from "~/components/testdaf/TestdafTextPanel.vue";
import TestdafUmlautBar from "~/components/testdaf/TestdafUmlautBar.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

// Pas de correcteur, comme à l'examen
// Pas de correcteur, comme à l'examen
const AREA = {
  class: "min-h-0 flex-1 resize-none px-2 py-1 text-[0.95rem] leading-7 outline-none",
  spellcheck: false,
  autocomplete: "off",
  autocorrect: "off",
  autocapitalize: "off",
  "data-gramm": "false",
  "data-gramm_editor": "false",
  "data-enable-grammarly": "false",
} as const;

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const question = computed(() => props.questions[0]);
const content = computed<Record<string, any>>(() => question.value?.content || {});

const sourceText = computed(() => content.value.stimulus_text || cfg.value.stimulus_text || "");
const grafik = computed(() => content.value.grafik || cfg.value.grafik || null);
const hasSource = computed(() => !!sourceText.value || !!grafik.value?.labels?.length);
const header = computed(() => content.value.fragestellung || content.value.thema || cfg.value.thema || "");

// Avis (Schreiben 1) : chaîne ou { name, text }
const statements = computed(() =>
  (content.value.statements || []).map((s: any) =>
    typeof s === "string" ? { name: "", text: s } : { name: s?.name || s?.author || "", text: s?.text || "" },
  ),
);

const draft = ref<string>(props.answers[question.value?.id]?.user_answer?.text ?? "");
const words = computed(() => {
  const text = draft.value.trim();
  return text ? text.split(/\s+/).filter(Boolean).length : 0;
});

const SAVE_DELAY = 800;
let timer: ReturnType<typeof setTimeout> | null = null;

function onInput(value: string) {
  draft.value = value;
  if (timer) clearTimeout(timer);
  timer = setTimeout(flush, SAVE_DELAY);
}

function flush() {
  if (timer) {
    clearTimeout(timer);
    timer = null;
  }
  if (question.value) emit("answer", question.value.id, { text: draft.value });
}

useTestdafFlush(() => {
  if (timer) flush();
});
</script>