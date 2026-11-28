<template>
  <figure class="rounded-card border border-line bg-card p-4 space-y-3">
    <figcaption v-if="grafik.title" class="space-y-0.5">
      <p class="text-sm font-bold text-ink">{{ grafik.title }}</p>
      <p v-if="grafik.subtitle" class="text-xs text-muted">{{ grafik.subtitle }}</p>
    </figcaption>

    <div v-if="series.length > 1" class="flex flex-wrap gap-3">
      <span v-for="(s, si) in series" :key="si" class="flex items-center gap-1.5 text-xs text-muted">
        <span :class="['h-2.5 w-2.5 rounded-sm', color(si)]" />
        {{ s.name }}
      </span>
    </div>

    <ul class="space-y-2.5">
      <li v-for="(label, li) in labels" :key="li" class="space-y-1">
        <p class="text-xs font-medium text-ink">{{ label }}</p>
        <div v-for="(s, si) in series" :key="si" class="flex items-center gap-2">
          <div class="h-3 flex-1 overflow-hidden rounded-full bg-line/50">
            <div :class="['h-full rounded-full', color(si)]" :style="{ width: `${pct(s.values?.[li])}%` }" />
          </div>
          <span class="w-24 shrink-0 text-right text-xs tabular-nums text-ink">{{ value(s.values?.[li]) }}</span>
        </div>
      </li>
    </ul>
  </figure>
</template>

<script setup lang="ts">
const props = defineProps<{ grafik: any }>();

const COLORS = ["bg-primary", "bg-amber-500", "bg-emerald-500", "bg-sky-500"];
const color = (i: number) => COLORS[i % COLORS.length];

const labels = computed<string[]>(() => props.grafik?.labels || []);
const series = computed<any[]>(() => props.grafik?.series || []);

const max = computed(() => {
  const all = series.value.flatMap((s) => (s.values || []).map(Number)).filter((n) => !Number.isNaN(n));
  return Math.max(1, ...all);
});

const pct = (v: any) => Math.max(0, Math.min(100, (Number(v) / max.value) * 100 || 0));

const value = (v: any) => {
  if (v === undefined || v === null || v === "") return "";
  const n = Number(v);
  const txt = Number.isNaN(n) ? String(v) : n.toLocaleString("de-DE");
  return props.grafik?.unit ? `${txt} ${props.grafik.unit}` : txt;
};
</script>