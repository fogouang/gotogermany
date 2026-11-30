<template>
  <div class="flex h-full flex-col">
    <!-- Bande du module : segments (Aufgabe en cours plus haute) et nom du module -->
    <header class="shrink-0 bg-td-blue px-5 pt-2 pb-1 text-white">
      <div class="flex items-end justify-between gap-4">
        <div>
          <div class="flex items-end gap-1.5" aria-hidden="true">
            <span
              v-for="n in aufgabeCount"
              :key="n"
              :class="['block w-5 bg-white', n === aufgabe ? 'h-3' : 'h-0.75 opacity-80']"
            />
          </div>
          <p class="mt-1 text-[2rem] uppercase leading-none tracking-wide">{{ moduleName }}</p>
        </div>
        <p class="truncate pb-1 text-xl">{{ rightLabel }}</p>
      </div>
    </header>

    <!-- Bande de consigne -->
    <section class="relative shrink-0 border-b-2 border-td-blue bg-td-band">
      <div class="flex gap-8 px-5 pt-4 pb-12">
        <div class="flex w-44 shrink-0 items-start gap-3">
          <span class="pt-5 text-base">{{ t("testdaf.aufgabe") }}</span>
          <span class="text-6xl leading-none">{{ aufgabe }}</span>
          <span class="pt-6 text-3xl leading-none">/{{ aufgabeCount }}</span>
        </div>
        <TestdafInstructions class="min-w-0 flex-1" :text="instructions" />
        <img
          v-if="contextImage && !imageFailed"
          :src="contextImage"
          alt=""
          class="h-36 w-52 shrink-0 object-cover grayscale"
          @error="imageFailed = true"
        />
      </div>
      <TestdafTimer class="absolute -bottom-12 left-8 z-10" :remaining="remaining" />
      <TestdafToolbar
        class="absolute -bottom-6 right-4 z-10"
        :show-volume="showVolume"
        :show-marker="showMarker"
      />
    </section>

    <main class="min-h-0 flex-1 overflow-hidden pt-14">
      <slot />
    </main>

    <!-- Pied de page : marque et boutons -->
    <footer class="relative shrink-0 border-t-2 border-td-blue bg-white px-5 pt-4 pb-3">
      <p class="text-3xl leading-none text-gray-500">GoToGermany</p>
      <p class="mt-1 text-sm text-gray-500">{{ t("testdaf.brand_line") }}</p>
      <div class="absolute -top-7 right-4 flex gap-4">
        <button type="button" :class="BTN" :disabled="busy" @click="emit('finish')">
          {{ t("testdaf.finish") }}
        </button>
        <button v-if="nextNumber" type="button" :class="BTN" :disabled="busy" @click="emit('next')">
          {{ t("testdaf.next_aufgabe", { n: nextNumber }) }}
        </button>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import TestdafInstructions from "~/components/testdaf/TestdafInstructions.vue";
import TestdafTimer from "~/components/testdaf/TestdafTimer.vue";
import TestdafToolbar from "~/components/testdaf/TestdafToolbar.vue";

const props = defineProps<{
  moduleName: string;
  rightLabel: string;
  aufgabe: number;
  aufgabeCount: number;
  instructions?: string | null;
  remaining: number;
  contextImage: string;
  showVolume: boolean;
  showMarker: boolean;
  nextNumber: number | null;
  busy: boolean;
}>();

const emit = defineEmits<{ next: []; finish: [] }>();

const { t } = useI18n();

const BTN =
  "min-w-40 bg-td-red px-6 py-3 text-lg text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] transition-colors hover:bg-td-red-dark disabled:opacity-60";

const imageFailed = ref(false);
watch(
  () => props.contextImage,
  () => (imageFailed.value = false),
);
</script>