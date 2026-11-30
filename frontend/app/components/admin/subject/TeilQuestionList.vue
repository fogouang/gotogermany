<!-- app/components/admin/subject/TeilQuestionList.vue -->
<template>
  <section class="space-y-2">
    <p class="text-[11px] font-semibold uppercase tracking-wider text-muted">Questions</p>
    <ul v-if="sorted.length" class="space-y-1.5">
      <li v-for="q in sorted" :key="q.id" class="flex items-center gap-3 rounded-leaf border border-line bg-card px-3 py-2.5">
        <span class="w-8 shrink-0 text-xs font-bold text-muted">Q{{ q.question_number }}</span>
        <span class="hidden shrink-0 rounded bg-card-2 px-1.5 py-0.5 font-mono text-[11px] text-muted sm:inline">{{ q.question_type }}</span>
        <p class="min-w-0 flex-1 truncate text-sm text-ink">{{ questionText(q) }}</p>
        <i v-if="q.audio_file" class="pi pi-volume-up shrink-0 text-xs text-violet-600" v-tooltip.top="q.audio_file" />
        <span class="shrink-0 text-xs text-muted">{{ q.points }} pt{{ q.points > 1 ? "s" : "" }}</span>
      </li>
    </ul>
    <p v-else class="rounded-leaf border border-dashed border-line py-3 text-center text-xs text-muted">Aucune question</p>
  </section>
</template>

<script setup lang="ts">
import { questionText } from "~/composables/useTeilSlots";

const props = defineProps<{ questions: any[] }>();
const sorted = computed(() => [...props.questions].sort((a, b) => (a.question_number ?? 0) - (b.question_number ?? 0)));
</script>