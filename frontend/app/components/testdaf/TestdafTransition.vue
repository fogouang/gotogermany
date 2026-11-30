<template>
  <div class="flex h-full items-center justify-center bg-td-band px-4">
    <div class="w-full max-w-xl border border-td-blue/20 bg-white px-8 py-10 text-center shadow">
      <p class="text-sm font-bold uppercase tracking-wide text-td-blue">
        {{ t("testdaf.transition.done", { n: doneNumber }) }}
      </p>
      <p class="mt-3 text-2xl font-bold">
        {{
          nextName
            ? t("testdaf.transition.next", { n: nextNumber, name: nextName })
            : t("testdaf.transition.next_plain", { n: nextNumber })
        }}
      </p>
      <p class="mt-6 text-7xl font-bold tabular-nums text-td-blue">{{ secondsLeft }}</p>
      <p class="mt-2 text-gray-600">{{ t("testdaf.transition.seconds") }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ doneNumber: number; nextNumber: number; nextName: string; secondsLeft: number }>();

const { t } = useI18n();
</script>