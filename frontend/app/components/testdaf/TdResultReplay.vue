<template>
  <div v-if="file" class="rounded-card border border-line px-4 py-3">
    <p class="mb-2 font-bold">{{ t("testdaf.result.replay") }}</p>
    <audio controls preload="none" :src="audioUrl(file)" class="w-full" />
  </div>
</template>

<script setup lang="ts">
import type { TeilResultResponse } from "#shared/api";

const props = defineProps<{ teil: TeilResultResponse }>();

const { t } = useI18n();
const { audioUrl } = useTestdafFormat();

// Hörtext seul (phase « media »), sinon l'audio de l'Aufgabe (sujets anciens)
const file = computed<string>(() => {
  const phases: any[] = props.teil.config?.phases || [];
  return phases.find((p) => p?.type === "media")?.file || props.teil.config?.audio_file || "";
});
</script>