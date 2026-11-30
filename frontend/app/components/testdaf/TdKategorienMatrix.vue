<template>
  <div :class="['h-full', hasText ? 'grid grid-cols-2 gap-10' : '']">
    <TestdafTextPanel v-if="hasText" :title="cfg.title" :text="cfg.stimulus_text" />

    <div class="h-full overflow-y-auto">
      <table class="w-full border-collapse text-[0.92rem]">
        <thead>
          <tr>
            <th class="w-1/2" />
            <th
              v-for="col in columns"
              :key="col.key"
              class="border-l border-gray-300 px-2 pb-2 text-center align-bottom font-bold"
            >
              {{ col.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(q, i) in questions" :key="q.id" :class="i % 2 ? 'bg-td-tile' : 'bg-white'">
            <td class="px-3 py-2.5 align-middle">
              <span class="font-bold">{{ i + 1 }}.</span> {{ q.content?.item }}
            </td>
            <td v-for="col in columns" :key="col.key" class="border-l border-gray-300 text-center align-middle">
              <input
                type="radio"
                :name="`km-${q.id}`"
                :aria-label="col.label"
                :checked="chosen(q) === col.key.toLowerCase()"
                class="h-5 w-5 cursor-pointer accent-td-blue"
                @change="emit('answer', q.id, { answer: col.key })"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import TestdafTextPanel from "~/components/testdaf/TestdafTextPanel.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const hasText = computed(() => !!cfg.value.stimulus_text);

// Colonnes : lettres des options, libellés du tableau du sujet s'il y en a
const columns = computed(() => {
  const options: Record<string, string> = cfg.value.options || props.questions[0]?.content?.options || {};
  const labels: string[] = cfg.value.tabelle?.columns || [];
  return Object.keys(options).map((key, i) => ({ key, label: labels[i] ?? options[key] ?? key }));
});

const chosen = (q: any) => String(props.answers[q.id]?.user_answer?.answer ?? "").toLowerCase();
</script>