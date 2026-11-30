<template>
  <div class="rounded-card border border-line px-4 py-4">
    <p class="font-bold">{{ t("testdaf.result.wortschatz") }}</p>
    <p class="text-xs text-gray-600">{{ t("testdaf.result.wortschatz_hint") }}</p>

    <div class="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <button
        v-for="(w, i) in items"
        :key="i"
        type="button"
        :aria-pressed="flipped.has(i)"
        :class="['min-h-32 rounded-leaf border border-line p-4 text-left transition-colors', flipped.has(i) ? 'bg-td-band' : 'bg-white hover:bg-td-band/50']"
        @click="toggle(i)"
      >
        <template v-if="!flipped.has(i)">
          <p class="text-lg font-bold" lang="de">{{ w.wort }}</p>
          <p v-if="w.wortart" class="text-xs text-gray-600" lang="de">{{ w.wortart }}</p>
        </template>
        <template v-else>
          <p class="text-sm" lang="de">{{ w.erklaerung }}</p>
          <p v-if="w.beispiel" class="mt-2 text-xs italic text-gray-600" lang="de">„{{ w.beispiel }}“</p>
          <p v-if="translation(w)" class="mt-2 text-xs font-bold">{{ translation(w) }}</p>
        </template>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ items: any[] }>();

const { t, locale } = useI18n();

const flipped = ref<Set<number>>(new Set());

// Nouveau Set à chaque clic : un Set modifié sur place n'est pas suivi par Vue
function toggle(i: number) {
  const next = new Set(flipped.value);
  if (next.has(i)) next.delete(i);
  else next.add(i);
  flipped.value = next;
}

const translation = (w: any) => (locale.value === "de" ? "" : w?.uebersetzung?.[locale.value] || "");
</script>