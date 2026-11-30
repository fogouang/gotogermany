<template>
  <div class="grid h-full grid-cols-2 gap-10">
    <TestdafTextPanel :title="cfg.title" :text="cfg.stimulus_text" />

    <div class="h-full space-y-5 overflow-y-auto" @dragover.prevent @drop="onDropBack">
      <!-- Affirmations : une carte placée laisse une case vide -->
      <div class="grid grid-cols-2 gap-x-6 gap-y-3">
        <template v-for="key in optionKeys" :key="key">
          <div v-if="placedSet.has(key)" class="min-h-12 border border-dashed border-td-tile-border bg-td-tile/50" />
          <div
            v-else
            draggable="true"
            :class="[CARD, selected === key ? 'border-2 border-td-orange' : 'border border-dashed border-td-tile-border']"
            @dragstart="onDragStart(key, $event)"
            @click.stop="selected = selected === key ? null : key"
          >
            {{ options[key] }}
          </div>
        </template>
      </div>

      <div class="border border-gray-300">
        <p v-if="cfg.tabelle_title" class="px-3 py-2 text-[0.95rem] font-bold">{{ cfg.tabelle_title }}</p>
        <div class="grid grid-cols-2">
          <div v-for="(group, gi) in groups" :key="group.key" :class="gi ? 'border-l border-gray-300' : ''">
            <p class="bg-gray-500 px-3 py-2 font-bold text-white">{{ group.title }}</p>
            <div class="space-y-3 p-3">
              <div
                v-for="q in group.questions"
                :key="q.id"
                :class="[CARD, 'flex items-start gap-2 border border-dashed border-td-tile-border']"
                @dragover.prevent
                @drop.stop="onDrop(q, $event)"
                @click="onSlotClick(q)"
              >
                <template v-if="letterOf(q)">
                  <span class="flex-1">{{ options[letterOf(q)] }}</span>
                  <button
                    type="button"
                    class="px-1 text-gray-600 hover:text-td-red"
                    :aria-label="t('testdaf.player.remove')"
                    @click.stop="emit('answer', q.id, { answer: '' })"
                  >
                    ×
                  </button>
                </template>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import TestdafTextPanel from "~/components/testdaf/TestdafTextPanel.vue";

const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { t } = useI18n();

const CARD = "min-h-[3rem] cursor-pointer bg-td-tile px-3 py-2 text-[0.92rem] leading-6";

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const options = computed<Record<string, string>>(
  () => cfg.value.options || props.questions[0]?.content?.options || {},
);
const optionKeys = computed(() => Object.keys(options.value).map((k) => k.toLowerCase()));

const letterOf = (q: any) => String(props.answers[q.id]?.user_answer?.answer ?? "").toLowerCase();
const placedSet = computed(() => new Set(props.questions.map(letterOf).filter(Boolean)));

// Colonnes du tableau : groupes (slot_group) dans l'ordre, titres tirés de begriffspaar
const groups = computed(() => {
  const titles: string[] = cfg.value.begriffspaar || [];
  const out: { key: string; title: string; questions: any[] }[] = [];
  for (const q of props.questions) {
    const key = String(q.content?.slot_group ?? "");
    let g = out.find((x) => x.key === key);
    if (!g) {
      g = { key, title: titles[out.length] ?? key, questions: [] };
      out.push(g);
    }
    g.questions.push(q);
  }
  return out;
});

const selected = ref<string | null>(null);

// Une affirmation n'occupe qu'une case
function place(q: any, key: string) {
  const k = key.toLowerCase();
  for (const other of props.questions) {
    if (other.id !== q.id && letterOf(other) === k) emit("answer", other.id, { answer: "" });
  }
  emit("answer", q.id, { answer: k });
  selected.value = null;
}

function onDragStart(key: string, e: DragEvent) {
  e.dataTransfer?.setData("text/plain", key);
}

function onDrop(q: any, e: DragEvent) {
  const key = e.dataTransfer?.getData("text/plain");
  if (key) place(q, key);
}

function onDropBack(e: DragEvent) {
  const key = (e.dataTransfer?.getData("text/plain") || "").toLowerCase();
  const holder = props.questions.find((q) => letterOf(q) === key);
  if (holder) emit("answer", holder.id, { answer: "" });
}

function onSlotClick(q: any) {
  if (selected.value) place(q, selected.value);
}
</script>