<!-- components/live/LiveStatusPanel.vue -->
<template>
  <!-- Signaux réels uniquement -->
  <div class="flex-1 space-y-3 overflow-y-auto p-4">
    <div
      v-for="row in rows"
      :key="row.label"
      class="flex items-center justify-between rounded-leaf border p-3 text-sm"
      :class="row.on ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-600' : 'border-red-500/30 bg-red-500/10 text-red-600'"
    >
      <span class="font-semibold">{{ row.label }}</span>
      <span class="text-xs font-bold uppercase tracking-widest">
        {{ row.on ? t("live_room.state_on") : t("live_room.state_off") }}
      </span>
    </div>
    <p v-if="note" class="rounded-leaf border border-line bg-card-2 p-3 text-xs text-muted">{{ note }}</p>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ micEnabled: boolean; cameraEnabled: boolean; note?: string }>();

const { t } = useI18n();

const rows = computed(() => [
  { label: t("live_room.mic"), on: props.micEnabled },
  { label: t("live_room.camera"), on: props.cameraEnabled },
]);
</script>