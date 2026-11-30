<!-- app/components/admin/subject/TeilImageGrid.vue -->
<template>
  <section class="space-y-2">
    <p class="text-[11px] font-semibold uppercase tracking-wider text-muted">Images du config</p>
    <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
      <figure
        v-for="slot in slots"
        :key="slot.id"
        class="overflow-hidden rounded-leaf border bg-card"
        :class="[slot.path ? 'border-line' : 'border-dashed border-amber-500/40', { 'sm:col-span-2': slot.wide }]"
      >
        <div class="relative">
          <Image
            v-if="slot.path"
            :src="`${apiBase}/images/${slot.path}`"
            :alt="slot.label"
            preview
            class="block"
            imageClass="h-32 w-full object-cover"
          />
          <div v-else class="flex h-32 flex-col items-center justify-center gap-1.5 bg-card-2/60 px-3 text-center text-faint">
            <i class="pi pi-image text-xl" />
            <span class="text-[11px]">Aucune image</span>
            <button
              v-if="slot.expected"
              type="button"
              class="inline-flex max-w-full items-center gap-1 rounded bg-card px-2 py-0.5 font-mono text-[10px] text-ink hover:text-primary"
              v-tooltip.top="'Nom attendu (cliquer pour copier)'"
              @click="copy(slot.expected)"
            >
              <span class="truncate">{{ slot.expected }}</span>
              <i class="pi pi-copy shrink-0 text-[9px]" />
            </button>
          </div>
          <button
            v-if="slot.path"
            type="button"
            class="absolute right-1.5 top-1.5 flex size-7 items-center justify-center rounded-full bg-black/60 text-white transition-colors hover:bg-red-600"
            :aria-label="`Supprimer l'image ${slot.label}`"
            v-tooltip.top="'Supprimer'"
            @click="emit('remove', slot)"
          >
            <i class="pi pi-trash text-[11px]" />
          </button>
        </div>
        <figcaption class="flex items-center gap-1.5 px-2.5 py-2 text-xs">
          <span class="shrink-0 rounded bg-card-2 px-1.5 font-mono text-[11px] text-muted">{{ slot.badge }}</span>
          <span class="truncate text-ink">{{ slot.label }}</span>
        </figcaption>
      </figure>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { ImageSlot } from "~/composables/useTeilSlots";

defineProps<{ slots: ImageSlot[]; apiBase: string }>();
const emit = defineEmits<{ remove: [ImageSlot] }>();
const toast = useToast();

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.add({ severity: "info", summary: "Nom copié", life: 1500 });
  } catch {
    /* presse-papiers indisponible */
  }
}
</script>