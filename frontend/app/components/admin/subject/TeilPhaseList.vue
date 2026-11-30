<!-- app/components/admin/subject/TeilPhaseList.vue -->
<template>
  <section class="space-y-2">
    <div class="flex items-center justify-between">
      <p class="text-[11px] font-semibold uppercase tracking-wider text-muted">Déroulé de l'Aufgabe</p>
      <p class="text-[11px] text-muted">
        Durée totale <span class="font-mono font-semibold text-ink">{{ formatSeconds(totalSeconds) }}</span>
      </p>
    </div>
    <ol class="space-y-1.5">
      <li v-for="(p, i) in phases" :key="p.id" class="flex items-center gap-3 rounded-leaf border border-line bg-card px-3 py-2">
        <span class="w-5 shrink-0 text-center text-xs font-bold text-muted">{{ i + 1 }}</span>
        <i :class="['pi shrink-0 text-xs', p.audio ? 'pi-volume-up text-violet-600' : 'pi-clock text-muted']" />
        <span class="shrink-0 text-sm text-ink">{{ p.label }}</span>
        <span v-if="p.file" class="min-w-0 flex-1 truncate font-mono text-[11px] text-muted">{{ p.file }}</span>
        <span v-else class="flex-1" />
        <span class="shrink-0 font-mono text-xs text-ink">{{ formatSeconds(p.seconds) }}</span>
        <span
          v-if="p.audio"
          class="shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold"
          :class="p.ready ? 'bg-emerald-500/10 text-emerald-600' : 'bg-amber-500/15 text-amber-600'"
        >
          {{ p.ready ? "Importé" : "Manquant" }}
        </span>
      </li>
    </ol>
  </section>
</template>

<script setup lang="ts">
import { formatSeconds, type PhaseSlot } from "~/composables/useTeilSlots";

const props = defineProps<{ phases: PhaseSlot[] }>();
const totalSeconds = computed(() => props.phases.reduce((s, p) => s + (p.seconds ?? 0), 0));
</script>