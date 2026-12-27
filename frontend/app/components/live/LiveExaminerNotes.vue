<!-- components/live/LiveExaminerNotes.vue -->
<template>
  <section class="space-y-3 rounded-card border border-line bg-card p-5 shadow-soft">
    <div>
      <h2 class="text-sm font-semibold text-ink">{{ t("teacher.live.notes_title") }}</h2>
      <p class="mt-0.5 text-xs text-muted">{{ t("teacher.live.notes_text") }}</p>
    </div>

    <!-- Un onglet par candidat en mode groupe -->
    <div v-if="sessions.length > 1" class="flex flex-wrap gap-2">
      <button
        v-for="s in sessions"
        :key="s.id"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors"
        :class="activeId === s.id ? 'border-primary bg-primary/10 text-primary' : 'border-line bg-card text-muted hover:border-primary/30'"
        @click="activeId = s.id"
      >
        {{ s.student_name || t("teacher.live.candidate") }}
        <span v-if="isDirty(s.id)" class="size-1.5 rounded-full bg-amber-500" />
      </button>
    </div>

    <Textarea v-model="draft" rows="8" class="w-full" :placeholder="t('teacher.live.notes_placeholder')" />

    <div class="flex items-center gap-3">
      <Button
        :label="t('common.save')"
        icon="pi pi-check"
        :loading="saving"
        :disabled="!activeDirty || !draft.trim()"
        @click="save"
      />
      <span v-if="activeSaved" class="text-xs text-emerald-600">
        <i class="pi pi-check text-[10px]" />
        {{ t("teacher.live.notes_saved") }}
      </span>
      <span v-else-if="activeDirty" class="text-xs text-amber-600">
        {{ t("centre.settings.preview_pending") }}
      </span>
    </div>
    <p v-if="error" class="text-xs text-red-600">{{ error }}</p>
  </section>
</template>

<script setup lang="ts">
import type { LiveSessionResponse } from "#shared/api";

const props = defineProps<{ sessions: LiveSessionResponse[] }>();

const { t } = useI18n();
const liveSessionStore = useLiveSessionStore();

const activeId = ref<string | null>(null);
const drafts = ref<Record<string, string>>({});
const saved = ref<Record<string, string>>({});
const saving = ref(false);
const error = ref<string | null>(null);

watch(
  () => props.sessions,
  (list) => {
    for (const s of list) {
      if (!(s.id in drafts.value)) {
        drafts.value[s.id] = s.examiner_notes || "";
        saved.value[s.id] = s.examiner_notes || "";
      }
    }
    if (!activeId.value || !list.some((s) => s.id === activeId.value)) {
      activeId.value = list[0]?.id ?? null;
    }
  },
  { immediate: true },
);

watch(activeId, () => {
  error.value = null;
});

const draft = computed({
  get: () => (activeId.value ? drafts.value[activeId.value] ?? "" : ""),
  set: (value: string) => {
    if (activeId.value) drafts.value[activeId.value] = value;
  },
});

function isDirty(id: string) {
  return (drafts.value[id] ?? "") !== (saved.value[id] ?? "");
}

const activeDirty = computed(() => !!activeId.value && isDirty(activeId.value));
const activeSaved = computed(
  () => !!activeId.value && !!saved.value[activeId.value] && !activeDirty.value,
);

async function save() {
  const id = activeId.value;
  if (!id) return;
  saving.value = true;
  error.value = null;
  const notes = drafts.value[id] ?? "";
  const result = await liveSessionStore.submitNotes(id, { notes });
  saving.value = false;
  if (result.success) saved.value[id] = notes;
  else error.value = result.error || t("centre.settings.save_error");
}
</script>