<!-- app/pages/admin/exams/[subjectId].vue -->
<template>
  <div class="space-y-5">
    <button
      type="button"
      class="inline-flex items-center gap-1.5 text-sm text-muted transition-colors hover:text-ink"
      @click="router.back()"
    >
      <i class="pi pi-arrow-left text-xs" />
      Retour aux examens
    </button>

    <div v-if="loading" class="space-y-4">
      <div class="h-28 animate-pulse rounded-card bg-card-2" />
      <div v-for="n in 3" :key="n" class="h-40 animate-pulse rounded-card bg-card-2" />
    </div>

    <div
      v-else-if="!subject"
      class="flex flex-col items-center gap-3 rounded-card border border-dashed border-line bg-card px-6 py-12 text-center"
    >
      <span class="flex size-12 items-center justify-center rounded-full bg-red-500/10 text-red-600">
        <i class="pi pi-exclamation-triangle" />
      </span>
      <p class="text-sm font-medium text-ink">Sujet introuvable</p>
      <Button label="Retour" outlined size="small" @click="router.back()" />
    </div>

    <template v-else>
      <SubjectHeader
        v-model:only-incomplete="onlyIncomplete"
        :subject
        :exam-name="examName"
        :stats="headerStats"
        :all-expanded="allExpanded"
        :uploading="uploadingKey === 'subject'"
        @toggle-all="toggleAllTeile"
        @upload="(files) => uploadImages(files)"
      />

      <ModuleCard
        v-for="mod in visibleModules"
        :key="mod.id"
        :mod
        :expanded="expandedTeile"
        :uploading-key="uploadingKey"
        :api-base="apiBase"
        :only-incomplete="onlyIncomplete"
        @toggle="toggleTeil"
        @upload="onTeilUpload"
        @remove="confirmRemove"
      />

      <div
        v-if="onlyIncomplete && !visibleModules.length"
        class="flex flex-col items-center gap-2 rounded-card border border-dashed border-emerald-500/40 bg-emerald-500/5 px-6 py-10 text-center"
      >
        <i class="pi pi-check-circle text-2xl text-emerald-600" />
        <p class="text-sm font-medium text-ink">Tout est complet : images et audios sont en place.</p>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import SubjectHeader from "~/components/admin/subject/SubjectHeader.vue";
import ModuleCard from "~/components/admin/subject/ModuleCard.vue";
import { useAdminSubject } from "~/composables/useAdminSubject";
import { teilStatus, type ImageSlot } from "~/composables/useTeilSlots";

definePageMeta({ layout: "admin" });

const route = useRoute();
const router = useRouter();
const confirm = useConfirm();

const subjectId = route.params.subjectId as string;
const examId = route.query.examId as string;

const { apiBase, loading, subject, examName, uploadingKey, load, uploadImages, removeImage } = useAdminSubject(subjectId, examId);

const expandedTeile = ref<Set<string>>(new Set());
const onlyIncomplete = ref(false);

onMounted(load);

// ── Chiffres ──
const allTeile = computed<any[]>(() => (subject.value?.modules ?? []).flatMap((m: any) => m.teile ?? []));

const visibleModules = computed<any[]>(() => {
  const modules = subject.value?.modules ?? [];
  if (!onlyIncomplete.value) return modules;
  return modules.filter((m: any) => (m.teile ?? []).some((t: any) => !teilStatus(t).complete));
});

const headerStats = computed(() => {
  const teile = allTeile.value;
  const st = teile.map(teilStatus);
  const sum = (k: "imgTotal" | "imgFilled" | "audioTotal" | "audioFilled") => st.reduce((s, x) => s + x[k], 0);
  const imgT = sum("imgTotal"), imgF = sum("imgFilled"), audT = sum("audioTotal"), audF = sum("audioFilled");
  return [
    { label: "Modules", value: subject.value?.modules?.length ?? 0 },
    { label: "Teile", value: teile.length },
    { label: "Questions", value: teile.reduce((s, t) => s + (t.questions?.length ?? 0), 0) },
    { label: "Images", value: imgT ? `${imgF}/${imgT}` : "-", tone: imgT && imgF < imgT ? "text-amber-600" : undefined },
    { label: "Audios", value: audT ? `${audF}/${audT}` : "-", tone: audT && audF < audT ? "text-amber-600" : undefined },
  ];
});

// ── Dépliage ──
function toggleTeil(teilId: string) {
  const next = new Set(expandedTeile.value);
  if (next.has(teilId)) next.delete(teilId);
  else next.add(teilId);
  expandedTeile.value = next;
}

const allExpanded = computed(() => allTeile.value.length > 0 && allTeile.value.every((t) => expandedTeile.value.has(t.id)));

function toggleAllTeile() {
  expandedTeile.value = allExpanded.value ? new Set() : new Set(allTeile.value.map((t) => t.id));
}

// ── Images ──
async function onTeilUpload(teil: any, files: File[]) {
  const ok = await uploadImages(files, teil);
  if (ok && !expandedTeile.value.has(teil.id)) toggleTeil(teil.id);
}

function confirmRemove(teil: any, slot: ImageSlot) {
  confirm.require({
    header: "Supprimer l'image",
    message: `Retirer l'image « ${slot.label} » du Teil ${teil.teil_number} ? Le fichier reste sur le serveur, seul le lien est supprimé.`,
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Supprimer",
    rejectLabel: "Annuler",
    acceptClass: "p-button-danger",
    accept: () => removeImage(teil, slot),
  });
}

watchEffect(() => {
  if (subject.value) {
    useHead({ title: `${subject.value.name || "Sujet " + subject.value.subject_number} | Admin` });
  }
});
</script>