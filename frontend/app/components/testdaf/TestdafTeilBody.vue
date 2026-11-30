<template>
  <component
    :is="view"
    v-bind="extra"
    :teil="teil"
    :questions="questions"
    :answers="answers"
    @answer="(id: string, value: any) => emit('answer', id, value)"
  />
</template>

<script setup lang="ts">
import TdLueckentext from "~/components/testdaf/TdLueckentext.vue";
import TdAbschnitteOrdnen from "~/components/testdaf/TdAbschnitteOrdnen.vue";
import TdMcAkkordeon from "~/components/testdaf/TdMcAkkordeon.vue";
import TdSprachhandlungen from "~/components/testdaf/TdSprachhandlungen.vue";
import TdKategorienMatrix from "~/components/testdaf/TdKategorienMatrix.vue";
import TdBegriffspaarTabelle from "~/components/testdaf/TdBegriffspaarTabelle.vue";
import TdSaetzeMarkieren from "~/components/testdaf/TdSaetzeMarkieren.vue";
import TdTabelleKurzantwort from "~/components/testdaf/TdTabelleKurzantwort.vue";
import TdBegriffspaarNotizen from "~/components/testdaf/TdBegriffspaarNotizen.vue";
import TdWoerterMarkieren from "~/components/testdaf/TdWoerterMarkieren.vue";
import TdFreitext from "~/components/testdaf/TdFreitext.vue";

const props = withDefaults(
  defineProps<{ teil: any; questions: any[]; answers: Record<string, any>; revealed?: boolean }>(),
  { revealed: true },
);

const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const BY_RENDERER: Record<string, any> = {
  lueckentext_auswahl: TdLueckentext,
  abschnitte_ordnen: TdAbschnitteOrdnen,
  mc_akkordeon: TdMcAkkordeon,
  sprachhandlungen_zuordnen: TdSprachhandlungen,
  kategorien_matrix: TdKategorienMatrix,
  begriffspaar_tabelle: TdBegriffspaarTabelle,
  saetze_markieren: TdSaetzeMarkieren,
  tabelle_kurzantwort: TdTabelleKurzantwort,
  begriffspaar_notizen: TdBegriffspaarNotizen,
  woerter_markieren: TdWoerterMarkieren,
  freitext: TdFreitext,
};

// Sujet sans renderer : écran déduit du format
function byFormat() {
  const cfg = props.teil?.config || {};
  switch (props.teil?.format_type) {
    case "qcm_gap_fill":
      return TdLueckentext;
    case "textabschnitte_ordnen":
      return TdAbschnitteOrdnen;
    case "fehler_in_zusammenfassung":
      return TdSaetzeMarkieren;
    case "woerter_im_transkript":
      return TdWoerterMarkieren;
    case "free_text":
      return TdFreitext;
    case "kurzantwort":
      return props.questions.some((q) => q.content?.person) ? TdBegriffspaarNotizen : TdTabelleKurzantwort;
    case "zuordnung":
      if (cfg.options_reusable) return TdKategorienMatrix;
      return cfg.begriffspaar ? TdBegriffspaarTabelle : TdSprachhandlungen;
    default:
      return TdMcAkkordeon;
  }
}

const view = computed(() => BY_RENDERER[props.teil?.config?.renderer] ?? byFormat());

// Hören 3 : le résumé n'apparaît qu'après le Hörtext
const extra = computed(() => (view.value === TdSaetzeMarkieren ? { revealed: props.revealed } : {}));
</script>