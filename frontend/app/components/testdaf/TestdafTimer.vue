<template>
  <div
    role="timer"
    class="flex h-20 w-20 items-center justify-center rounded-full border-[5px] border-td-blue-dark bg-white shadow-[0_6px_10px_rgba(0,0,0,0.25)]"
  >
    <span :class="['text-xl font-bold tabular-nums', remaining <= 60 ? 'text-td-red' : 'text-td-blue']">
      {{ clock(remaining) }}
    </span>
  </div>
</template>

<script setup lang="ts">
defineProps<{ remaining: number }>();

const { clock } = useTestdafFormat();
</script>