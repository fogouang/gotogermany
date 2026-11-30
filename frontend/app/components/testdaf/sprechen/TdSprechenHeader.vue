<!-- app/components/testdaf/sprechen/TdSprechenHeader.vue -->
<template>
  <!-- Bande du module : segments (Aufgabe en cours plus haute) et nom du module -->
  <header class="shrink-0 bg-td-blue px-5 pt-2 pb-1 text-white">
    <div class="flex items-end justify-between gap-4">
      <div>
        <div class="flex h-3 items-end gap-1.5" aria-hidden="true">
          <span
            v-for="n in aufgabeCount"
            :key="n"
            :class="['block w-5 bg-white', n === aufgabe ? 'h-3' : 'h-0.75 opacity-80']"
          />
        </div>
        <p class="mt-1 text-[2rem] uppercase leading-none tracking-wide">Sprechen</p>
      </div>
      <p class="truncate pb-1 text-xl">{{ rightLabel }}</p>
    </div>
  </header>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ rightLabel: string; aufgabe?: number; aufgabeCount?: number }>(), {
  aufgabe: 0,
  aufgabeCount: 7,
});
</script>