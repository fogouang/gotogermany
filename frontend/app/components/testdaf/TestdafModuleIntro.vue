<template>
  <div class="flex h-full flex-col">
    <header class="shrink-0 bg-td-blue px-5 py-3 text-white">
      <p class="text-[2rem] uppercase leading-none tracking-wide">{{ module.name }}</p>
    </header>

    <div class="min-h-0 flex-1 overflow-y-auto bg-td-band px-4 py-10">
      <div class="mx-auto max-w-3xl border border-td-blue/20 bg-white p-8 shadow">
        <p class="text-sm font-bold uppercase tracking-wide text-td-blue">{{ t("testdaf.intro.part") }}</p>
        <h1 class="mt-1 text-3xl font-bold">{{ module.name }}</h1>
        <p class="mt-1 text-gray-600">{{ t("testdaf.intro.summary", { n: teile.length, m: totalMinutes }) }}</p>

        <table class="mt-6 w-full border-collapse text-sm">
          <thead>
            <tr class="bg-td-blue text-left text-white">
              <th class="px-3 py-2">{{ t("testdaf.intro.col_aufgabe") }}</th>
              <th class="px-3 py-2">{{ t("testdaf.intro.col_type") }}</th>
              <th v-if="!isSchreiben" class="px-3 py-2 text-right">{{ t("testdaf.intro.col_items") }}</th>
              <th class="px-3 py-2 text-right">{{ t("testdaf.intro.col_time") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(teil, i) in teile" :key="teil.id" class="border-b border-gray-200">
              <td class="px-3 py-2 font-bold">{{ i + 1 }}</td>
              <td class="px-3 py-2">{{ aufgabeName(teil, module.slug) }}</td>
              <td v-if="!isSchreiben" class="px-3 py-2 text-right tabular-nums">{{ teil.max_score }}</td>
              <td class="px-3 py-2 text-right tabular-nums">
                {{ t("testdaf.intro.minutes", { n: minutesOf(teil) }) }}
              </td>
            </tr>
          </tbody>
        </table>

        <p class="mt-6 text-sm font-bold">{{ t("testdaf.intro.rules_title") }}</p>
        <ul class="mt-2 list-disc space-y-1.5 pl-5 text-[0.95rem]">
          <li>{{ t("testdaf.intro.rule_time") }}</li>
          <li>{{ t("testdaf.intro.rule_no_back") }}</li>
          <li>{{ t("testdaf.intro.rule_pause") }}</li>
          <li v-if="isHoren">{{ t("testdaf.intro.rule_audio") }}</li>
          <li v-if="isSchreiben">{{ t("testdaf.intro.rule_words") }}</li>
        </ul>

        <button
          v-if="isHoren"
          type="button"
          class="mt-6 inline-flex items-center gap-2 border-2 border-td-red px-4 py-2 text-sm text-td-red"
          @click="playBeep"
        >
          <i class="pi pi-volume-up" />
          {{ t("testdaf.intro.sound_test") }}
        </button>

        <p v-if="oralLink" class="mt-6 text-sm text-gray-600">
          {{ t("testdaf.intro.oral") }}
          <NuxtLink :to="oralLink" class="font-bold text-td-blue underline">{{ t("testdaf.intro.oral_link") }}</NuxtLink>
        </p>

        <div class="mt-8">
          <button
            type="button"
            class="bg-td-red px-8 py-3 text-lg text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] hover:bg-td-red-dark disabled:opacity-60"
            :disabled="busy"
            @click="emit('begin')"
          >
            {{ t("testdaf.intro.begin", { module: module.name }) }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{
  module: any;
  teile: any[];
  teilSeconds: (teil: any) => number;
  oralLink: string | null;
  busy: boolean;
}>();

const emit = defineEmits<{ begin: [] }>();

const { t } = useI18n();

const { aufgabeName } = useTestdafFormat();

const volume = useState("td-volume", () => 1);

const slug = computed(() => String(props.module?.slug || "").toLowerCase());
const isHoren = computed(() => ["hor", "hoer", "hör"].some((p) => slug.value.includes(p)));
const isSchreiben = computed(() => slug.value.includes("schreib"));

const minutesOf = (teil: any) => Math.max(1, Math.ceil(props.teilSeconds(teil) / 60));
const totalMinutes = computed(() => props.teile.reduce((sum, teil) => sum + minutesOf(teil), 0));

// Bip de test généré par le navigateur, au volume choisi
let audioCtx: AudioContext | null = null;

function playBeep() {
  try {
    const Ctx = window.AudioContext || (window as any).webkitAudioContext;
    audioCtx ??= new Ctx();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.frequency.value = 660;
    gain.gain.value = 0.2 * volume.value;
    osc.connect(gain).connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + 0.6);
  } catch {
    /* audio indisponible */
  }
}

onBeforeUnmount(() => {
  audioCtx?.close().catch(() => {});
});
</script>