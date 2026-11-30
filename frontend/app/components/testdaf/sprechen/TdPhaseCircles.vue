<!-- app/components/testdaf/sprechen/TdPhaseCircles.vue -->
<template>
  <!-- Cercles des phases : temps de chaque phase, compte à rebours sur la phase en cours -->
  <div class="flex items-start gap-6" role="timer">
    <div
      v-for="c in circles"
      :key="c.index"
      :class="[
        'flex h-24 w-24 flex-col items-center justify-center gap-1 rounded-full border-[6px] border-td-blue-dark bg-white shadow-[0_6px_10px_rgba(0,0,0,0.25)] transition',
        c.state === 'active' ? 'ring-4 ring-td-red/40' : '',
        c.state === 'done' ? 'opacity-50' : '',
      ]"
    >
      <span
        v-if="c.showClock"
        :class="['text-lg font-bold leading-none tabular-nums', c.warn ? 'text-td-red' : 'text-td-blue']"
      >
        {{ clock(c.seconds) }}
      </span>
      <TdPhaseIcon :icon="c.icon" class="h-7 text-td-blue-dark" />
    </div>
  </div>
</template>

<script setup lang="ts">
import TdPhaseIcon from "~/components/testdaf/sprechen/TdPhaseIcon.vue";
import type { TestDafStep } from "~/composables/useTestDafSprechen";

const props = defineProps<{ steps: TestDafStep[]; stepIndex: number; secondsLeft: number }>();

const { clock } = useTestdafFormat();

// Fin de la parole : les 10 dernières secondes en rouge
const WARN_SECONDS = 10;

const circles = computed(() =>
  props.steps.flatMap((step, index) => {
    if (!step.icon) return [];
    const state = index < props.stepIndex ? "done" : index === props.stepIndex ? "active" : "pending";
    const seconds = state === "active" ? props.secondsLeft : state === "done" ? 0 : step.seconds;
    return [
      {
        index,
        icon: step.icon,
        state,
        seconds,
        showClock: step.seconds > 0,
        warn: state === "active" && step.kind === "speak" && seconds <= WARN_SECONDS,
      },
    ];
  }),
);
</script>