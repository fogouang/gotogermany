<template>
  <div class="space-y-0.5 text-[0.95rem] leading-6">
    <!-- Texte échappé avant v-html, seuls les <strong> sont ajoutés -->
    <p
      v-for="(line, i) in lines"
      :key="i"
      :class="[line.bold ? 'font-bold' : '', line.spaced ? 'pt-5' : '']"
      v-html="line.html"
    />
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ text?: string | null }>();

const { instructionLines } = useTestdafFormat();
const lines = computed(() => instructionLines(props.text));
</script>