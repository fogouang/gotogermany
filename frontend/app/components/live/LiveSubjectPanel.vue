<!-- components/live/LiveSubjectPanel.vue -->
<template>
  <div :class="variant === 'cards' ? 'space-y-3' : 'space-y-3 p-4'">
    <p v-if="!content?.teile?.length" class="py-6 text-center text-xs text-muted">
      {{ t("live_room.subject_empty") }}
    </p>

    <div
      v-for="teil in content?.teile ?? []"
      :key="teil.teil_number"
      :class="variant === 'cards' ? 'rounded-card border border-line bg-card p-5 shadow-soft' : 'rounded-leaf bg-card-2 p-4'"
    >
      <div class="mb-2 flex items-center gap-2">
        <span class="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-bold text-white">
          {{ teil.teil_number }}
        </span>
        <p class="text-sm font-semibold text-ink">
          Teil {{ teil.teil_number }}<span v-if="teil.name"> · {{ teil.name }}</span>
        </p>
      </div>
      <p v-if="teil.instructions" class="mb-2 pl-8 text-sm text-muted">{{ teil.instructions }}</p>

      <!-- Thèmes au choix (ex. telc B2 Teil 1) -->
      <div v-if="teil.themes" class="mt-2 space-y-2 pl-8">
        <div
          v-for="(theme, key) in teil.themes"
          :key="key"
          class="rounded-leaf px-3 py-2"
          :class="variant === 'cards' ? 'bg-card-2' : 'bg-card'"
        >
          <p class="text-sm font-medium text-ink">{{ theme.titel || theme.title }}</p>
          <ul v-if="theme.leitpunkte?.length || theme.punkte?.length" class="mt-1 list-inside list-disc text-sm text-muted">
            <li v-for="(p, i) in theme.leitpunkte || theme.punkte" :key="i">{{ p }}</li>
          </ul>
        </div>
      </div>

      <!-- Discussion (ex. telc B2 Teil 2) -->
      <div v-if="teil.diskussion_titel" class="mt-2 pl-8">
        <p class="text-sm font-medium text-ink">{{ teil.diskussion_titel }}</p>
        <p v-if="teil.diskussion_thema" class="mt-1 text-sm text-muted">{{ teil.diskussion_thema }}</p>
      </div>

      <!-- Scénario (ex. Teil « problème à résoudre ») -->
      <p v-if="teil.scenario" class="mt-2 pl-8 text-sm text-muted">{{ teil.scenario }}</p>

      <ul v-if="teil.content_points?.length" class="mt-2 list-inside list-disc space-y-0.5 pl-8 text-sm text-muted">
        <li v-for="(point, i) in teil.content_points" :key="i">{{ point }}</li>
      </ul>

      <ul v-if="teil.tasks?.length" class="mt-2 list-inside list-disc space-y-0.5 pl-8 text-sm text-muted">
        <li v-for="(task, i) in teil.tasks" :key="i">{{ task }}</li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { SubjectContentResponse } from "#shared/api";

withDefaults(
  defineProps<{
    content: SubjectContentResponse | null;
    /** cards : prépa du candidat ; compact : dans un onglet */
    variant?: "cards" | "compact";
  }>(),
  { variant: "compact" },
);

const { t } = useI18n();
</script>