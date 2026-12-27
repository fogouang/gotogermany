<!-- components/live/LiveParticipantsPanel.vue -->
<template>
  <ul class="flex-1 space-y-2 overflow-y-auto p-4">
    <li
      v-for="p in sorted"
      :key="p.slot"
      class="flex items-center gap-3 rounded-leaf border p-3"
      :class="p.slot === mySlot ? 'border-primary/30 bg-primary/10' : 'border-line'"
    >
      <span
        class="flex size-10 shrink-0 items-center justify-center rounded-full text-sm font-black"
        :class="p.role === 'examiner' ? 'bg-card-2 text-muted' : 'bg-primary text-white'"
      >
        <i v-if="p.role === 'examiner'" class="pi pi-verified" />
        <template v-else>{{ initials(nameOf(p)) }}</template>
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate text-sm font-semibold text-ink">
          {{ nameOf(p) }}<span v-if="p.slot === mySlot" class="font-normal text-muted"> · {{ t("live_room.you") }}</span>
        </p>
        <p class="text-xs" :class="stateTone(p)">{{ stateLabel(p) }}</p>
      </div>
      <i
        v-if="p.connected"
        :class="isSpeaking(p) ? 'pi pi-volume-up text-emerald-600' : 'pi pi-volume-off text-faint'"
      />
    </li>
  </ul>
</template>

<script setup lang="ts">
import type { LiveParticipant } from "#shared/liveSessionWebSocketTypes";

const props = defineProps<{
  participants: LiveParticipant[];
  mySlot: number;
  speakingSlots: number[];
  localSpeaking: boolean;
  /** Avant le live : afficher prêt / en préparation pour les candidats */
  showReady: boolean;
}>();

const { t } = useI18n();

const sorted = computed(() => [...props.participants].sort((a, b) => a.slot - b.slot));

function nameOf(p: LiveParticipant) {
  return p.name || (p.role === "examiner" ? t("live_room.examiner") : t("live_room.candidate"));
}

function initials(name: string) {
  return name
    .split(" ")
    .filter(Boolean)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function isSpeaking(p: LiveParticipant) {
  return p.slot === props.mySlot ? props.localSpeaking : props.speakingSlots.includes(p.slot);
}

function stateLabel(p: LiveParticipant) {
  if (!p.connected) return t("live_room.waiting_join");
  if (props.showReady && p.role === "student") {
    return p.ready ? t("live_room.ready") : t("live_room.preparing");
  }
  return p.role === "examiner" ? t("live_room.examiner") : t("live_room.candidate");
}

function stateTone(p: LiveParticipant) {
  if (!p.connected) return "text-faint";
  if (props.showReady && p.role === "student") return p.ready ? "text-emerald-600" : "text-amber-600";
  return "text-muted";
}
</script>