<!-- app/components/testdaf/sprechen/TdPhaseIcon.vue -->
<template>
  <!-- Pictogrammes des cercles du Sprechen, dessinés comme à l'examen -->
  <svg :viewBox="VIEWBOX[icon]" fill="currentColor" aria-hidden="true">
    <!-- Bulle de réflexion : préparation -->
    <g v-if="icon === 'prep'">
      <circle cx="22" cy="13" r="9" />
      <circle cx="31" cy="11" r="8" />
      <circle cx="37" cy="18" r="7" />
      <circle cx="15" cy="18" r="7" />
      <rect x="15" y="15" width="22" height="10" rx="5" />
      <circle cx="10" cy="29" r="3" />
      <circle cx="5" cy="33" r="2" />
    </g>

    <!-- Livre et bulle : lire le texte -->
    <g v-else-if="icon === 'read'">
      <g fill="none" stroke="currentColor" stroke-width="2.5">
        <path d="M3 7h13a4 4 0 0 1 4 4v19a3 3 0 0 0-3-3H3z" />
        <path d="M37 7H24a4 4 0 0 0-4 4v19a3 3 0 0 1 3-3h14z" />
        <path d="M6 13h9M6 18h9M25 13h9M25 18h9" />
      </g>
      <circle cx="44" cy="9" r="5" />
      <circle cx="50" cy="11" r="4.5" />
      <circle cx="47" cy="15" r="4.5" />
      <circle cx="40" cy="21" r="2" />
    </g>

    <!-- Image : regarder le graphique -->
    <g v-else-if="icon === 'grafik'">
      <rect x="2" y="2" width="40" height="30" fill="none" stroke="currentColor" stroke-width="3" />
      <path d="M6 28 16 15l8 9 5-5 9 9z" />
    </g>

    <!-- Casque : écouter le Beitrag -->
    <g v-else-if="icon === 'listen'">
      <path d="M6 24v-4a14 14 0 0 1 28 0v4" fill="none" stroke="currentColor" stroke-width="4" />
      <rect x="3" y="21" width="9" height="14" rx="2" />
      <rect x="28" y="21" width="9" height="14" rx="2" />
    </g>

    <!-- Micro : parler -->
    <g v-else transform="rotate(45 20 20)">
      <circle cx="20" cy="9" r="8" />
      <path d="M16.5 16h7l-2 20a1.5 1.5 0 0 1-3 0z" />
    </g>
  </svg>
</template>

<script setup lang="ts">
import type { TestDafCircleIcon } from "~/composables/useTestDafSprechen";

defineProps<{ icon: TestDafCircleIcon }>();

const VIEWBOX: Record<TestDafCircleIcon, string> = {
  prep: "0 0 46 36",
  read: "0 0 56 34",
  grafik: "0 0 44 34",
  listen: "0 0 40 38",
  speak: "0 0 40 40",
};
</script>