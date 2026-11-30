<!-- app/components/testdaf/sprechen/TdSprechenStage.vue -->
<template>
  <div class="space-y-6 px-8 pb-6">
    <!-- Alertes en pleine largeur (le statut est affiché à côté des cercles) -->
    <p
      v-if="recording && micSilent"
      class="flex gap-2 bg-amber-500/10 px-3 py-2 text-sm text-amber-700"
    >
      <i class="pi pi-exclamation-triangle mt-0.5 shrink-0" />
      {{ t("testdaf_sprechen.mic_silent") }}
    </p>
    <p v-if="uploadWarning" class="bg-amber-500/10 px-3 py-2 text-sm text-amber-700">
      {{ t("testdaf_sprechen.upload_warning") }}
    </p>

    <div class="flex flex-wrap items-start gap-8">
      <TdSprechenText
        v-if="task.stimulus_text && visible.has('stimulus_text')"
        :text="task.stimulus_text"
        :title="task.title"
        :article="task.stimulus_hidden_after_seconds != null"
      />
      <TdSprechenGrafik v-if="task.grafik && visible.has('grafik')" :grafik="task.grafik" />
      <TdSprechenGliederung
        v-if="task.gliederung?.length && visible.has('gliederung')"
        :points="task.gliederung"
        :title="task.gliederung_title"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { TestDafTaskOut } from "#shared/api";
import TdSprechenText from "~/components/testdaf/sprechen/TdSprechenText.vue";
import TdSprechenGrafik from "~/components/testdaf/sprechen/TdSprechenGrafik.vue";
import TdSprechenGliederung from "~/components/testdaf/sprechen/TdSprechenGliederung.vue";

defineProps<{
  task: TestDafTaskOut;
  visible: Set<string>;
  recording: boolean;
  micSilent: boolean;
  uploadWarning: boolean;
}>();

const { t } = useI18n();
</script>