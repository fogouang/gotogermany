<template>
  <div v-if="hasContent" class="space-y-4">
    <!-- Thema (Schreiben 1), si pas déjà affiché comme topic -->
    <p v-if="src.thema && !question.content?.topic" class="text-base font-bold text-ink">
      {{ src.thema }}
    </p>

    <!-- Fragestellung (Schreiben 2) -->
    <div v-if="src.fragestellung" class="rounded-leaf border border-primary/20 bg-primary/5 px-4 py-3">
      <p class="text-xs font-semibold uppercase tracking-wide text-primary mb-1">Fragestellung</p>
      <p class="text-sm font-medium text-ink">{{ src.fragestellung }}</p>
    </div>

    <!-- Texte à résumer -->
    <article v-if="body" class="rounded-card border border-line bg-card-2 p-5 space-y-3">
      <h3 v-if="title" class="text-base font-bold text-ink">{{ title }}</h3>
      <p v-for="(para, i) in paragraphs" :key="i" class="text-[15px] leading-relaxed text-ink">
        {{ para }}
      </p>
    </article>

    <!-- Graphique -->
    <TestdafGrafik v-if="src.grafik?.labels?.length" :grafik="src.grafik" />
  </div>
</template>

<script setup lang="ts">
import TestdafGrafik from "~/components/session/TestdafGrafik.vue";

const props = defineProps<{ teil: any; question: any }>();

// Les champs TestDaF peuvent être rangés dans la config du Teil ou dans le contenu de la question
const src = computed<Record<string, any>>(() => ({
  ...(props.teil?.config || {}),
  ...(props.question?.content || {}),
}));

const body = computed(() => String(src.value.stimulus_text || "").trim());

// Première ligne courte isolée = titre du texte
const blocks = computed(() => body.value.split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean));
const title = computed(() => {
  const first = blocks.value[0] || "";
  return blocks.value.length > 1 && !first.includes("\n") && first.length <= 90 && !/[.!?]$/.test(first)
    ? first
    : "";
});
const paragraphs = computed(() => (title.value ? blocks.value.slice(1) : blocks.value));

const hasContent = computed(
  () =>
    !!(
      body.value ||
      src.value.fragestellung ||
      src.value.grafik?.labels?.length ||
      (src.value.thema && !props.question.content?.topic)
    ),
);
</script>