<template>
  <div class="space-y-3 text-sm">
    <p>
      <span class="text-gray-600">{{ t("testdaf.result.correct_order") }}:</span>
      <strong class="uppercase">{{ correct.join(" → ") }}</strong>
    </p>

    <div
      v-for="row in rows"
      :key="row.key"
      :class="['flex gap-3 rounded-leaf border px-4 py-3', row.ok ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-red-500/25 bg-red-500/5']"
    >
      <i :class="['pi mt-1 text-sm', row.ok ? 'pi-check text-emerald-600' : 'pi-times text-td-red']" />
      <div class="min-w-0 flex-1">
        <p class="font-bold">{{ t("testdaf.result.transition", { a: row.a, b: row.b }) }}</p>
        <p>
          <span class="text-gray-600">{{ t("testdaf.result.your_answer") }}:</span>
          {{ row.given }}
        </p>
        <p v-if="!row.ok">
          <span class="text-gray-600">{{ t("testdaf.result.correct") }}:</span>
          <strong>{{ row.correct }}</strong>
        </p>
      </div>
    </div>

    <div v-if="explanations.length" class="rounded-leaf border border-line bg-td-band/50 px-4 py-3" lang="de">
      <p class="mb-1 font-bold">{{ t("testdaf.result.why") }}</p>
      <p v-for="(e, i) in explanations" :key="i" class="mt-1 text-gray-700">{{ e }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { TeilResultResponse } from "#shared/api";

const props = defineProps<{ teil: TeilResultResponse }>();

const { t } = useI18n();
const { letter, userValue, shorten } = useTestdafResult();

const segments = computed<Record<string, string>>(
  () => props.teil.config?.segments || props.teil.answers?.[0]?.content?.segments || {},
);

const slots = computed(() =>
  [...(props.teil.answers ?? [])].sort(
    (a, b) => ((a.content as any)?.position ?? a.question_number) - ((b.content as any)?.position ?? b.question_number),
  ),
);

const correct = computed(() => slots.value.map((a: any) => letter(a.correct_answer?.answer)));
const given = computed(() => slots.value.map((a) => letter(userValue(a))));

// « B : Lächeln ist ein wichtiger Teil … »
const seg = (k: string) => (k ? `${k.toUpperCase()}: ${shorten(segments.value[k] ?? "", 7)}` : "-");

const rows = computed(() => {
  const good = new Set(correct.value.slice(0, -1).map((c, i) => `${c}>${correct.value[i + 1]}`));
  return correct.value.slice(0, -1).map((_, i) => {
    const x = given.value[i] ?? "";
    const y = given.value[i + 1] ?? "";
    return {
      key: i,
      a: i + 1,
      b: i + 2,
      ok: !!x && !!y && good.has(`${x}>${y}`),
      given: `${seg(x)}  →  ${seg(y)}`,
      correct: `${seg(correct.value[i] ?? "")}  →  ${seg(correct.value[i + 1] ?? "")}`,
    };
  });
});

const explanations = computed(() =>
  slots.value.map((a: any) => a.correct_answer?.explanation).filter(Boolean) as string[],
);
</script>