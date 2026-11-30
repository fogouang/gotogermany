<!-- app/components/testdaf/sprechen/TdSprechenGliederung.vue -->
<template>
  <!-- Folie de la présentation (Aufgabe 5) -->
  <div class="w-full max-w-sm border-2 border-td-blue px-4 py-3">
    <p v-if="title" class="border-b border-td-text pb-1 font-bold">{{ title }}</p>
    <ul class="mt-3 space-y-1.5">
      <li v-for="point in points" :key="point" class="flex gap-3 text-[0.95rem]">
        <span class="mt-2 size-2 shrink-0 bg-td-text" />
        {{ point }}
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
defineProps<{ points: string[]; title?: string | null }>();
</script>