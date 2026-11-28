<template>
  <div class="space-y-3">
    <p v-if="tabelle.title" class="font-bold text-ink text-sm">{{ tabelle.title }}</p>
    <table class="w-full text-sm">
      <tbody>
        <tr v-for="(row, ri) in tabelle.rows" :key="ri" class="border-t border-line first:border-t-0">
          <td class="py-2 pr-3 align-top text-muted sm:w-2/5">{{ row.left }}</td>
          <td class="py-2 align-top text-ink leading-8">
            <template v-for="(part, pi) in split(row.right || '')" :key="pi">
              <span v-if="part.kind === 'text'">{{ part.value }}</span>

              <!-- Lacune avec sa question : champ directement dans la note -->
              <span v-else-if="byNumber[part.value]" class="inline-flex items-center gap-1.5 align-middle">
                <span
                  class="inline-flex items-center justify-center min-w-6 h-6 px-1 rounded-full bg-primary/10 text-primary text-xs font-bold"
                >
                  {{ part.value }}
                </span>
                <input
                  type="text"
                  autocomplete="off"
                  autocapitalize="off"
                  spellcheck="false"
                  :value="drafts[byNumber[part.value].id] ?? ''"
                  :title="maxWordsHint(byNumber[part.value])"
                  :class="[
                    'w-44 sm:w-52 px-2.5 py-1 rounded-leaf border-2 bg-card text-sm font-medium text-ink outline-none transition-colors',
                    drafts[byNumber[part.value].id] ? 'border-primary/50' : 'border-line focus:border-primary',
                  ]"
                  @input="onInput(byNumber[part.value], ($event.target as HTMLInputElement).value)"
                  @blur="flush(byNumber[part.value])"
                />
              </span>

              <!-- Lacune sans question correspondante : simple pastille -->
              <span
                v-else
                class="inline-flex items-center justify-center min-w-6 h-6 px-1 mx-0.5 rounded-full bg-primary/10 text-primary text-xs font-bold align-middle"
              >
                {{ part.value }}
              </span>
            </template>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="maxWords" class="text-xs text-muted">{{ t("session.q.max_words", { n: maxWords }) }}</p>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{
  tabelle: any;
  questions: any[];
  answers: Record<string, any>;
}>();

const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

// Question correspondant à chaque lacune _36_ (numéro de la question)
const byNumber = computed<Record<string, any>>(() =>
  Object.fromEntries(props.questions.map((q) => [String(q.question_number), q])),
);

const maxWords = computed(() => props.questions.find((q) => q.content?.max_words)?.content?.max_words || 0);
const maxWordsHint = (q: any) => (q.content?.max_words ? t("session.q.max_words", { n: q.content.max_words }) : "");

type Part = { kind: "text" | "gap"; value: string };
const split = (text: string): Part[] => {
  const parts: Part[] = [];
  let last = 0;
  for (const m of text.matchAll(/_(\d+)_/g)) {
    if (m.index! > last) parts.push({ kind: "text", value: text.slice(last, m.index) });
    parts.push({ kind: "gap", value: m[1]! });
    last = m.index! + m[0].length;
  }
  if (last < text.length) parts.push({ kind: "text", value: text.slice(last) });
  return parts;
};

// Même format de réponse que QuestionItem (kurzantwort) : { answer: "..." }
const drafts = reactive<Record<string, string>>({});
for (const q of props.questions) drafts[q.id] = props.answers[q.id]?.user_answer?.answer ?? "";

const SAVE_DELAY = 500;
const timers = new Map<string, ReturnType<typeof setTimeout>>();

function onInput(q: any, value: string) {
  drafts[q.id] = value;
  const existing = timers.get(q.id);
  if (existing) clearTimeout(existing);
  timers.set(q.id, setTimeout(() => flush(q), SAVE_DELAY));
}

function flush(q: any) {
  const timer = timers.get(q.id);
  if (timer) {
    clearTimeout(timer);
    timers.delete(q.id);
  }
  emit("answer", q.id, { answer: (drafts[q.id] || "").trim() });
}

// Rien ne se perd si l'apprenant change de Teil pendant la frappe
onBeforeUnmount(() => {
  for (const q of props.questions) if (timers.has(q.id)) flush(q);
});
</script>