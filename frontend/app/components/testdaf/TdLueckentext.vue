<template>
  <div class="h-full overflow-y-auto" @click="open = null">
    <h3 v-if="cfg.title" class="mb-4 text-[0.95rem] font-bold">{{ cfg.title }}</h3>
    <p v-for="(parts, pi) in paragraphs" :key="pi" class="mb-2 max-w-5xl text-[0.95rem] leading-[2.7]">
      <template v-for="(part, k) in parts" :key="k">
        <template v-if="part.kind === 'text'">{{ part.value }}</template>
        <span v-else class="relative inline-block align-baseline" @click.stop>
          <button type="button" :class="gapClass(part.value)" @click="open = open === part.value ? null : part.value">
            {{ wordOf(part.value) || "\u00a0" }}
          </button>
          <!-- Choix au-dessus de la lacune, comme à l'examen -->
          <span
            v-if="open === part.value"
            class="absolute bottom-full left-0 z-20 mb-1 flex whitespace-nowrap border border-gray-400 bg-gray-200 text-[0.9rem] leading-7 shadow"
          >
            <button type="button" class="bg-td-red px-2 font-bold text-white" @click="open = null">x</button>
            <button
              v-for="(word, key) in optionsOf(part.value)"
              :key="key"
              type="button"
              class="px-4 hover:bg-white"
              @click="choose(part.value, String(key))"
            >
              {{ word }}
            </button>
          </span>
        </span>
      </template>
    </p>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { splitMarkers } = useTestdafFormat();

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const open = ref<string | null>(null);

const paragraphs = computed(() =>
  String(cfg.value.text_with_gaps || "")
    .split(/\n+/)
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => splitMarkers(s, /_(\d+)_/)),
);

const byGap = computed<Record<string, any>>(() =>
  Object.fromEntries(props.questions.map((q) => [String(q.content?.gap_number ?? q.question_number), q])),
);

const optionsOf = (n: string): Record<string, string> => byGap.value[n]?.content?.options || {};
const keyOf = (n: string) => {
  const q = byGap.value[n];
  return q ? String(props.answers[q.id]?.user_answer?.answer ?? "") : "";
};
const wordOf = (n: string) => {
  const k = keyOf(n);
  return k ? (optionsOf(n)[k] ?? "") : "";
};

function choose(n: string, key: string) {
  const q = byGap.value[n];
  if (q) emit("answer", q.id, { answer: key });
  open.value = null;
}

const gapClass = (n: string) => [
  "inline-block min-w-[8rem] border-b border-td-text px-2 text-center align-baseline leading-6",
  open.value === n ? "bg-td-band" : "",
  wordOf(n) ? "font-bold" : "",
];
</script>