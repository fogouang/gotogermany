<!-- app/components/testdaf/sprechen/TdSprechenNotice.vue -->
<template>
  <!-- Écran d'attente ou d'erreur, dans le cadre TestDaF -->
  <div class="flex h-full flex-col">
    <TdSprechenHeader :right-label="rightLabel" />
    <div class="flex min-h-0 flex-1 items-center justify-center bg-td-band px-4">
      <div class="w-full max-w-lg border border-td-blue/20 bg-white px-8 py-10 text-center shadow">
        <i v-if="loading" class="pi pi-spin pi-spinner mb-4 block text-4xl text-td-blue" />
        <i v-else-if="icon" :class="['pi mb-4 block text-4xl text-td-red', icon]" />
        <p class="text-lg font-bold">{{ title }}</p>
        <p v-if="text" class="mt-2 text-gray-600">{{ text }}</p>
        <button
          v-if="actionLabel"
          type="button"
          class="mt-6 bg-td-red px-6 py-2.5 text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] hover:bg-td-red-dark"
          @click="emit('action')"
        >
          {{ actionLabel }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import TdSprechenHeader from "~/components/testdaf/sprechen/TdSprechenHeader.vue";

withDefaults(
  defineProps<{
    title: string;
    text?: string;
    icon?: string;
    loading?: boolean;
    actionLabel?: string;
    rightLabel?: string;
  }>(),
  { rightLabel: "TestDaF" },
);
const emit = defineEmits<{ action: [] }>();
</script>