<template>
  <div class="grid h-full grid-cols-2 gap-10 overflow-y-auto pb-4">
    <!-- Cases 1 à 5 : on y dépose les textes (glisser, ou clic sur un texte puis sur une case) -->
    <div class="space-y-4">
      <div v-for="(q, i) in positions" :key="q.id" class="flex gap-3">
        <span class="w-5 pt-1 text-sm">{{ i + 1 }}.</span>
        <div :class="[TILE, 'min-h-20 flex-1 cursor-pointer']" @dragover.prevent @drop="onDrop(q, $event)" @click="onSlotClick(q)">
          <span v-if="letterOf(q)" draggable="true" class="block" @dragstart="onDragStart(letterOf(q), $event)">
            {{ segments[letterOf(q)] }}
          </span>
        </div>
      </div>
    </div>

    <!-- Textes à placer -->
    <div class="space-y-4" @dragover.prevent @drop="onDropBack">
      <div
        v-for="key in free"
        :key="key"
        draggable="true"
        :class="[TILE, 'min-h-18 cursor-grab', selected === key ? 'border-2 border-td-orange' : '']"
        @dragstart="onDragStart(key, $event)"
        @click.stop="selected = selected === key ? null : key"
      >
        {{ segments[key] }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ teil: any; questions: any[]; answers: Record<string, any> }>();
const emit = defineEmits<{ answer: [questionId: string, value: any] }>();

const TILE = "border border-dashed border-td-tile-border bg-td-tile px-2 py-2 text-[0.9rem] leading-6";

const cfg = computed<Record<string, any>>(() => props.teil.config || {});
const segments = computed<Record<string, string>>(
  () => cfg.value.segments || props.questions[0]?.content?.segments || {},
);

const positions = computed(() =>
  [...props.questions].sort(
    (a, b) => (a.content?.position ?? a.question_number) - (b.content?.position ?? b.question_number),
  ),
);

const letterOf = (q: any) => String(props.answers[q.id]?.user_answer?.answer ?? "").toLowerCase();
const placed = computed(() => new Set(positions.value.map(letterOf).filter(Boolean)));
const free = computed(() => Object.keys(segments.value).filter((k) => !placed.value.has(k.toLowerCase())));

const selected = ref<string | null>(null);

// Un texte n'occupe qu'une case
function place(q: any, key: string) {
  const k = key.toLowerCase();
  for (const other of positions.value) {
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
  const holder = positions.value.find((q) => letterOf(q) === key);
  if (holder) emit("answer", holder.id, { answer: "" });
}

function onSlotClick(q: any) {
  if (selected.value) place(q, selected.value);
  else if (letterOf(q)) emit("answer", q.id, { answer: "" });
}
</script>