<template>
  <div class="w-full">
    <p v-if="title" class="mb-1 text-sm font-bold">{{ title }}</p>
    <div class="border border-gray-300 bg-gray-200">
      <p class="flex items-center gap-3 border-b border-white px-4 py-1.5 text-lg font-bold text-gray-500">
        <i class="pi pi-volume-up text-xs" />
        {{ t("testdaf.player.audio") }}
      </p>
      <!-- Aucun contrôle : le texte s'entend une seule fois -->
      <div class="flex items-center gap-3 px-4 py-2 text-lg font-bold tabular-nums text-gray-600">
        <span>{{ clock(current) }} / {{ clock(total) }}</span>
        <span class="h-2 flex-1 overflow-hidden rounded-full bg-gray-400">
          <span class="block h-full bg-td-blue transition-[width] duration-300" :style="{ width: `${pct}%` }" />
        </span>
      </div>
    </div>
    <p v-if="missing" class="mt-2 text-sm text-td-red">{{ t("testdaf.player.audio_missing") }}</p>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ title?: string | null; current: number; total: number; missing: boolean }>();

const { t } = useI18n();
const { clock } = useTestdafFormat();

const pct = computed(() => (props.total > 0 ? Math.min(100, (props.current / props.total) * 100) : 0));
</script>