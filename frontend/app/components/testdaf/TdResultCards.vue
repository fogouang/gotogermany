<template>
  <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
    <div v-for="card in cards" :key="card.key" class="rounded-card border border-line bg-white p-5">
      <p class="text-gray-600">{{ t("testdaf.result.endnote", { module: card.name }) }}</p>
      <p class="mt-2">
        <span class="text-4xl font-bold">{{ card.points ?? "-" }}</span>
        <span class="text-lg text-gray-500"> / 20</span>
      </p>
      <span v-if="card.tdn" class="mt-2 inline-block rounded-full bg-td-blue px-3 py-0.5 text-xs font-bold text-white">
        {{ card.tdn }}
      </span>
      <p class="mt-2 text-sm">{{ card.calc }}</p>
    </div>

    <!-- Sprechen : passé à part, avec enregistrement -->
    <div class="rounded-card border border-dashed border-line bg-white p-5">
      <p class="text-gray-600">{{ t("testdaf.result.endnote", { module: "Sprechen" }) }}</p>
      <p class="mt-2 text-sm">{{ t("testdaf.result.sprechen_card") }}</p>
      <NuxtLink
        :to="localePath(`/dashboard/sprechen/testdaf/${subjectId}`)"
        class="mt-2 inline-block text-sm font-bold text-td-blue underline"
      >
        {{ t("testdaf.result.sprechen_link") }}
      </NuxtLink>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { ModuleResultResponse } from "#shared/api";

const props = defineProps<{ modules: ModuleResultResponse[]; correction: any; subjectId: string }>();

const { t } = useI18n();
const localePath = useLocalePath();
const { toTwenty, tdnOf, fmt } = useTestdafResult();

const isSchreiben = (m: ModuleResultResponse) => String(m.slug || "").toLowerCase().includes("schreib");

const cards = computed(() =>
  props.modules.map((m) => {
    if (isSchreiben(m)) {
      const c = props.correction;
      if (!c?.max_score) {
        return { key: m.slug, name: m.name, points: null, tdn: "", calc: t("testdaf.result.schreiben_pending") };
      }
      const p = toTwenty(c.overall_score, c.max_score);
      return {
        key: m.slug,
        name: m.name,
        points: p,
        tdn: tdnOf(p),
        calc: t("testdaf.result.schreiben_calc", { got: fmt(c.overall_score), max: fmt(c.max_score) }),
      };
    }
    const got = Number(m.points_obtained ?? 0);
    const max = Number(m.max_score || 0);
    const p = toTwenty(got, max);
    return {
      key: m.slug,
      name: m.name,
      points: p,
      tdn: m.tdn_level || tdnOf(p),
      calc: t("testdaf.result.items_calc", { got: fmt(got), max, x: p }),
    };
  }),
);
</script>