<template>
  <div class="h-full max-w-3xl overflow-y-auto pr-2">
    <p v-if="cfg.title" class="mb-2 text-[0.95rem] font-bold">{{ cfg.title }}</p>
    <!-- Chaque mot se marque d'un clic, un 2e clic retire la marque -->
    <p class="whitespace-pre-line text-[0.95rem] leading-9">
      <template v-for="tok in tokens" :key="tok.index">
        <template v-if="!tok.word">{{ tok.raw }}</template>
        <template v-else>{{ tok.before }}<span
            role="button"
            tabindex="0"
            :aria-pressed="isSelected(keyFor(tok.index))"
            :class="['cursor-pointer outline-none', isSelected(keyFor(tok.index)) ? 'bg-td-mark' : 'hover:bg-td-band']"
            @click="onClick(tok)"
            @keydown.enter.prevent="onClick(tok)"
          >{{ tok.word }}</span>{{ tok.after }}</template>
      </template>
    </p>
    <p v-if="fullHint" class="mt-3 text-sm text-td-red">{{ t("testdaf.player.slots_full", { max }) }}</p>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

const cfg = computed<Record<string, any>>(() => props.teil.config || {});

// Découpe en mots en gardant espaces, retours à la ligne et ponctuation
const tokens = computed(() =>
  String(cfg.value.transcript_shown || "")
    .split(/(\s+)/)
    .map((raw, index) => {
      if (!raw || /^\s+$/.test(raw)) return { index, raw, before: "", word: "", after: "" };
      const m = raw.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/u);
      return { index, raw, before: m?.[1] ?? "", word: m?.[2] ?? raw, after: m?.[3] ?? "" };
    }),
);

// La réponse envoyée est le mot ; la position sert à ne surligner que le mot cliqué
const keyFor = (index: number) => `i${index}`;

const { max, isSelected, toggle } = useSlotAnswers(
  toRef(props, "questions"),
  toRef(props, "answers"),
  (id, value) => emit("answer", id, value),
  (a) => (a?.index != null ? keyFor(Number(a.index)) : `w${a?.answer}`),
);

const fullHint = ref(false);
let hintTimer: ReturnType<typeof setTimeout> | null = null;

function onClick(tok: { index: number; word: string }) {
  const ok = toggle(keyFor(tok.index), { answer: tok.word, index: tok.index });
  fullHint.value = !ok;
  if (hintTimer) clearTimeout(hintTimer);
  if (!ok) hintTimer = setTimeout(() => (fullHint.value = false), 3500);
}

onBeforeUnmount(() => {
  if (hintTimer) clearTimeout(hintTimer);
});
</script>