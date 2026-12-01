<template>
  <!-- Grille : la zone de travail garde au moins 26rem ; sur un très petit écran,
       c'est la page entière qui défile, pas chaque colonne -->
  <div
    class="grid h-full grid-rows-[auto_auto_minmax(26rem,1fr)_auto] overflow-y-auto"
  >
    <!-- Bande du module : segments (Aufgabe en cours plus haute) et nom du module -->
    <header class="bg-td-blue px-5 pt-1.5 pb-1 text-white">
      <div class="flex items-end justify-between gap-4">
        <div>
          <div class="flex items-end gap-1.5" aria-hidden="true">
            <span
              v-for="n in aufgabeCount"
              :key="n"
              :class="[
                'block w-5 bg-white',
                n === aufgabe ? 'h-2.5' : 'h-0.75 opacity-80',
              ]"
            />
          </div>
          <p class="mt-1 text-2xl uppercase leading-none tracking-wide">
            {{ moduleName }}
          </p>
        </div>
        <p class="truncate pb-0.5 text-lg">{{ rightLabel }}</p>
      </div>
    </header>

    <!-- Bande de consigne, compacte -->
    <section class="relative border-b-2 border-td-blue bg-td-band">
      <div class="flex gap-6 px-5 pt-3 pb-10">
        <div class="flex w-36 shrink-0 items-start gap-2">
          <span class="pt-3 text-sm">{{ t("testdaf.aufgabe") }}</span>
          <span class="text-5xl leading-none">{{ aufgabe }}</span>
          <span class="pt-4 text-2xl leading-none">/{{ aufgabeCount }}</span>
        </div>
        <!-- Consigne longue : elle défile seule, la zone de travail reste grande -->
        <TestdafInstructions
          class="max-h-[28vh] min-w-0 flex-1 overflow-y-auto pr-2"
          :text="instructions"
        />
        <img
          v-if="contextImage && !imageFailed"
          :src="contextImage"
          alt=""
          class="h-28 w-40 shrink-0 object-cover grayscale"
          @error="imageFailed = true"
        />
      </div>
      <TestdafTimer
        class="absolute -bottom-10 left-8 z-10"
        :remaining="remaining"
      />
      <TestdafToolbar
        class="absolute -bottom-6 right-4 z-10"
        :show-volume="showVolume"
        :show-marker="showMarker"
      />
    </section>

    <main class="min-h-0 overflow-hidden pt-12">
      <slot />
    </main>

    <!-- Pied de page : marque et boutons -->
    <footer class="relative border-t-2 border-td-blue bg-white px-5 pt-3 pb-2">
      <p class="text-2xl leading-none text-gray-500">GoToGermany</p>
      <p class="mt-0.5 text-xs text-gray-500">{{ t("testdaf.brand_line") }}</p>
      <div class="absolute -top-6 right-4 flex gap-4">
        <button
          type="button"
          :class="BTN"
          :disabled="busy"
          @click="emit('finish')"
        >
          {{ t("testdaf.finish") }}
        </button>
        <button
          v-if="nextNumber"
          type="button"
          :class="BTN"
          :disabled="busy"
          @click="emit('next')"
        >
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
  "min-w-36 bg-td-red px-6 py-2.5 text-base text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] transition-colors hover:bg-td-red-dark disabled:opacity-60";

const imageFailed = ref(false);
watch(
  () => props.contextImage,
  () => (imageFailed.value = false),
);
</script>
