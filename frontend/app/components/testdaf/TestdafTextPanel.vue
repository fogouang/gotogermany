<template>
  <div class="h-full overflow-y-auto pr-4">
    <h3 v-if="title" class="mb-3 text-[0.95rem] font-bold">{{ title }}</h3>
    <!-- Texte échappé avant v-html : seuls (1), (2)... passent en gras -->
    <p v-for="(para, i) in paras" :key="i" class="mb-4 text-[0.95rem] leading-8" v-html="para" />
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ title?: string | null; text?: string | null }>();

const { escapeHtml, paragraphs } = useTestdafFormat();

const paras = computed(() =>
  paragraphs(props.text).map((p) =>
    escapeHtml(p)
      .replace(/^\((\d+)\)/, "<strong>($1)</strong>")
      .replace(/\n/g, "<br>"),
  ),
);
</script>