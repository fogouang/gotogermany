<!-- components/live/LiveWaitingPanel.vue -->
<template>
  <div class="overflow-hidden rounded-card border border-line bg-card shadow-soft">
    <div class="px-6 py-10 text-center">
      <div class="relative mx-auto mb-5 size-14">
        <span class="absolute inset-0 animate-ping rounded-full bg-primary/30" />
        <span class="relative flex size-14 items-center justify-center rounded-full bg-primary/10">
          <i class="pi pi-wifi text-lg text-primary" />
        </span>
      </div>
      <p class="text-sm font-medium text-ink">{{ title }}</p>
      <p class="mt-1 text-xs text-muted">{{ hint }}</p>
    </div>

    <div v-if="participants.length" class="border-t border-line">
      <p class="px-4 pt-4 text-xs font-bold uppercase tracking-widest text-faint">
        {{ t("live_room.students_title") }}
      </p>
      <LiveParticipantsPanel
        :participants="participants"
        :my-slot="0"
        :speaking-slots="[]"
        :local-speaking="false"
        :show-ready="true"
      />
    </div>

    <div class="space-y-3 border-t border-line px-6 py-4">
      <p class="text-xs text-muted">{{ t("live_room.start_hint") }}</p>
      <Button
        :label="t('live_room.start_now')"
        icon="pi pi-play"
        class="w-full"
        :disabled="!canStart"
        @click="emit('start')"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { LiveParticipant } from "#shared/liveSessionWebSocketTypes";
import LiveParticipantsPanel from "~/components/live/LiveParticipantsPanel.vue";

defineProps<{
  /** Candidats uniquement */
  participants: LiveParticipant[];
  title: string;
  hint: string;
  canStart: boolean;
}>();

const emit = defineEmits<{ start: [] }>();

const { t } = useI18n();
</script>