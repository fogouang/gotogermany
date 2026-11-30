<!-- app/components/testdaf/sprechen/TdSprechenResultTask.vue -->
<template>
  <div class="space-y-3 px-5 py-4">
    <div class="flex items-center justify-between gap-3">
      <span class="text-sm font-semibold text-ink">
        {{ t("testdaf_sprechen.task_short", { n: teil.teil_number }) }} · {{ teil.teil_name }}
      </span>
      <span class="shrink-0 text-xs font-semibold tabular-nums text-muted">
        {{ teil.teil_score }} / {{ teil.teil_max_score }}
      </span>
    </div>

    <template v-for="c in teil.criteria" :key="c.criterion_name">
      <div v-if="c.issue" class="flex gap-2 rounded-leaf bg-amber-500/10 px-3 py-2">
        <i class="pi pi-exclamation-circle mt-0.5 shrink-0 text-xs text-amber-600" />
        <p class="text-xs leading-relaxed text-ink">
          <span class="font-semibold">{{ t("sprechen_subject.criterion_issue_label") }} :</span>
          {{ c.issue }}
        </p>
      </div>
      <div v-if="c.model_phrase" class="flex gap-2 rounded-leaf bg-primary/10 px-3 py-2">
        <i class="pi pi-comment mt-0.5 shrink-0 text-xs text-primary" />
        <p class="text-xs italic leading-relaxed text-ink">
          <span class="font-semibold not-italic">{{ t("sprechen_subject.criterion_model_phrase_label") }} :</span>
          „{{ c.model_phrase }}“
        </p>
      </div>
      <div v-if="c.tip" class="flex gap-2 px-1">
        <i class="pi pi-lightbulb mt-0.5 shrink-0 text-xs text-faint" />
        <p class="text-xs leading-relaxed text-muted">
          <span class="font-semibold">{{ t("sprechen_subject.criterion_tip_label") }} :</span>
          {{ c.tip }}
        </p>
      </div>
    </template>

    <!-- Après l'épreuve : pistes officielles et modèle, s'ils existent -->
    <details v-if="teil.loesungshinweise" class="rounded-leaf border border-line bg-card-2/50 px-3 py-2">
      <summary class="cursor-pointer text-xs font-semibold text-primary">
        {{ t("testdaf_sprechen.hints_show") }}
      </summary>
      <p class="mt-2 text-[11px] font-semibold uppercase tracking-wide text-faint">
        {{ t("testdaf_sprechen.hints_title") }}
      </p>
      <p class="mt-1 whitespace-pre-line text-xs leading-relaxed text-ink">{{ teil.loesungshinweise }}</p>
    </details>

    <div v-if="model" class="space-y-2 rounded-leaf border border-primary/20 bg-primary/5 px-3 py-2">
      <p class="text-[11px] font-semibold uppercase tracking-wide text-primary">
        {{ t("testdaf_sprechen.model_answer") }}
      </p>
      <p v-if="model.text" class="whitespace-pre-line text-xs leading-relaxed text-ink">{{ model.text }}</p>
      <audio v-if="model.audio_file" :src="audioUrl(model.audio_file)" controls class="w-full" />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { TeilGradingOut } from "#shared/api";

const props = defineProps<{ teil: TeilGradingOut }>();

const { t } = useI18n();
const { audioUrl } = useTestdafFormat();

const model = computed(() => (props.teil.modellantwort ?? null) as Record<string, any> | null);
</script>