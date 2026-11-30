<!-- app/components/testdaf/sprechen/TdSprechenText.vue -->
<template>
  <!-- Texte à résumer (Aufgabe 3) : article pleine largeur -->
  <article v-if="article" class="max-w-4xl">
    <h2 v-if="title" class="mb-3 text-lg font-bold">{{ title }}</h2>
    <p v-for="(p, i) in paragraphs" :key="i" class="mb-3 text-[0.95rem] leading-7">{{ p }}</p>
  </article>

  <!-- Annonce ou information (Aufgabe 7) : encadré -->
  <div v-else class="w-full max-w-sm border-2 border-td-blue px-4 py-3">
    <p v-if="title" class="mb-1 font-bold">{{ title }}</p>
    <p v-for="(p, i) in paragraphs" :key="i" :class="['text-[0.95rem] leading-6', i === 0 ? 'font-bold' : '']">
      {{ p }}
    </p>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ text: string; title?: string | null; article: boolean }>();

const paragraphs = computed(() =>
  props.text
    .split(/\n+/)
    .map((s) => s.trim())
    .filter(Boolean),
);
</script>