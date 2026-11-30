<template>
  <div class="grid gap-3">
    <div
      v-for="tile in tiles"
      :key="tile.key"
      :class="['flex gap-3 rounded-leaf border px-4 py-3', tile.ok ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-red-500/25 bg-red-500/5']"
    >
      <i :class="['pi mt-1 text-sm', tile.ok ? 'pi-check text-emerald-600' : 'pi-times text-td-red']" />
      <div class="min-w-0 flex-1 text-sm">
        <p class="font-bold">{{ tile.label }}</p>

        <template v-if="!tile.group">
          <p>
            <span class="text-gray-600">{{ t("testdaf.result.your_answer") }}:</span>
            {{ tile.given || "-" }}
          </p>
          <p v-if="!tile.ok">
            <span class="text-gray-600">{{ tile.correctLabel }}:</span>
            <strong>{{ tile.correct }}</strong>
          </p>
        </template>

        <!-- Réponses dans n'importe quel ordre (Lesen 6/7, Hören 3/7) -->
        <template v-else>
          <p class="text-gray-600">{{ t("testdaf.result.selected") }}:</p>
          <ul class="mt-1 space-y-0.5">
            <li v-for="(c, i) in tile.chosen" :key="i" class="flex items-start gap-2">
              <i :class="['pi mt-1 text-[10px]', c.ok ? 'pi-check text-emerald-600' : 'pi-times text-td-red']" />
              <span>{{ c.text }}</span>
            </li>
            <li v-if="!tile.chosen.length">-</li>
          </ul>
          <p v-if="tile.missing.length" class="mt-1">
            <span class="text-gray-600">{{ t("testdaf.result.missing") }}:</span>
            <strong>{{ tile.missing.join(" · ") }}</strong>
          </p>
        </template>

        <p v-if="tile.explanation" lang="de" class="mt-1.5 text-gray-700">{{ tile.explanation }}</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { TeilResultResponse } from "#shared/api";

const props = defineProps<{ teil: TeilResultResponse }>();

const { t } = useI18n();
const { letter, userValue, choiceText } = useTestdafResult();

const fmtType = computed(() => props.teil.format_type);
const cfg = computed<Record<string, any>>(() => props.teil.config || {});

function labelFor(a: any, n: number): string {
  const c = a.content || {};
  switch (fmtType.value) {
    case "qcm_gap_fill":
      return t("testdaf.result.label_gap", { n });
    case "qcm_abc":
      return c.stem ? `${t("testdaf.result.label_question", { n })} ${c.stem}` : t("testdaf.result.label_question", { n });
    case "kurzantwort":
      return c.person ? `${c.person}: ${c.prompt || ""}` : `${t("testdaf.result.label_field", { n })}${c.prompt ? ` · ${c.prompt}` : ""}`;
    case "zuordnung":
      return cfg.value.options_reusable
        ? `${t("testdaf.result.label_statement", { n })} ${c.item || ""}`
        : t("testdaf.result.label_textstelle", { n });
    default:
      return t("testdaf.result.label_question", { n });
  }
}

function groupLabel(group: string, index: number): string {
  if (fmtType.value === "fehler_in_zusammenfassung") return t("testdaf.result.wrong_sentences");
  if (fmtType.value === "woerter_im_transkript") return t("testdaf.result.different_words");
  return cfg.value.begriffspaar?.[index] ?? group;
}

// Hören 7 : mot écrit -> mot entendu
const spokenOf = (answers: any[]) =>
  Object.fromEntries(
    answers
      .filter((a) => a.correct_answer?.spoken_word)
      .map((a) => [letter(a.correct_answer?.answer), a.correct_answer.spoken_word]),
  );

const tiles = computed(() => {
  const answers = [...(props.teil.answers ?? [])].sort((a, b) => a.question_number - b.question_number);
  const out: any[] = [];
  const groups = new Map<string, any>();

  answers.forEach((a, i) => {
    const ca: any = a.correct_answer || {};
    if (ca.slot_group) {
      let g = groups.get(ca.slot_group);
      if (!g) {
        g = { key: `g-${ca.slot_group}`, group: true, label: groupLabel(ca.slot_group, groups.size), answers: [] };
        groups.set(ca.slot_group, g);
        out.push(g);
      }
      g.answers.push(a);
      return;
    }
    const short = fmtType.value === "kurzantwort";
    const given = userValue(a);
    const correctKey = short ? String(ca.accepted_answers?.[0] ?? ca.answer ?? "") : String(ca.answer ?? "");
    out.push({
      key: a.question_id,
      group: false,
      label: labelFor(a, i + 1),
      ok: a.is_correct === true,
      given: short ? given : choiceText(props.teil, a, given),
      correct: short ? correctKey : choiceText(props.teil, a, correctKey),
      correctLabel: short ? t("testdaf.result.model_solution") : t("testdaf.result.correct"),
      explanation: ca.explanation || "",
    });
  });

  for (const g of groups.values()) {
    const first = g.answers[0];
    const accepted: string[] = (first.correct_answer?.accepted_answers || []).map(letter);
    const spoken = spokenOf(g.answers);
    const text = (key: string) => {
      const base = choiceText(props.teil, first, key);
      const heard = spoken[letter(key)];
      return heard ? `${base} (${t("testdaf.result.heard", { word: heard })})` : base;
    };
    const chosenKeys: string[] = g.answers.map(userValue).filter(Boolean);
    const chosenSet = new Set(chosenKeys.map(letter));
    g.chosen = chosenKeys.map((k) => ({ text: choiceText(props.teil, first, k), ok: accepted.includes(letter(k)) }));
    g.missing = accepted.filter((k) => !chosenSet.has(k)).map(text);
    g.ok = g.missing.length === 0 && g.chosen.every((c: any) => c.ok);
    g.explanation = g.answers.find((a: any) => a.correct_answer?.explanation)?.correct_answer?.explanation || "";
  }

  return out;
});
</script>