<template>
  <div :class="['h-full', hasText ? 'grid grid-cols-2 gap-10' : '']">
    <TestdafTextPanel v-if="hasText" :title="cfg.title" :text="cfg.stimulus_text" />

    <div class="h-full space-y-2.5 overflow-y-auto pr-2">
      <div v-for="(q, i) in questions" :key="q.id" class="border border-gray-500">
        <button
          type="button"
          class="flex w-full items-stretch bg-td-tile text-left text-[0.92rem] font-bold hover:brightness-95"
          :aria-expanded="open === q.id"
          @click="open = open === q.id ? null : q.id"
        >
          <span class="w-24 shrink-0 px-3 py-1.5">{{ t("testdaf.player.question", { n: i + 1 }) }}</span>
          <span class="flex-1 py-1.5 pr-3">{{ q.content?.stem }}</span>
          <span class="w-20 shrink-0 border-l border-gray-500 px-3 py-1.5 text-center uppercase">{{ chosen(q) }}</span>
        </button>
        <div v-if="open === q.id" class="space-y-2.5 bg-white px-12 py-3">
          <label
            v-for="(text, key) in q.content?.options"
            :key="key"
            class="flex cursor-pointer items-start gap-3 text-[0.92rem]"
          >
            <input
              type="radio"
              :name="`mc-${q.id}`"
              :checked="chosen(q) === String(key).toLowerCase()"
              class="mt-0.5 h-5 w-5 shrink-0 cursor-pointer accent-td-blue"
              @change="emit('answer', q.id, { answer: String(key) })"
            />
            <span>{{ text }}</span>
          </label>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import TestdafTextPanel from "~/components/testdaf/TestdafTextPanel.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const hasText = computed(() => !!cfg.value.stimulus_text);
const open = ref<string | null>(null);

const chosen = (q: any) => String(props.answers[q.id]?.user_answer?.answer ?? "").toLowerCase();
</script>