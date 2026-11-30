<template>
  <span>
    <template v-for="(part, k) in parts" :key="k">
      <template v-if="part.kind === 'text'">{{ part.value }}</template>
      <input
        v-else-if="byNumber[part.value]"
        type="text"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        :value="drafts[byNumber[part.value].id] ?? ''"
        :class="[
          'mx-1 border border-gray-400 bg-white px-2 py-1 align-middle text-[0.92rem] text-td-text outline-none focus:border-td-blue',
          wide ? 'w-full' : 'w-48',
        ]"
        @input="emit('input', byNumber[part.value].id, ($event.target as HTMLInputElement).value)"
        @blur="emit('blur', byNumber[part.value].id)"
      />
      <span v-else class="mx-1 font-bold">({{ part.value }})</span>
    </template>
  </span>
</template>

<script setup lang="ts">
const props = defineProps<{
  text?: string | null;
  byNumber: Record<string, any>;
  drafts: Record<string, string>;
  wide?: boolean;
}>();

const emit = defineEmits<{ input: [questionId: string, value: string]; blur: [questionId: string] }>();

const { splitMarkers } = useTestdafFormat();
const parts = computed(() => splitMarkers(String(props.text || ""), /_(\d+)_/));
</script>