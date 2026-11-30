<!-- app/components/testdaf/sprechen/TdSprechenShell.vue -->
<template>
  <div class="flex h-full flex-col">
    <TdSprechenHeader
      :right-label="rightLabel"
      :aufgabe="aufgabe"
      :aufgabe-count="aufgabeCount"
    />

    <!-- Bande de consigne : numéro, situation, tâche en gras, photo -->
    <section class="relative shrink-0 border-b-2 border-td-blue bg-td-band">
      <div class="flex gap-8 px-5 pt-4 pb-14">
        <div class="flex w-44 shrink-0 items-start gap-3">
          <span class="pt-5 text-base">{{ t("testdaf.aufgabe") }}</span>
          <span class="text-6xl leading-none">{{ aufgabe }}</span>
          <span class="pt-6 text-3xl leading-none">/{{ aufgabeCount }}</span>
        </div>

        <div class="min-w-0 flex-1 space-y-1.5 text-[0.95rem] leading-6">
          <p v-if="situation">{{ situation }}</p>
          <p v-for="(line, i) in taskLines" :key="i" class="font-bold">
            {{ line }}
          </p>
        </div>

        <img
          v-if="contextImage && !imageFailed"
          :src="contextImage"
          alt=""
          class="h-36 w-52 shrink-0 object-cover grayscale"
          @error="imageFailed = true"
        />
      </div>

      <!-- Cercles des phases, puis le statut à leur droite, sous la ligne de la bande -->
      <div class="absolute -bottom-12 left-8 z-10 flex items-end gap-8">
        <TdPhaseCircles
          :steps="steps"
          :step-index="stepIndex"
          :seconds-left="secondsLeft"
        />
        <div class="flex h-12 items-center">
          <slot name="status" />
        </div>
      </div>

      <TestdafToolbar
        class="absolute -bottom-6 right-4 z-10"
        :show-volume="true"
        :show-marker="false"
      />
    </section>

    <main class="min-h-0 flex-1 overflow-y-auto pt-20">
      <slot />
    </main>

    <!-- Pied de page : marque et boutons -->
    <footer
      class="relative shrink-0 border-t-2 border-td-blue bg-white px-5 pt-4 pb-3"
    >
      <p class="text-3xl leading-none text-gray-500">GoToGermany</p>
      <p class="mt-1 text-sm text-gray-500">{{ t("testdaf.brand_line") }}</p>
      <div class="absolute -top-7 right-4 flex gap-4">
        <button type="button" :class="BTN" @click="emit('finish')">
          {{ t("testdaf.finish") }}
        </button>
        <button
          v-if="aufgabe < aufgabeCount"
          type="button"
          :class="BTN"
          @click="emit('next')"
        >
          {{ t("testdaf.next_aufgabe", { n: aufgabe + 1 }) }}
        </button>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import TestdafToolbar from "~/components/testdaf/TestdafToolbar.vue";
import TdSprechenHeader from "~/components/testdaf/sprechen/TdSprechenHeader.vue";
import TdPhaseCircles from "~/components/testdaf/sprechen/TdPhaseCircles.vue";
import type { TestDafStep } from "~/composables/useTestDafSprechen";

const props = defineProps<{
  rightLabel: string;
  aufgabe: number;
  aufgabeCount: number;
  situation?: string | null;
  instructions?: string | null;
  contextImage: string;
  steps: TestDafStep[];
  stepIndex: number;
  secondsLeft: number;
}>();

const emit = defineEmits<{ next: []; finish: [] }>();

const { t } = useI18n();

const BTN =
  "min-w-40 bg-td-red px-6 py-3 text-lg text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] transition-colors hover:bg-td-red-dark";

// La tâche s'affiche en gras, une phrase par ligne, comme à l'examen
const taskLines = computed(() =>
  String(props.instructions || "")
    .replace(/\s+/g, " ")
    .trim()
    .split(/(?<=[.!?])\s+(?=[A-ZÄÖÜ„])/)
    .filter(Boolean),
);

const imageFailed = ref(false);
watch(
  () => props.contextImage,
  () => (imageFailed.value = false),
);
</script>
