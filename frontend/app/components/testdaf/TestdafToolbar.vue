<template>
  <div class="flex items-center gap-3">
    <template v-if="showVolume">
      <button type="button" :class="FILLED" :aria-label="t('testdaf.volume_down')" :title="t('testdaf.volume_down')" @click="setVolume(-0.1)">
        <i class="pi pi-volume-down text-xl" />
      </button>
      <button type="button" :class="FILLED" :aria-label="t('testdaf.volume_up')" :title="t('testdaf.volume_up')" @click="setVolume(0.1)">
        <i class="pi pi-volume-up text-xl" />
      </button>
      <span class="w-3" />
    </template>

    <button type="button" :class="OUTLINED" :aria-label="t('testdaf.font_smaller')" :title="t('testdaf.font_smaller')" @click="setFont(-1)">
      <span class="relative text-xl font-bold">A<span class="absolute -top-2 -right-3 text-[0.6rem]">▼</span></span>
    </button>
    <button type="button" :class="FILLED" :aria-label="t('testdaf.font_bigger')" :title="t('testdaf.font_bigger')" @click="setFont(1)">
      <span class="relative text-2xl font-bold">A<span class="absolute -top-2 -right-3 text-[0.6rem]">▲</span></span>
    </button>

    <button
      v-if="showMarker"
      type="button"
      :class="[FILLED, markMode ? '' : 'opacity-50']"
      :aria-pressed="markMode"
      :aria-label="t('testdaf.marker')"
      :title="t('testdaf.marker')"
      @click="markMode = !markMode"
    >
      <i class="pi pi-pencil text-xl" />
    </button>
  </div>
</template>

<script setup lang="ts">
defineProps<{ showVolume: boolean; showMarker: boolean }>();

const { t } = useI18n();

const FONT_SCALES = [0.9, 1, 1.1, 1.25, 1.4];
const FONT_KEY = "gtg_testdaf_font";

const fontStep = useState("td-font", () => 1);
const volume = useState("td-volume", () => 1);
const markMode = useState("td-mark", () => true);

const FILLED =
  "flex h-12 w-12 items-center justify-center bg-td-red text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] hover:bg-td-red-dark";
const OUTLINED =
  "flex h-12 w-12 items-center justify-center border-2 border-td-red bg-white text-td-red shadow-[2px_2px_4px_rgba(0,0,0,0.35)]";

// Taille du texte : police racine (tout est en rem) ; la page la remet à zéro en sortant
function applyFont() {
  document.documentElement.style.fontSize = `${(FONT_SCALES[fontStep.value] ?? 1) * 100}%`;
}

function setFont(delta: number) {
  fontStep.value = Math.min(Math.max(fontStep.value + delta, 0), FONT_SCALES.length - 1);
  applyFont();
  try {
    localStorage.setItem(FONT_KEY, String(fontStep.value));
  } catch {
    /* stockage indisponible */
  }
}

function setVolume(delta: number) {
  volume.value = Math.round(Math.min(1, Math.max(0, volume.value + delta)) * 10) / 10;
}

onMounted(() => {
  try {
    const raw = localStorage.getItem(FONT_KEY);
    const v = Number(raw);
    if (raw !== null && Number.isInteger(v) && v >= 0 && v < FONT_SCALES.length) fontStep.value = v;
  } catch {
    /* ignore */
  }
  applyFont();
});
</script>