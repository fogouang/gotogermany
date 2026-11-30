<template>
  <section class="space-y-4">
    <h2 class="text-2xl font-bold">{{ module.name }}</h2>

    <div class="overflow-hidden rounded-card border border-line bg-white">
      <p class="px-4 pt-3 pb-2 text-sm font-bold">{{ t("testdaf.result.evaluation") }}</p>
      <table class="w-full text-sm">
        <thead class="bg-td-blue text-left text-white">
          <tr>
            <th class="px-4 py-2.5">{{ t("testdaf.result.col_aufgabe") }}</th>
            <th class="px-4 py-2.5">{{ t("testdaf.result.col_type") }}</th>
            <th class="px-4 py-2.5 text-right">{{ t("testdaf.result.col_max") }}</th>
            <th class="px-4 py-2.5 text-right">{{ t("testdaf.result.col_reached") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="teil in module.teile" :key="teil.teil_number" class="border-t border-line">
            <td class="px-4 py-2.5 font-bold">{{ teil.teil_number }}</td>
            <td class="px-4 py-2.5">{{ aufgabeName(teil, module.slug) || teil.format_type }}</td>
            <td class="px-4 py-2.5 text-right tabular-nums">{{ teil.max_score }}</td>
            <td :class="['px-4 py-2.5 text-right font-bold tabular-nums', reachedClass(teil)]">
              {{ fmt(teil.score_obtained) }}
            </td>
          </tr>
        </tbody>
        <tfoot class="border-t border-line bg-td-band font-bold">
          <tr>
            <td class="px-4 py-2.5" colspan="2">{{ t("testdaf.result.total") }}</td>
            <td class="px-4 py-2.5 text-right tabular-nums">{{ module.max_score }}</td>
            <td class="px-4 py-2.5 text-right tabular-nums">
              {{ fmt(got) }} <span class="font-normal text-gray-600">({{ toTwenty(got, module.max_score) }}/20)</span>
            </td>
          </tr>
        </tfoot>
      </table>
    </div>

    <TdResultAufgabe
      v-for="(teil, i) in module.teile"
      :key="teil.teil_number"
      :teil="teil"
      :module-slug="module.slug"
      :initially-open="i === 0"
    />
  </section>
</template>

<script setup lang="ts">
import type { ModuleResultResponse } from "#shared/api";
import TdResultAufgabe from "~/components/testdaf/TdResultAufgabe.vue";

const props = defineProps<{ module: ModuleResultResponse }>();

const { t } = useI18n();
const { toTwenty, fmt } = useTestdafResult();

const { aufgabeName } = useTestdafFormat();

const got = computed(() => (props.module.teile ?? []).reduce((s, teil) => s + (Number(teil.score_obtained) || 0), 0));

const reachedClass = (teil: any) => {
  const s = Number(teil.score_obtained) || 0;
  if (s >= teil.max_score) return "text-emerald-600";
  return s <= 0 ? "text-td-red" : "text-amber-600";
};
</script>