<template>
  <div class="flex h-full gap-10 px-8 pb-4">
    <aside class="w-80 shrink-0 space-y-4">
      <TestdafMediaPlayer
        :title="teil.config?.title"
        :current="mediaCurrent"
        :total="mediaTotal"
        :missing="audioMissing"
      />
      <!-- Lecture refusée par le navigateur (rechargement) : reprise à la bonne seconde -->
      <button
        v-if="needsClick"
        type="button"
        class="inline-flex items-center gap-2 bg-td-red px-4 py-2 text-white"
        @click="play(offset)"
      >
        <i class="pi pi-play" />
        {{ t("testdaf.player.resume_audio") }}
      </button>
    </aside>

    <div class="min-w-0 flex-1">
      <TestdafTeilBody
        :teil="teil"
        :questions="questions"
        :answers="answers"
        :revealed="mediaState === 'after' || mediaState === 'none'"
        @answer="(id: string, value: any) => emit('answer', id, value)"
      />
    </div>

    <audio ref="audioEl" preload="auto" @error="onAudioError" />
  </div>
</template>

<script setup lang="ts">
import TestdafMediaPlayer from "~/components/testdaf/TestdafMediaPlayer.vue";
import TestdafTeilBody from "~/components/testdaf/TestdafTeilBody.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any>; elapsed: number }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();
const { audioUrl } = useTestdafFormat();
const volume = useState("td-volume", () => 1);

const { current, currentIndex, offset, media, mediaState } = useTestdafPhases(
  toRef(props, "teil"),
  toRef(props, "elapsed"),
);

const audioEl = ref<HTMLAudioElement>();
const needsClick = ref(false);
const audioMissing = ref(false);
let playingIndex = -1;

const mediaTotal = computed(() => media.value?.duration ?? 0);
const mediaCurrent = computed(() => {
  if (mediaState.value === "playing") return Math.min(offset.value, mediaTotal.value);
  return mediaState.value === "after" ? mediaTotal.value : 0;
});

async function play(startAt: number) {
  const el = audioEl.value;
  if (!el) return;
  try {
    if (startAt > 0.5 && Number.isFinite(el.duration)) el.currentTime = Math.min(startAt, el.duration);
    el.volume = volume.value;
    await el.play();
    needsClick.value = false;
  } catch {
    needsClick.value = true;
  }
}

// Joue l'audio de la phase en cours, à la position où il doit être
function sync() {
  const el = audioEl.value;
  if (!el) return;
  const p = current.value;
  if (!p || !AUDIO_PHASES.has(p.type) || !p.file) {
    if (playingIndex !== -1) el.pause();
    playingIndex = -1;
    needsClick.value = false;
    return;
  }
  if (playingIndex === currentIndex.value) return;
  playingIndex = currentIndex.value;
  audioMissing.value = false;
  el.src = audioUrl(p.file);
  if (el.readyState >= 1) play(offset.value);
  else el.addEventListener("loadedmetadata", () => play(offset.value), { once: true });
}

function onAudioError() {
  if (playingIndex >= 0) audioMissing.value = true;
}

watch(currentIndex, sync);
watch(volume, (v) => {
  if (audioEl.value) audioEl.value.volume = v;
});

onMounted(sync);
onBeforeUnmount(() => audioEl.value?.pause());
</script>