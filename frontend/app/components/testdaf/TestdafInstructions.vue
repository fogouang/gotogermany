<template>
  <div class="space-y-px text-[0.9rem] leading-5">
    <!-- Texte échappé avant v-html, seuls les <strong> sont ajoutés -->
    <p
      v-for="(line, i) in lines"
      :key="i"
      :class="[line.bold ? 'font-bold' : '', line.spaced ? 'pt-2' : '']"
      v-html="line.html"
    />
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ text?: string | null }>();

const { instructionLines } = useTestdafFormat();
const lines = computed(() => instructionLines(props.text));
</script>