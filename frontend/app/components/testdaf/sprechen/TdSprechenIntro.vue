<!-- app/components/testdaf/sprechen/TdSprechenIntro.vue -->
<template>
  <div class="flex h-full flex-col">
    <TdSprechenHeader right-label="TestDaF" />

    <div class="min-h-0 flex-1 overflow-y-auto bg-td-band px-4 py-10">
      <div
        class="mx-auto max-w-3xl border border-td-blue/20 bg-white p-8 shadow"
      >
        <p class="text-sm font-bold uppercase tracking-wide text-td-blue">
          {{ t("testdaf.intro.part") }}
        </p>
        <h1 class="mt-1 text-3xl font-bold">Sprechen</h1>
        <p class="mt-1 text-gray-600">
          {{ t("testdaf.intro.summary", { n: ROWS.length, m: 35 }) }}
        </p>

        <!-- Format officiel du Sprechen digital -->
        <table class="mt-6 w-full border-collapse text-sm">
          <thead>
            <tr class="bg-td-blue text-left text-white">
              <th class="px-3 py-2">{{ t("testdaf.intro.col_aufgabe") }}</th>
              <th class="px-3 py-2">{{ t("testdaf.intro.col_type") }}</th>
              <th class="px-3 py-2 text-right">
                {{ t("testdaf_sprechen.col_prep") }}
              </th>
              <th class="px-3 py-2 text-right">
                {{ t("testdaf_sprechen.col_speak") }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(row, i) in ROWS"
              :key="row.name"
              class="border-b border-gray-200"
            >
              <td class="px-3 py-2 font-bold">{{ i + 1 }}</td>
              <td class="px-3 py-2">{{ row.name }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.prep }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.speak }}</td>
            </tr>
          </tbody>
        </table>

        <p class="mt-6 text-sm font-bold">
          {{ t("testdaf.intro.rules_title") }}
        </p>
        <ul class="mt-2 list-disc space-y-1.5 pl-5 text-[0.95rem]">
          <li>{{ t("testdaf_sprechen.rule_instructions") }}</li>
          <li>{{ t("testdaf_sprechen.rule_record") }}</li>
          <li>{{ t("testdaf.intro.rule_no_back") }}</li>
          <li>{{ t("testdaf.intro.rule_pause") }}</li>
        </ul>

        <p class="mt-6 text-sm text-gray-600">
          {{ t("testdaf_sprechen.credits_note", { n: 2 }) }}
        </p>

        <div class="mt-8 flex flex-wrap items-center gap-6">
          <button
            type="button"
            class="inline-flex items-center gap-2 bg-td-red px-8 py-3 text-lg text-white shadow-[2px_2px_4px_rgba(0,0,0,0.35)] hover:bg-td-red-dark disabled:opacity-60"
            :disabled="busy"
            @click="emit('begin')"
          >
            <i v-if="busy" class="pi pi-spin pi-spinner" />
            {{ t("testdaf_sprechen.begin") }}
          </button>
          <button
            type="button"
            class="text-sm text-td-blue underline"
            @click="emit('leave')"
          >
            {{ t("testdaf_sprechen.back") }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import TdSprechenHeader from "~/components/testdaf/sprechen/TdSprechenHeader.vue";

  defineProps<{ busy: boolean }>();
  const emit = defineEmits<{ begin: []; leave: [] }>();

  const { t } = useI18n();

  // Temps officiels (Modellsatz TestDaF digital)
  const ROWS = [
    { name: "Rat geben", prep: "00:30", speak: "00:45" },
    { name: "Optionen abwägen", prep: "00:45", speak: "01:30" },
    { name: "Text zusammenfassen", prep: "04:00", speak: "02:00" },
    {
      name: "Informationen abgleichen, Stellung nehmen",
      prep: "00:30 + 01:30",
      speak: "01:30",
    },
    { name: "Thema präsentieren", prep: "02:00", speak: "02:30" },
    {
      name: "Argumente wiedergeben, Stellung nehmen",
      prep: "01:30",
      speak: "02:00",
    },
    { name: "Maßnahmen kritisieren", prep: "01:30", speak: "01:30" },
  ];
</script>
