<template>
  <section class="space-y-4">
    <h2 class="text-2xl font-bold">{{ module.name }}</h2>

    <div
      v-for="teil in module.teile"
      :key="teil.teil_number"
      class="rounded-card border border-line bg-white px-5 py-4"
    >
      <p class="font-bold">
        {{ teil.teil_number }}. {{ aufgabeName(teil, module.slug)
        }}<template v-if="topic(teil)"> · {{ topic(teil) }}</template>
      </p>
      <div v-if="hints(teil).length" class="mt-3">
        <p class="text-sm font-bold">{{ t("testdaf.result.expectations") }}</p>
        <ul class="mt-2 list-disc space-y-1 pl-5 text-sm" lang="de">
          <li v-for="(h, i) in hints(teil)" :key="i">{{ h }}</li>
        </ul>
      </div>
    </div>

    <AppButton
      v-if="correction"
      :label="t('testdaf.result.see_correction')"
      icon="pi pi-eye"
      @click="emit('open')"
    />
    <p v-else class="text-sm text-gray-600">
      {{ t("testdaf.result.schreiben_pending") }}
    </p>
  </section>
</template>

<script setup lang="ts">
import type { ModuleResultResponse } from "#shared/api";
import AppButton from "~/components/ui/AppButton.vue";

defineProps<{ module: ModuleResultResponse; correction: any }>();
const emit = defineEmits<{ open: [] }>();

const { t } = useI18n();

const { aufgabeName } = useTestdafFormat();

const first = (teil: any) => teil.answers?.[0] || {};

const topic = (teil: any) => first(teil).content?.thema || "";

// Pistes du sujet (loesungshinweise), une ligne = un point
const hints = (teil: any): string[] =>
  String(first(teil).correct_answer?.loesungshinweise || "")
    .split(/\n+/)
    .map((l) => l.replace(/^[\s+\-–•]+/, "").trim())
    .filter(Boolean);
</script>
