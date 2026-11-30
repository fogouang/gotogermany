<template>
  <div class="flex h-full overflow-y-auto">
    <TestdafUmlautBar />
    <div class="flex-1 space-y-6 bg-td-tile/60 p-4">
      <div v-for="g in groups" :key="g.person">
        <p class="mb-1 text-[0.95rem] font-bold">{{ g.person }}</p>
        <div class="grid grid-cols-2 gap-4">
          <div v-for="q in g.questions" :key="q.id">
            <p class="mb-0.5 text-[0.92rem] italic">{{ q.content?.prompt }}</p>
            <textarea
              rows="5"
              spellcheck="false"
              autocomplete="off"
              autocorrect="off"
              autocapitalize="off"
              :value="drafts[q.id]"
              :placeholder="t('testdaf.player.note_placeholder', { what: withArticle(q.content?.prompt) })"
              class="w-full resize-none border border-gray-400 bg-white p-2 text-[0.92rem] outline-none placeholder:italic placeholder:text-td-text focus:border-td-red"
              @input="onInput(q.id, ($event.target as HTMLTextAreaElement).value)"
              @blur="flush(q.id)"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import TestdafUmlautBar from "~/components/testdaf/TestdafUmlautBar.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

// « Notieren Sie hier nur die Forderung. » / « ... nur das Argument. »
const ARTICLES: Record<string, string> = {
  Forderung: "die Forderung",
  Argument: "das Argument",
  Meinung: "die Meinung",
  Begründung: "die Begründung",
  Vorteil: "den Vorteil",
  Nachteil: "den Nachteil",
};
const withArticle = (prompt?: string) => ARTICLES[String(prompt || "")] ?? String(prompt || "");

// Une personne, ses champs dans l'ordre des questions
const groups = computed(() => {
  const out: { person: string; questions: any[] }[] = [];
  for (const q of props.questions) {
    const person = String(q.content?.person ?? "");
    let g = out.find((x) => x.person === person);
    if (!g) {
      g = { person, questions: [] };
      out.push(g);
    }
    g.questions.push(q);
  }
  return out;
});

const drafts = reactive<Record<string, string>>({});
for (const q of props.questions) drafts[q.id] = props.answers[q.id]?.user_answer?.answer ?? "";

const SAVE_DELAY = 600;
const timers = new Map<string, ReturnType<typeof setTimeout>>();

function onInput(id: string, value: string) {
  drafts[id] = value;
  const existing = timers.get(id);
  if (existing) clearTimeout(existing);
  timers.set(id, setTimeout(() => flush(id), SAVE_DELAY));
}

function flush(id: string) {
  const timer = timers.get(id);
  if (timer) {
    clearTimeout(timer);
    timers.delete(id);
  }
  emit("answer", id, { answer: (drafts[id] || "").trim() });
}

useTestdafFlush(() => {
  for (const id of [...timers.keys()]) flush(id);
});
</script>