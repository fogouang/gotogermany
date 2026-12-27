<!-- components/live/LivePrepPanel.vue -->
<template>
  <div class="overflow-hidden rounded-card border border-primary/30 bg-card shadow-soft">
    <div class="flex items-center gap-2 border-b border-primary/20 bg-primary/10 px-6 py-3">
      <i class="pi pi-pencil text-xs text-primary" />
      <p class="text-xs font-bold uppercase tracking-wide text-primary">Vorbereitungszeit</p>
    </div>

    <div class="space-y-5 px-6 py-8 text-center">
      <i18n-t keypath="live_session.room.prep_text" tag="p" class="mx-auto max-w-sm text-sm leading-relaxed text-muted">
        <template #duration>
          <strong class="text-ink">{{ t("live_session.room.prep_minutes", { n: durationMinutes }) }}</strong>
        </template>
      </i18n-t>

      <div class="relative mx-auto flex size-32 items-center justify-center">
        <span class="absolute inset-0 rounded-full border-4 border-primary/15" />
        <span
          class="absolute inset-0 animate-[spin_6s_linear_infinite] rounded-full border-4 border-primary border-t-transparent"
        />
        <span class="text-2xl font-bold tabular-nums text-ink">{{ timeLeft }}</span>
      </div>

      <Button :label="t('live_session.room.ready')" icon="pi pi-check" :disabled="isReady" @click="emit('ready')" />

      <p v-if="isReady && isGroup" class="text-xs text-muted">
        {{ t("live_room.ready_waiting", { ready: readyCount, total: studentCount }) }}
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  durationMinutes: number;
  timeLeft: string;
  isReady: boolean;
  isGroup: boolean;
  readyCount: number;
  studentCount: number;
}>();

const emit = defineEmits<{ ready: [] }>();

const { t } = useI18n();
</script>