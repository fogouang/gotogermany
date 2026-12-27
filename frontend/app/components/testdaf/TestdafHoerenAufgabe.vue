<template>
  <div class="flex h-full gap-10 px-8 pb-4">
    <aside class="w-80 shrink-0 space-y-4">
      <TestdafMediaPlayer
        :title="teil.config?.title"
        :current="mediaCurrent"
        :total="mediaTotal"
        :missing="audioMissing"
      />
      <!-- Son bloqué ou pas encore chargé : reprise à la bonne seconde -->
      <button
        v-if="needsClick"
        type="button"
        class="inline-flex items-center gap-2 bg-td-red px-4 py-2 text-white"
        @click="play"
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
  </div>
</template>

<script setup lang="ts">
import TestdafMediaPlayer from "~/components/testdaf/TestdafMediaPlayer.vue";
import TestdafTeilBody from "~/components/testdaf/TestdafTeilBody.vue";
import { useTestdafAudio } from "~/composables/useTestdafAudio";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any>; elapsed: number }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();
const { audioUrl } = useTestdafFormat();
const { getAudio } = useTestdafAudio();

const volume = useState("td-volume", () => 1);

const { current, currentIndex, offset, media, mediaState } = useTestdafPhases(
  toRef(props, "teil"),
  toRef(props, "elapsed"),
);

// Sans son au bout de ce délai, on propose le bouton de reprise
const STALL_DELAY = 4000;

const needsClick = ref(false);
const audioMissing = ref(false);
let playingIndex = -1;
let stallTimer: ReturnType<typeof setTimeout> | null = null;

const mediaTotal = computed(() => media.value?.duration ?? 0);
const mediaCurrent = computed(() => {
  if (mediaState.value === "playing") return Math.min(offset.value, mediaTotal.value);
  return mediaState.value === "after" ? mediaTotal.value : 0;
});

function clearStall() {
  if (stallTimer) clearTimeout(stallTimer);
  stallTimer = null;
}

// Se place à la seconde où l'audio doit être (reprise, connexion lente)
function seek() {
  const el = getAudio();
  if (playingIndex < 0 || !Number.isFinite(el.duration)) return;
  if (Math.abs(el.currentTime - offset.value) > 1.5) el.currentTime = Math.min(offset.value, el.duration);
}

// play() est appelé sans attendre le chargement : certains téléphones ne
// chargent rien tant que la lecture n'est pas demandée.
async function play() {
  const el = getAudio();
  const index = playingIndex;
  if (index < 0) return;
  needsClick.value = false;
  clearStall();
  stallTimer = setTimeout(() => {
    if (index === playingIndex && !el.ended && (el.paused || el.readyState < 3)) needsClick.value = true;
  }, STALL_DELAY);
  if (el.error) el.load();
  if (el.readyState >= 1) seek();
  el.volume = volume.value;
  try {
    await el.play();
  } catch {
    // Phase déjà changée entre-temps : rien à signaler
    if (index === playingIndex) needsClick.value = true;
  }
}

// Joue l'audio de la phase en cours
function sync() {
  const el = getAudio();
  const p = current.value;
  if (!p || !AUDIO_PHASES.has(p.type) || !p.file) {
    playingIndex = -1;
    clearStall();
    el.pause();
    needsClick.value = false;
    return;
  }
  if (playingIndex === currentIndex.value) return;
  playingIndex = currentIndex.value;
  audioMissing.value = false;
  el.src = audioUrl(p.file);
  play();
}

function onPlaying() {
  if (playingIndex < 0) return;
  clearStall();
  needsClick.value = false;
  audioMissing.value = false;
}

function onAudioError() {
  if (playingIndex < 0) return;
  audioMissing.value = true;
  needsClick.value = true;
}

watch(currentIndex, sync);
watch(volume, (v) => (getAudio().volume = v));

onMounted(() => {
  const el = getAudio();
  el.addEventListener("loadedmetadata", seek);
  el.addEventListener("playing", onPlaying);
  el.addEventListener("error", onAudioError);
  sync();
});

onBeforeUnmount(() => {
  const el = getAudio();
  playingIndex = -1;
  clearStall();
  el.removeEventListener("loadedmetadata", seek);
  el.removeEventListener("playing", onPlaying);
  el.removeEventListener("error", onAudioError);
  el.pause();
});
</script>