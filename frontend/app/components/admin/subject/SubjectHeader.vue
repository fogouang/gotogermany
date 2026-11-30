<!-- app/components/admin/subject/SubjectHeader.vue -->
<template>
  <section class="rounded-card border border-line bg-card p-5 shadow-soft sm:p-6">
    <div class="flex flex-wrap items-start justify-between gap-4">
      <div class="flex min-w-0 items-center gap-4">
        <span class="flex size-12 shrink-0 items-center justify-center rounded-leaf bg-ink text-lg font-bold text-card">
          {{ subject.subject_number }}
        </span>
        <div class="min-w-0">
          <p class="truncate text-xs font-semibold uppercase tracking-wider text-muted">{{ examName }}</p>
          <h1 class="truncate text-xl font-bold text-ink">{{ subject.name || `Sujet ${subject.subject_number}` }}</h1>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <ImageUploadButton
          input-id="subject-images"
          label="Images du sujet"
          primary
          :loading="uploading"
          tooltip="Envoi groupé : chaque image est rattachée à son Teil d'après son nom (TestDaF : noms de _images.txt)"
          @files="(f) => emit('upload', f)"
        />
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-leaf border px-3 py-1.5 text-xs font-medium transition-colors"
          :class="onlyIncomplete ? 'border-amber-500/40 bg-amber-500/10 text-amber-600' : 'border-line text-muted hover:text-ink'"
          :aria-pressed="onlyIncomplete"
          @click="onlyIncomplete = !onlyIncomplete"
        >
          <i class="pi pi-filter text-[11px]" />
          À compléter
        </button>
        <Button
          :label="allExpanded ? 'Tout replier' : 'Tout déplier'"
          :icon="allExpanded ? 'pi pi-angle-double-up' : 'pi pi-angle-double-down'"
          outlined
          size="small"
          @click="emit('toggle-all')"
        />
      </div>
    </div>

    <div class="mt-5 grid grid-cols-2 gap-3 border-t border-line pt-5 sm:grid-cols-5">
      <div v-for="s in stats" :key="s.label">
        <p class="text-2xl font-bold" :class="s.tone ?? 'text-ink'">{{ s.value }}</p>
        <p class="text-xs text-muted">{{ s.label }}</p>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import ImageUploadButton from "~/components/admin/subject/ImageUploadButton.vue";

defineProps<{
  subject: any;
  examName: string;
  stats: Array<{ label: string; value: string | number; tone?: string }>;
  allExpanded: boolean;
  uploading: boolean;
}>();
const onlyIncomplete = defineModel<boolean>("onlyIncomplete", { default: false });
const emit = defineEmits<{ "toggle-all": []; upload: [File[]] }>();
</script>