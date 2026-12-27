<!-- components/live/LiveChatPanel.vue -->
<template>
  <!-- Chat relayé en temps réel par le backend, rien n'est conservé -->
  <div class="flex flex-1 flex-col">
    <div ref="scrollEl" class="max-h-112 flex-1 space-y-3 overflow-y-auto p-4">
      <p v-if="!messages.length" class="py-6 text-center text-xs text-faint">
        {{ t("live_room.chat_empty") }}
      </p>
      <div
        v-for="(m, i) in messages"
        :key="i"
        class="flex"
        :class="m.slot === mySlot ? 'justify-end' : 'justify-start'"
      >
        <div
          class="max-w-[85%] rounded-card px-3.5 py-2 text-sm"
          :class="m.slot === mySlot ? 'bg-primary text-white' : 'border border-line bg-card-2 text-ink'"
        >
          <p v-if="m.slot !== mySlot" class="mb-0.5 text-[11px] font-bold text-faint">
            {{ authorName(m) }}
          </p>
          {{ m.text }}
        </div>
      </div>
    </div>
    <form class="flex gap-2 border-t border-line p-3" @submit.prevent="submit">
      <InputText
        v-model="draft"
        class="min-w-0 flex-1"
        :placeholder="t('live_room.chat_placeholder')"
        :aria-label="t('live_room.chat_label')"
      />
      <Button type="submit" icon="pi pi-send" :disabled="!draft.trim()" :aria-label="t('live_room.send')" />
    </form>
  </div>
</template>

<script setup lang="ts">
import type { LiveChatMessage, LiveParticipant } from "#shared/liveSessionWebSocketTypes";

const props = defineProps<{
  messages: LiveChatMessage[];
  mySlot: number;
  participants: LiveParticipant[];
}>();

const emit = defineEmits<{ send: [text: string] }>();

const { t } = useI18n();

const draft = ref("");
const scrollEl = ref<HTMLElement | null>(null);

function authorName(m: LiveChatMessage) {
  const p = props.participants.find((x) => x.slot === m.slot);
  if (p?.name) return p.name;
  return m.from === "examiner" ? t("live_room.examiner") : t("live_room.candidate");
}

function submit() {
  const text = draft.value.trim();
  if (!text) return;
  draft.value = "";
  emit("send", text);
}

watch(
  () => props.messages.length,
  async () => {
    await nextTick();
    if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight;
  },
);
</script>