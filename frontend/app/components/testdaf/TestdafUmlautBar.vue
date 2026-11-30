<template>
  <div class="flex w-7 shrink-0 select-none flex-col items-center gap-0.5 self-start bg-td-red py-1 text-white">
    <!-- mousedown.prevent : le champ garde le curseur -->
    <button
      v-for="c in CHARS"
      :key="c"
      type="button"
      tabindex="-1"
      class="w-full text-base font-bold leading-6 hover:opacity-80"
      :aria-label="c"
      @mousedown.prevent
      @click="insert(c)"
    >
      {{ c }}
    </button>
    <button type="button" tabindex="-1" class="py-1 hover:opacity-80" :aria-label="t('testdaf.player.copy')" :title="t('testdaf.player.copy')" @mousedown.prevent @click="copy">
      <i class="pi pi-copy text-sm" />
    </button>
    <button type="button" tabindex="-1" class="py-1 hover:opacity-80" :aria-label="t('testdaf.player.paste')" :title="t('testdaf.player.paste')" @mousedown.prevent @click="paste">
      <i class="pi pi-clipboard text-sm" />
    </button>
    <button type="button" tabindex="-1" class="py-1 text-base leading-none hover:opacity-80" :aria-label="t('testdaf.player.cut')" :title="t('testdaf.player.cut')" @mousedown.prevent @click="cut">
      ✂
    </button>
  </div>
</template>

<script setup lang="ts">
const { t } = useI18n();

const CHARS = ["ä", "Ä", "ö", "Ö", "ü", "Ü", "ß"];

// Champ actif : celui où l'élève écrit
const field = () => {
  const el = document.activeElement;
  return el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement ? el : null;
};

function replaceSelection(el: HTMLInputElement | HTMLTextAreaElement, text: string) {
  const end = el.value.length;
  el.setRangeText(text, el.selectionStart ?? end, el.selectionEnd ?? end, "end");
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

const selection = (el: HTMLInputElement | HTMLTextAreaElement) =>
  el.value.slice(el.selectionStart ?? 0, el.selectionEnd ?? 0);

function insert(text: string) {
  const el = field();
  if (el) replaceSelection(el, text);
}

async function copy() {
  const el = field();
  if (!el) return;
  try {
    await navigator.clipboard.writeText(selection(el));
  } catch {
    /* presse-papiers refusé */
  }
}

async function cut() {
  const el = field();
  if (!el) return;
  const text = selection(el);
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    /* presse-papiers refusé */
  }
  replaceSelection(el, "");
}

async function paste() {
  const el = field();
  if (!el) return;
  try {
    const text = await navigator.clipboard.readText();
    if (text) replaceSelection(el, text);
  } catch {
    /* presse-papiers refusé */
  }
}
</script>