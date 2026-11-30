<template>
  <div class="overflow-hidden rounded-card border border-line bg-white">
    <button type="button" class="flex w-full items-center justify-between gap-3 px-5 py-4 text-left" @click="open = !open">
      <span class="font-bold">
        {{ teil.teil_number }}. {{ name }}<template v-if="teil.config?.title"> · {{ teil.config.title }}</template>
      </span>
      <span class="flex shrink-0 items-center gap-3">
        <span class="rounded-full bg-td-band px-2.5 py-0.5 text-xs font-bold tabular-nums">
          {{ fmt(teil.score_obtained) }}/{{ teil.max_score }}
        </span>
        <i :class="['pi text-sm', open ? 'pi-chevron-up' : 'pi-chevron-down']" />
      </span>
    </button>

    <div v-if="open" class="space-y-4 border-t border-line px-5 py-5">
      <TdResultTransitions v-if="teil.format_type === 'textabschnitte_ordnen'" :teil="teil" />
      <TdResultItems v-else :teil="teil" />

      <p v-if="teil.format_type === 'kurzantwort'" class="text-xs text-gray-600">
        {{ t("testdaf.result.short_answer_note") }}
      </p>

      <TdResultReplay v-if="isHoren" :teil="teil" />

      <details v-if="teil.transcription" class="rounded-card border border-line px-4 py-3">
        <summary class="cursor-pointer font-bold">{{ t("testdaf.result.show_transcript") }}</summary>
        <p v-for="(para, i) in paragraphs(teil.transcription)" :key="i" lang="de" class="mt-2 text-sm leading-relaxed whitespace-pre-line">
          {{ para }}
        </p>
      </details>

      <TdWortschatz v-if="wortschatz.length" :items="wortschatz" />

      <!-- L'Aufgabe réaffichée avec les réponses de l'élève, sans interaction -->
      <details class="rounded-card border border-line px-4 py-3" @toggle="taskOpen = ($event.target as HTMLDetailsElement).open">
        <summary class="cursor-pointer font-bold">{{ t("testdaf.result.show_task") }}</summary>
        <div v-if="taskOpen" inert class="mt-4 h-136 overflow-hidden font-testdaf">
          <TestdafTeilBody :teil="taskTeil" :questions="taskQuestions" :answers="taskAnswers" />
        </div>
      </details>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { TeilResultResponse } from "#shared/api";
import TestdafTeilBody from "~/components/testdaf/TestdafTeilBody.vue";
import TdResultItems from "~/components/testdaf/TdResultItems.vue";
import TdResultTransitions from "~/components/testdaf/TdResultTransitions.vue";
import TdResultReplay from "~/components/testdaf/TdResultReplay.vue";
import TdWortschatz from "~/components/testdaf/TdWortschatz.vue";

const props = defineProps<{ teil: TeilResultResponse; moduleSlug: string; initiallyOpen?: boolean }>();

const { t } = useI18n();
const { fmt } = useTestdafResult();
const { paragraphs, aufgabeName } = useTestdafFormat();

const open = ref(!!props.initiallyOpen);
const taskOpen = ref(false);

const isHoren = computed(() => ["hor", "hoer", "hör"].some((p) => props.moduleSlug.toLowerCase().includes(p)));
const name = computed(() => aufgabeName(props.teil, props.moduleSlug) || props.teil.format_type);
const wortschatz = computed<any[]>(() => (Array.isArray(props.teil.config?.wortschatz) ? props.teil.config.wortschatz : []));

// Mêmes écrans que le lecteur, alimentés par le résultat
const taskTeil = computed(() => ({
  id: `result-${props.teil.teil_number}`,
  format_type: props.teil.format_type,
  config: props.teil.config || {},
}));

const taskQuestions = computed(() =>
  (props.teil.answers ?? []).map((a) => ({
    id: a.question_id,
    question_number: a.question_number,
    question_type: a.question_type,
    content: a.content || {},
  })),
);

const taskAnswers = computed(() =>
  Object.fromEntries(
    (props.teil.answers ?? [])
      .filter((a) => a.user_answer && Object.keys(a.user_answer).length)
      .map((a) => [a.question_id, { user_answer: a.user_answer }]),
  ),
);
</script>