<!-- components/live/LiveSideTabs.vue -->
<template>
  <div class="flex min-w-0 flex-col overflow-hidden rounded-card border border-line bg-card shadow-soft">
    <div class="flex gap-1 border-b border-line p-2" role="tablist">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        role="tab"
        :aria-selected="active === tab.key"
        class="relative flex flex-1 items-center justify-center gap-1.5 rounded-leaf px-3 py-2 text-xs font-semibold transition-colors"
        :class="active === tab.key ? 'bg-primary/10 text-primary' : 'text-muted hover:bg-card-2 hover:text-ink'"
        @click="active = tab.key"
      >
        <i :class="['pi', tab.icon]" />
        {{ tab.label }}
        <span
          v-if="tab.badge && active !== tab.key"
          class="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white"
        >
          {{ tab.badge }}
        </span>
      </button>
    </div>
    <slot :name="active" />
  </div>
</template>

<script setup lang="ts">
import type { LiveSideTabItem } from "#shared/liveSessionWebSocketTypes";

defineProps<{ tabs: LiveSideTabItem[] }>();

const active = defineModel<string>({ required: true });
</script>