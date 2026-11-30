<!-- app/components/testdaf/sprechen/TdSprechenStatus.vue -->
<template>
  <!-- Statut de la phase, à droite des cercles. Pendant la parole : pastille rouge et jauge micro -->
  <div v-if="step" class="flex items-center gap-4 whitespace-nowrap">
    <span
      v-if="recording"
      class="inline-flex items-center gap-2 bg-td-red px-3 py-1.5 text-base font-bold text-white shadow-[2px_2px_4px_rgba(0,0,0,0.25)]"
    >
      <span class="size-2.5 animate-pulse rounded-full bg-white" />
      {{ t("testdaf_sprechen.status.speak") }}
    </span>
    <span v-else class="inline-flex items-center gap-2 text-base font-bold text-td-blue">
      <i :class="['pi text-sm', ICONS[step.kind]]" />
      {{ t(`testdaf_sprechen.status.${statusKey}`) }}
    </span>

    <!-- Niveau du micro : rassure l'élève que sa voix est bien captée -->
    <div v-if="recording" class="flex items-center gap-2" :aria-label="t('testdaf_sprechen.mic_level')">
      <i class="pi pi-microphone text-base text-td-red" />
      <div class="flex h-6 items-end gap-1">
        <span
          v-for="i in MIC_BARS"
          :key="i"
          class="w-2 rounded-sm transition-colors duration-150"
          :class="micLevel * MIC_BARS >= i - 0.5 ? 'bg-emerald-500' : 'bg-gray-200'"
          :style="{ height: `${30 + i * 14}%` }"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { TestDafStep, TestDafStepKind } from "~/composables/useTestDafSprechen";

const props = defineProps<{
  step: TestDafStep | null;
  recording: boolean;
  micLevel: number;
}>();

const { t } = useI18n();

const MIC_BARS = 5;

const ICONS: Record<TestDafStepKind, string> = {
  read: "pi-book",
  instructions: "pi-volume-up",
  stimulus: "pi-volume-up",
  prep: "pi-clock",
  prompt: "pi-volume-up",
  speak: "pi-microphone",
};

const statusKey = computed(() => {
  const step = props.step;
  if (!step) return "prep";
  if (step.kind === "stimulus") return "listen";
  if (step.kind === "prep") {
    if (step.icon === "grafik") return "grafik";
    if (step.icon === "read") return "read_text";
    return "prep";
  }
  return step.kind;
});
</script>