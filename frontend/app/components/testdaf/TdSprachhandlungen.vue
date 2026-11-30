<template>
  <div class="grid h-full grid-cols-[3fr_2fr] gap-10">
    <!-- Texte : repères 1 à 4 à glisser (ou cliquer) vers les affirmations -->
    <div class="h-full overflow-y-auto pr-4">
      <h3 v-if="cfg.title" class="mb-3 text-[0.95rem] font-bold">{{ cfg.title }}</h3>
      <p v-for="(parts, pi) in paragraphs" :key="pi" class="mb-4 text-[0.95rem] leading-9">
        <template v-for="(part, k) in parts" :key="k">
          <template v-if="part.kind === 'text'">{{ part.value }}</template>
          <span
            v-else
            draggable="true"
            role="button"
            :class="numberClass(part.value)"
            @dragstart="onDragStart(part.value, $event)"
            @click="selected = selected === part.value ? null : part.value"
          >
            {{ part.value }}
          </span>
        </template>
      </p>
    </div>

    <ul class="h-full space-y-3 overflow-y-auto">
      <li v-for="(label, key) in options" :key="key" class="flex items-center gap-4 text-[0.95rem]">
        <span
          class="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center border border-dashed border-td-tile-border bg-td-tile text-sm font-bold"
          @dragover.prevent
          @drop="onDrop(String(key), $event)"
          @click="onBoxClick(String(key))"
        >
          {{ numberIn(String(key)) }}
        </span>
        <span>{{ label }}</span>
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const { paragraphs: toParagraphs, splitMarkers } = useTestdafFormat();

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const options = computed<Record<string, string>>(
  () => cfg.value.options || props.questions[0]?.content?.options || {},
);

const paragraphs = computed(() =>
  toParagraphs(cfg.value.stimulus_text).map((p) => splitMarkers(p.replace(/\n/g, " "), /\[(\d+)\]/)),
);

// Repère [n] du texte -> question n (slot_index)
const byMarker = computed<Record<string, any>>(() =>
  Object.fromEntries(props.questions.map((q, i) => [String(q.content?.slot_index ?? i + 1), q])),
);

const selected = ref<string | null>(null);

const letterOf = (n: string) => {
  const q = byMarker.value[n];
  return q ? String(props.answers[q.id]?.user_answer?.answer ?? "").toLowerCase() : "";
};

const numberIn = (key: string) => Object.keys(byMarker.value).find((n) => letterOf(n) === key.toLowerCase()) ?? "";

// Une affirmation ne reçoit qu'un repère
function assign(n: string, key: string) {
  const k = key.toLowerCase();
  const holder = numberIn(k);
  if (holder && holder !== n) emit("answer", byMarker.value[holder].id, { answer: "" });
  const q = byMarker.value[n];
  if (q) emit("answer", q.id, { answer: k });
  selected.value = null;
}

function onBoxClick(key: string) {
  if (selected.value) {
    assign(selected.value, key);
    return;
  }
  const n = numberIn(key);
  if (n) emit("answer", byMarker.value[n].id, { answer: "" });
}

function onDragStart(n: string, e: DragEvent) {
  e.dataTransfer?.setData("text/plain", n);
}

function onDrop(key: string, e: DragEvent) {
  const n = e.dataTransfer?.getData("text/plain");
  if (n) assign(n, key);
}

const numberClass = (n: string) => [
  "mx-1 inline-flex h-7 min-w-7 cursor-pointer items-center justify-center bg-td-tile px-1.5 align-middle text-sm",
  selected.value === n ? "border-2 border-td-orange" : "border border-dashed border-td-tile-border",
  letterOf(n) ? "opacity-40" : "",
];
</script>