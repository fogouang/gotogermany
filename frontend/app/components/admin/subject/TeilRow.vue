<!-- app/components/admin/subject/TeilRow.vue -->
<template>
  <div>
    <div class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 transition-colors hover:bg-card-2/40 sm:px-5">
      <button type="button" class="flex min-w-0 flex-1 items-center gap-3 text-left" :aria-expanded="expanded" @click="emit('toggle')">
        <span
          class="size-2 shrink-0 rounded-full"
          :class="status.complete ? 'bg-emerald-500' : 'bg-amber-500'"
          v-tooltip.top="status.complete ? 'Complet' : 'Il manque des images ou des audios'"
        />
        <span class="shrink-0 rounded-full bg-ink px-2.5 py-0.5 font-mono text-[11px] font-bold text-card">
          {{ isTestDaf ? "Aufgabe" : "Teil" }} {{ teil.teil_number }}
        </span>
        <div class="min-w-0 flex-1">
          <p v-if="title" class="truncate text-sm font-medium text-ink">{{ title }}</p>
          <div class="flex flex-wrap items-center gap-1.5 text-[11px] text-muted" :class="{ 'mt-0.5': title }">
            <span class="rounded-full bg-card-2 px-2 py-0.5 font-mono">{{ teil.format_type }}</span>
            <span v-if="renderer" class="rounded-full bg-primary/10 px-2 py-0.5 font-mono text-primary">{{ renderer }}</span>
            <span>{{ questionCount }} question{{ questionCount > 1 ? "s" : "" }}</span>
            <span v-if="teil.max_score != null">· {{ teil.max_score }} pts</span>
          </div>
        </div>
      </button>

      <div class="flex items-center gap-2">
        <span
          v-if="status.imgTotal"
          class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold"
          :class="chip(status.imgFilled, status.imgTotal)"
        >
          <i class="pi pi-image text-[10px]" /> {{ status.imgFilled }}/{{ status.imgTotal }}
        </span>
        <span
          v-if="status.audioTotal"
          class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold"
          :class="chip(status.audioFilled, status.audioTotal)"
        >
          <i class="pi pi-volume-up text-[10px]" /> {{ status.audioFilled }}/{{ status.audioTotal }}
        </span>
        <ImageUploadButton
          :input-id="`teil-img-${teil.id}`"
          label="Images"
          :loading="uploading"
          tooltip="Images de ce Teil uniquement"
          @files="(f) => emit('upload', f)"
        />
        <Button
          :icon="expanded ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
          text
          rounded
          size="small"
          severity="secondary"
          :aria-label="expanded ? 'Replier' : 'Déplier'"
          @click="emit('toggle')"
        />
      </div>
    </div>

    <div v-if="expanded" class="space-y-5 border-t border-line/60 bg-card-2/30 px-4 pb-5 pt-4 sm:px-5">
      <p v-if="teil.instructions" class="whitespace-pre-line rounded-leaf border border-sky-500/20 bg-sky-500/5 px-4 py-2.5 text-xs text-ink">
        {{ teil.instructions }}
      </p>
      <TeilPhaseList v-if="phases.length" :phases />
      <TeilImageGrid v-if="images.length" :slots="images" :api-base="apiBase" @remove="(s) => emit('remove', s)" />
      <TeilQuestionList :questions="teil.questions ?? []" />
    </div>
  </div>
</template>

<script setup lang="ts">
import ImageUploadButton from "~/components/admin/subject/ImageUploadButton.vue";
import TeilPhaseList from "~/components/admin/subject/TeilPhaseList.vue";
import TeilImageGrid from "~/components/admin/subject/TeilImageGrid.vue";
import TeilQuestionList from "~/components/admin/subject/TeilQuestionList.vue";
import { teilImageSlots, teilPhaseSlots, teilStatus, type ImageSlot } from "~/composables/useTeilSlots";

const props = defineProps<{ teil: any; apiBase: string; expanded: boolean; uploading: boolean }>();
const emit = defineEmits<{ toggle: []; upload: [File[]]; remove: [ImageSlot] }>();

const renderer = computed(() => props.teil.config?.renderer ?? null);
const isTestDaf = computed(() => !!renderer.value);
const title = computed(() => (props.teil.config?.title ? String(props.teil.config.title) : ""));
const questionCount = computed(() => props.teil.questions?.length ?? 0);
const images = computed(() => teilImageSlots(props.teil));
const phases = computed(() => teilPhaseSlots(props.teil));
const status = computed(() => teilStatus(props.teil));

const chip = (filled: number, total: number) =>
  filled === total ? "bg-emerald-500/10 text-emerald-600" : "bg-amber-500/15 text-amber-600";
</script>