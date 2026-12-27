<!-- components/live/LiveVideoStage.vue -->
<template>
  <!-- Fond sombre volontaire : scène vidéo, identique en clair et en sombre -->
  <div class="relative overflow-hidden rounded-card border border-line bg-[#0b1220] shadow-soft">
    <div
      class="absolute inset-x-0 top-0 z-10 flex flex-wrap items-center justify-between gap-2 bg-linear-to-b from-black/70 to-transparent px-4 py-3"
    >
      <div class="flex items-center gap-2">
        <span
          class="inline-flex items-center gap-1.5 rounded-full bg-red-600 px-2.5 py-1 text-[11px] font-bold uppercase tracking-widest text-white"
        >
          <span class="size-2 animate-pulse rounded-full bg-white" />
          {{ t("live_room.live_badge") }}
        </span>
        <span v-if="label" class="rounded-full bg-white/15 px-2.5 py-1 text-xs font-semibold text-white backdrop-blur">
          {{ label }}
        </span>
      </div>
      <span class="rounded-full bg-white/15 px-2.5 py-1 text-xs font-semibold tabular-nums text-white backdrop-blur">
        {{ elapsedTime }}
      </span>
    </div>

    <div class="grid gap-1" :class="gridClass">
      <div
        v-if="!participants.length"
        class="flex aspect-video w-full items-center justify-center bg-black text-sm text-white/60"
      >
        {{ t("live_room.waiting_participants") }}
      </div>

      <div v-for="p in participants" :key="p.slot" class="relative aspect-video w-full bg-black">
        <video
          :ref="(el) => onRemoteVideo(p.slot, el)"
          autoplay
          playsinline
          class="h-full w-full object-cover"
        />
        <div v-if="speakingSlots.includes(p.slot)" class="absolute bottom-12 right-3 flex items-end gap-1">
          <span
            v-for="i in 5"
            :key="i"
            class="w-1.5 rounded-full bg-white/90"
            :style="{
              height: `${8 + (i % 3) * 8}px`,
              animation: `pulse 0.6s ease-in-out ${i * 90}ms infinite alternate`,
            }"
          />
        </div>
        <span
          class="absolute bottom-3 right-3 flex max-w-[70%] items-center gap-1.5 truncate rounded-full bg-black/60 px-2.5 py-1 text-xs font-medium text-white backdrop-blur-sm"
        >
          <i :class="p.role === 'examiner' ? 'pi pi-verified' : 'pi pi-user'" class="text-[10px]" />
          {{ displayName(p) }}
        </span>
      </div>

      <!-- Vous, en tuile quand plusieurs personnes sont à l'écran -->
      <div v-if="isGrid" class="relative aspect-video w-full bg-black">
        <video
          ref="localVideoEl"
          autoplay
          muted
          playsinline
          class="h-full w-full object-cover"
          :class="localSpeaking ? 'ring-2 ring-inset ring-primary' : ''"
        />
        <span
          class="absolute bottom-3 left-3 flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[10px] font-semibold text-white"
        >
          <i class="pi pi-microphone text-[10px]" :class="micEnabled ? '' : 'text-red-400'" />
          {{ t("live_room.you") }}
        </span>
      </div>
    </div>

    <!-- Vous, en vignette sur le flux principal (un seul interlocuteur) -->
    <div
      v-if="!isGrid"
      class="absolute bottom-4 left-4 h-24 w-36 overflow-hidden rounded-leaf border-2 border-white/30 bg-black shadow-lg sm:h-32 sm:w-52"
    >
      <video
        ref="localVideoEl"
        autoplay
        muted
        playsinline
        class="h-full w-full object-cover"
        :class="localSpeaking ? 'ring-2 ring-inset ring-primary' : ''"
      />
      <span
        class="absolute bottom-1.5 left-2 flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[10px] font-semibold text-white"
      >
        <i class="pi pi-microphone text-[10px]" :class="micEnabled ? '' : 'text-red-400'" />
        {{ t("live_room.you") }}
      </span>
    </div>

    <span
      v-if="handRaised"
      class="absolute left-4 top-16 z-10 inline-flex items-center gap-2 rounded-full bg-amber-500 px-3 py-1.5 text-xs font-bold text-white"
    >
      ✋ {{ t("live_room.hand_raised") }}
    </span>
  </div>
</template>

<script setup lang="ts">
import type { ComponentPublicInstance } from "vue";
import type { LiveParticipant } from "#shared/liveSessionWebSocketTypes";

const props = withDefaults(
  defineProps<{
    participants: LiveParticipant[];
    speakingSlots: number[];
    localStream: MediaStream | null;
    localSpeaking: boolean;
    micEnabled: boolean;
    elapsedTime: string;
    label?: string;
    handRaised?: boolean;
  }>(),
  { label: "", handRaised: false },
);

const emit = defineEmits<{ attach: [slot: number, el: HTMLVideoElement] }>();

const { t } = useI18n();

const isGrid = computed(() => props.participants.length > 1);

const gridClass = computed(() => {
  if (!isGrid.value) return "grid-cols-1";
  return props.participants.length + 1 <= 4 ? "grid-cols-2" : "grid-cols-2 lg:grid-cols-3";
});

function displayName(p: LiveParticipant) {
  return p.name || (p.role === "examiner" ? t("live_room.examiner") : t("live_room.candidate"));
}

function onRemoteVideo(slot: number, el: Element | ComponentPublicInstance | null) {
  if (el instanceof HTMLVideoElement) emit("attach", slot, el);
}

const localVideoEl = ref<HTMLVideoElement | null>(null);

watch(
  [() => props.localStream, localVideoEl],
  ([stream, el]) => {
    if (el && el.srcObject !== stream) el.srcObject = stream;
  },
  { immediate: true, flush: "post" },
);
</script>