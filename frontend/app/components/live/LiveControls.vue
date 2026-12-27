<!-- components/live/LiveControls.vue -->
<template>
  <div class="flex flex-wrap items-center justify-center gap-2 rounded-card border border-line bg-card p-3 shadow-soft">
    <button
      type="button"
      class="rounded-leaf border p-3 transition-all hover:-translate-y-0.5"
      :class="micEnabled ? 'border-line bg-card-2 text-ink' : 'border-transparent bg-red-600 text-white'"
      :aria-label="micEnabled ? t('live_room.mic_off') : t('live_room.mic_on')"
      :title="micEnabled ? t('live_room.mic_off') : t('live_room.mic_on')"
      @click="emit('toggle-mic')"
    >
      <i class="pi pi-microphone" />
    </button>
    <button
      type="button"
      class="rounded-leaf border p-3 transition-all hover:-translate-y-0.5"
      :class="cameraEnabled ? 'border-line bg-card-2 text-ink' : 'border-transparent bg-red-600 text-white'"
      :aria-label="cameraEnabled ? t('live_room.cam_off') : t('live_room.cam_on')"
      :title="cameraEnabled ? t('live_room.cam_off') : t('live_room.cam_on')"
      @click="emit('toggle-camera')"
    >
      <i class="pi pi-video" />
    </button>
    <button
      v-if="showHand"
      type="button"
      class="rounded-leaf border p-3 transition-all hover:-translate-y-0.5"
      :class="handRaised ? 'border-transparent bg-amber-500 text-white' : 'border-line bg-card-2 text-ink'"
      :aria-label="t('live_room.raise_hand')"
      :title="t('live_room.raise_hand')"
      @click="emit('toggle-hand')"
    >
      ✋
    </button>
    <button
      type="button"
      class="ml-1 inline-flex items-center gap-2 rounded-leaf bg-red-600 px-5 py-3 text-sm font-semibold text-white transition-transform hover:-translate-y-0.5"
      :aria-label="leaveLabel"
      @click="emit('leave')"
    >
      <i class="pi pi-phone text-sm" style="transform: rotate(135deg)" />
      {{ leaveLabel }}
    </button>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  micEnabled: boolean;
  cameraEnabled: boolean;
  leaveLabel: string;
  showHand?: boolean;
  handRaised?: boolean;
}>();

const emit = defineEmits<{
  "toggle-mic": [];
  "toggle-camera": [];
  "toggle-hand": [];
  leave: [];
}>();

const { t } = useI18n();
</script>