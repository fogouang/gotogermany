<!-- app/components/admin/subject/ModuleCard.vue -->
<template>
  <article class="overflow-hidden rounded-card border border-line bg-card shadow-soft">
    <header class="flex flex-wrap items-center gap-3 border-b border-line px-4 py-4 sm:px-5">
      <span class="flex size-10 shrink-0 items-center justify-center rounded-leaf" :class="style.box">
        <i :class="['pi text-sm', style.icon]" />
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate font-semibold text-ink">{{ mod.name }}</p>
        <p class="text-xs text-muted">
          {{ mod.time_limit_minutes }} min · {{ mod.max_score }} pts · {{ total }} Teil{{ total > 1 ? "e" : "" }}
        </p>
      </div>
      <div class="w-full sm:w-44">
        <div class="mb-1 flex justify-between text-[11px]">
          <span class="text-muted">Complets</span>
          <span class="font-semibold" :class="complete === total ? 'text-emerald-600' : 'text-amber-600'">{{ complete }}/{{ total }}</span>
        </div>
        <div class="h-1.5 overflow-hidden rounded-full bg-card-2">
          <div
            class="h-full rounded-full transition-all"
            :class="complete === total ? 'bg-emerald-500' : 'bg-amber-500'"
            :style="{ width: `${total ? (complete / total) * 100 : 0}%` }"
          />
        </div>
      </div>
    </header>

    <div class="divide-y divide-line">
      <TeilRow
        v-for="teil in shownTeile"
        :key="teil.id"
        :teil
        :api-base="apiBase"
        :expanded="expanded.has(teil.id)"
        :uploading="uploadingKey === teil.id"
        @toggle="emit('toggle', teil.id)"
        @upload="(files) => emit('upload', teil, files)"
        @remove="(slot) => emit('remove', teil, slot)"
      />
    </div>
  </article>
</template>

<script setup lang="ts">
import TeilRow from "~/components/admin/subject/TeilRow.vue";
import { teilStatus, type ImageSlot } from "~/composables/useTeilSlots";

const props = defineProps<{
  mod: any;
  expanded: Set<string>;
  uploadingKey: string | null;
  apiBase: string;
  onlyIncomplete: boolean;
}>();
const emit = defineEmits<{ toggle: [string]; upload: [any, File[]]; remove: [any, ImageSlot] }>();

const teile = computed<any[]>(() => props.mod.teile ?? []);
const total = computed(() => teile.value.length);
const complete = computed(() => teile.value.filter((t) => teilStatus(t).complete).length);
const shownTeile = computed(() => (props.onlyIncomplete ? teile.value.filter((t) => !teilStatus(t).complete) : teile.value));

const style = computed(() => {
  const slug = String(props.mod.slug ?? "").toLowerCase();
  if (slug.includes("lesen")) return { icon: "pi-book", box: "bg-sky-500/10 text-sky-600" };
  if (slug.includes("horen") || slug.includes("hören") || slug.includes("hoeren")) return { icon: "pi-volume-up", box: "bg-violet-500/10 text-violet-600" };
  if (slug.includes("schreiben")) return { icon: "pi-pencil", box: "bg-emerald-500/10 text-emerald-600" };
  if (slug.includes("sprechen")) return { icon: "pi-microphone", box: "bg-orange-500/10 text-orange-600" };
  return { icon: "pi-file", box: "bg-card-2 text-muted" };
});
</script>