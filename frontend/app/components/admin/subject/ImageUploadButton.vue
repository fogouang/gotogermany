<!-- app/components/admin/subject/ImageUploadButton.vue -->
<template>
  <span class="inline-flex">
    <label
      :for="inputId"
      class="inline-flex cursor-pointer items-center gap-1.5 rounded-leaf px-3 py-1.5 text-xs font-medium transition-colors"
      :class="[
        primary ? 'bg-primary text-white hover:bg-primary-600' : 'border border-dashed',
        loading ? 'pointer-events-none opacity-70' : '',
        !primary && (loading ? 'border-primary/40 text-primary' : 'border-line text-muted hover:border-primary/40 hover:text-primary'),
      ]"
      v-tooltip.top="tooltip"
    >
      <i :class="loading ? 'pi pi-spin pi-spinner' : 'pi pi-upload'" class="text-xs" />
      {{ loading ? "Envoi…" : label }}
    </label>
    <input :id="inputId" type="file" :accept="ACCEPT" multiple class="hidden" :disabled="loading" @change="onChange" />
  </span>
</template>

<script setup lang="ts">
defineProps<{ inputId: string; label: string; loading?: boolean; primary?: boolean; tooltip?: string }>();
const emit = defineEmits<{ files: [File[]] }>();

const ACCEPT = ".png,.jpg,.jpeg,.webp,.gif,.avif,.svg";

function onChange(e: Event) {
  const input = e.target as HTMLInputElement;
  const files = Array.from(input.files ?? []);
  input.value = "";
  if (files.length) emit("files", files);
}
</script>