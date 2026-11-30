<!-- app/components/testdaf/sprechen/TdSprechenGrafik.vue -->
<template>
  <!-- Graphique (Aufgabe 4) : diagramme en barres, valeurs au-dessus -->
  <figure class="w-full max-w-xl border border-gray-300 bg-white p-4">
    <figcaption class="mb-4 text-center text-sm font-bold">{{ grafik.title }}</figcaption>

    <div class="flex h-52 items-end gap-6 border-b border-gray-400 px-2">
      <div v-for="(label, li) in labels" :key="label" class="flex h-full flex-1 items-end justify-center gap-1.5">
        <div v-for="(serie, si) in series" :key="serie.name" class="flex h-full w-8 flex-col items-center justify-end">
          <span class="mb-1 text-[11px] font-bold tabular-nums">{{ serie.values?.[li] }}{{ grafik.unit }}</span>
          <div
            class="w-full"
            :class="COLORS[si % COLORS.length]"
            :style="{ height: `${((serie.values?.[li] ?? 0) / max) * 80}%` }"
          />
        </div>
      </div>
    </div>

    <div class="mt-2 flex gap-6 px-2">
      <span v-for="label in labels" :key="label" class="flex-1 text-center text-xs text-gray-600">{{ label }}</span>
    </div>

    <div class="mt-3 flex flex-wrap items-center gap-4 text-xs text-gray-600">
      <span v-for="(serie, si) in series" :key="serie.name" class="inline-flex items-center gap-1.5">
        <span class="size-2.5" :class="COLORS[si % COLORS.length]" />
        {{ serie.name }}
      </span>
      <span v-if="grafik.x_label" class="ml-auto">{{ grafik.x_label }}</span>
    </div>
    <p v-if="grafik.y_label" class="mt-1 text-xs text-gray-500">{{ grafik.y_label }}</p>
  </figure>
</template>

<script setup lang="ts">
const props = defineProps<{ grafik: Record<string, any> }>();

const COLORS = ["bg-td-blue", "bg-gray-400", "bg-td-red", "bg-td-blue-dark"];

const labels = computed<string[]>(() => props.grafik.labels ?? []);
const series = computed<any[]>(() => props.grafik.series ?? []);
const max = computed(() => Math.max(1, ...series.value.flatMap((s) => s.values ?? [])));
</script>