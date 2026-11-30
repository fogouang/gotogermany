<template>
  <div class="h-full overflow-y-auto pr-2">
    <!-- Gliederung (Hören 5) : un champ par point -->
    <div v-if="outline" class="flex">
      <div class="flex-1 pr-4">
        <div v-for="(row, ri) in rows" :key="ri" class="flex h-24 items-center border-b border-dotted border-gray-400 text-[0.92rem]">
          {{ row.left }}
        </div>
      </div>
      <TestdafUmlautBar />
      <div class="w-1/2 bg-td-band px-3">
        <div v-for="(row, ri) in rows" :key="ri" class="flex h-24 items-center">
          <TdGapLine :text="row.right" wide :by-number="byNumber" :drafts="drafts" @input="onInput" @blur="flush" />
        </div>
      </div>
    </div>

    <!-- Tableau (Hören 1) : champs dans les cases -->
    <div v-else class="flex">
      <TestdafUmlautBar />
      <table class="w-full border-collapse border border-gray-500 text-[0.92rem]">
        <caption v-if="tabelle.title" class="border border-b-0 border-gray-500 px-3 py-2 text-left text-lg font-bold">
          {{ tabelle.title }}
        </caption>
        <tbody>
          <tr v-for="(row, ri) in rows" :key="ri" class="border-t border-gray-500">
            <th class="w-2/5 bg-gray-500 px-3 py-2 text-left align-top font-normal text-white">
              <TdGapLine :text="row.left" :by-number="byNumber" :drafts="drafts" @input="onInput" @blur="flush" />
            </th>
            <td class="px-3 py-2 align-top leading-8">
              <TdGapLine :text="row.right" :by-number="byNumber" :drafts="drafts" @input="onInput" @blur="flush" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p v-if="maxWords" class="mt-3 text-sm text-gray-600">{{ t("testdaf.player.max_words", { n: maxWords }) }}</p>
  </div>
</template>

<script setup lang="ts">
import TestdafUmlautBar from "~/components/testdaf/TestdafUmlautBar.vue";
import TdGapLine from "~/components/testdaf/TdGapLine.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

const tabelle = computed<Record<string, any>>(() => props.teil.config?.tabelle || {});
const rows = computed<any[]>(() => tabelle.value.rows || []);
const outline = computed(() => rows.value.length > 0 && rows.value.every((r) => /^\s*_\d+_\s*$/.test(String(r.right || ""))));

const byNumber = computed<Record<string, any>>(() =>
  Object.fromEntries(props.questions.map((q) => [String(q.question_number), q])),
);

const maxWords = computed(() => props.questions.find((q) => q.content?.max_words)?.content?.max_words || 0);

// Saisie : enregistrée après une courte pause, et avant de quitter l'Aufgabe
const drafts = reactive<Record<string, string>>({});
for (const q of props.questions) drafts[q.id] = props.answers[q.id]?.user_answer?.answer ?? "";

const SAVE_DELAY = 500;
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