<!-- app/components/testdaf/sprechen/TdSprechenResult.vue -->
<template>
  <div class="flex h-full flex-col">
    <TdSprechenHeader :right-label="`TestDaF ${result.level}`" />

    <div class="min-h-0 flex-1 overflow-y-auto bg-td-band px-4 py-8">
      <div class="mx-auto max-w-2xl space-y-5">
        <!-- Niveau et score -->
        <div class="overflow-hidden rounded-card border border-line bg-card shadow-soft">
          <div :class="['h-1.5', result.passed ? 'bg-emerald-500' : 'bg-amber-500']" />
          <div class="flex items-center justify-between gap-4 px-6 py-5">
            <div>
              <p class="mb-1 text-xs font-semibold uppercase tracking-wider text-muted">
                TestDaF · {{ result.level }} · Sprechen
              </p>
              <h1 class="text-2xl font-bold text-ink">{{ result.level_estimate }}</h1>
              <p class="mt-1 text-sm tabular-nums text-muted">
                {{ result.total_score }} / {{ result.total_max_score }} {{ t("sprechen_subject.points") }} ·
                {{ t("testdaf_sprechen.level_label") }}
              </p>
            </div>
            <p
              :class="[
                'shrink-0 text-3xl font-extrabold tabular-nums',
                result.passed ? 'text-emerald-600' : 'text-amber-600',
              ]"
            >
              {{ scorePercent }}%
            </p>
          </div>
        </div>

        <!-- Détail par Aufgabe -->
        <div class="overflow-hidden rounded-card border border-line bg-card">
          <div class="divide-y divide-line">
            <TdSprechenResultTask v-for="teil in result.teile" :key="teil.teil_number" :teil="teil" />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div v-if="result.strengths.length">
            <p class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-600">
              <i class="pi pi-check-circle" />{{ t("sprechen_subject.strengths") }}
            </p>
            <ul class="space-y-1.5">
              <li v-for="(s, i) in result.strengths" :key="i" class="rounded-leaf bg-emerald-500/10 px-3 py-2 text-sm text-ink">
                {{ s }}
              </li>
            </ul>
          </div>
          <div v-if="result.improvement_areas.length">
            <p class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-600">
              <i class="pi pi-exclamation-circle" />{{ t("sprechen_subject.to_improve") }}
            </p>
            <ul class="space-y-1.5">
              <li v-for="(a, i) in result.improvement_areas" :key="i" class="rounded-leaf bg-amber-500/10 px-3 py-2 text-sm text-ink">
                {{ a }}
              </li>
            </ul>
          </div>
        </div>

        <div class="flex flex-col gap-3 sm:flex-row">
          <Button
            :label="t('sprechen_subject.redo')"
            icon="pi pi-refresh"
            outlined
            severity="secondary"
            class="flex-1"
            @click="emit('redo')"
          />
          <Button
            :label="t('sprechen_subject.choose_another')"
            icon="pi pi-list"
            class="flex-1"
            @click="emit('leave')"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { GradingResponse } from "#shared/api";
import TdSprechenHeader from "~/components/testdaf/sprechen/TdSprechenHeader.vue";
import TdSprechenResultTask from "~/components/testdaf/sprechen/TdSprechenResultTask.vue";

const props = defineProps<{ result: GradingResponse }>();
const emit = defineEmits<{ redo: []; leave: [] }>();

const { t } = useI18n();

const scorePercent = computed(() =>
  props.result.total_max_score
    ? Math.round((props.result.total_score / props.result.total_max_score) * 100)
    : 0,
);
</script>