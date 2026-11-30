<template>
  <div :class="['h-full', isLesen ? 'grid grid-cols-3 gap-8' : 'max-w-3xl']">
    <template v-if="isLesen">
      <TestdafTextPanel :title="cfg.title" :text="cfg.stimulus_text" />
      <div class="h-full overflow-y-auto">
        <GrafikChart v-if="cfg.grafik" :grafik="cfg.grafik" />
      </div>
    </template>

    <div class="h-full overflow-y-auto pr-2">
      <p v-if="!isLesen && cfg.title" class="mb-2 text-[0.95rem] font-bold">{{ cfg.title }}</p>
      <p class="mb-2 text-[0.95rem]">{{ cfg.summary_title || t("testdaf.player.summary") }}</p>

      <!-- Hören 3 : le résumé n'apparaît qu'après le Hörtext -->
      <p v-if="!revealed" class="text-[0.95rem] italic text-gray-400">{{ t("testdaf.player.summary_after") }}</p>

      <p v-else class="text-[0.95rem] leading-9">
        <template v-for="s in sentences" :key="s.key">
          <span
            role="button"
            tabindex="0"
            :aria-pressed="isSelected(s.key)"
            :class="sentenceClass(s.key)"
            @click="onClick(s.key)"
            @keydown.enter.prevent="onClick(s.key)"
          >{{ s.text }}</span>{{ " " }}
        </template>
      </p>

      <p v-if="fullHint" class="mt-3 text-sm text-td-red">{{ t("testdaf.player.slots_full", { max }) }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import GrafikChart from "~/components/session/GrafikChart.vue";
import TestdafTextPanel from "~/components/testdaf/TestdafTextPanel.vue";

const props = withDefaults(
  defineProps<{ teil: any; questions: any[]; answers: Record<string, any>; revealed?: boolean }>(),
  { revealed: true },
);
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();
const markMode = useState("td-mark", () => true);

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const isLesen = computed(() => !!cfg.value.stimulus_text);

// Lesen : marquage actif avec le crayon ; Hören : toujours actif
const canMark = computed(() => !isLesen.value || markMode.value);

const sentences = computed(() =>
  Object.entries(cfg.value.summary_sentences || {})
    .map(([key, text]) => ({ key: String(key), text: String(text) }))
    .sort((a, b) => Number(a.key) - Number(b.key)),
);

const { max, isSelected, toggle } = useSlotAnswers(
  toRef(props, "questions"),
  toRef(props, "answers"),
  (id, value) => emit("answer", id, value),
);

const fullHint = ref(false);
let hintTimer: ReturnType<typeof setTimeout> | null = null;

function onClick(key: string) {
  if (!canMark.value) return;
  const ok = toggle(key, { answer: key });
  fullHint.value = !ok;
  if (hintTimer) clearTimeout(hintTimer);
  if (!ok) hintTimer = setTimeout(() => (fullHint.value = false), 3500);
}

const sentenceClass = (key: string) => [
  "outline-none",
  canMark.value ? "cursor-pointer" : "",
  isSelected(key) ? "bg-td-mark" : canMark.value ? "hover:bg-td-band" : "",
];

onBeforeUnmount(() => {
  if (hintTimer) clearTimeout(hintTimer);
});
</script>