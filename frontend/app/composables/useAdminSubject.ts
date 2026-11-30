// app/composables/useAdminSubject.ts
// Chargement du sujet (trié), envoi et suppression des images du config.
import { configWithoutImage, type ImageSlot } from "~/composables/useTeilSlots";

export function useAdminSubject(subjectId: string, examId: string) {
  const config = useRuntimeConfig();
  const toast = useToast();
  const apiBase = config.public.apiBaseUrl || "http://localhost:8001";

  const loading = ref(true);
  const subject = ref<any>(null);
  const examName = ref("");
  const uploadingKey = ref<string | null>(null); // id du Teil, ou "subject"

  async function api() {
    const mod = await import("#shared/api");
    mod.OpenAPI.BASE = apiBase;
    mod.OpenAPI.TOKEN = useCookie("access_token").value ?? undefined;
    return mod;
  }

  function sortSubject(found: any) {
    found.modules = [...(found.modules ?? [])].sort((a: any, b: any) => (a.display_order ?? 0) - (b.display_order ?? 0));
    for (const m of found.modules) {
      m.teile = [...(m.teile ?? [])].sort((a: any, b: any) => (a.teil_number ?? 0) - (b.teil_number ?? 0));
    }
    return found;
  }

  async function findSubject() {
    const { ExamsService } = await api();
    const detail = await ExamsService.getExamDetailApiV1ExamsExamIdGet(examId);
    examName.value = detail.name;
    for (const level of detail.levels ?? []) {
      const found = level.subjects?.find((s: any) => s.id === subjectId);
      if (found) return found as any;
    }
    return null;
  }

  async function load() {
    loading.value = true;
    try {
      const found = await findSubject();
      if (!found) return;
      const { QuestionsService } = await api();
      const teile = (found.modules ?? []).flatMap((m: any) => m.teile ?? []);
      await Promise.all(
        teile.map(async (teil: any) => {
          try {
            teil.questions = await QuestionsService.adminGetQuestionsApiV1AdminTeileTeilIdQuestionsGet(teil.id);
          } catch {
            teil.questions = [];
          }
        }),
      );
      subject.value = sortSubject(found);
    } finally {
      loading.value = false;
    }
  }

  /** Recharge seulement les config des Teile (après un envoi). */
  async function refreshConfigs() {
    const found = await findSubject();
    if (!found || !subject.value) return;
    const configs = new Map<string, any>();
    for (const m of found.modules ?? []) for (const t of m.teile ?? []) configs.set(t.id, t.config);
    for (const m of subject.value.modules) for (const t of m.teile) if (configs.has(t.id)) t.config = configs.get(t.id);
  }

  async function uploadImages(files: File[], teil?: any): Promise<boolean> {
    if (!files.length || !subject.value) return false;
    uploadingKey.value = teil?.id ?? "subject";
    try {
      const { OpenAPI } = await api();
      const formData = new FormData();
      for (const file of files) formData.append("files", file);
      formData.append("subject_number", String(subject.value.subject_number));
      if (teil) formData.append("teil_id", teil.id);

      const response = await fetch(`${OpenAPI.BASE}/api/v1/exams/admin/${examId}/teil-images`, {
        method: "POST",
        credentials: "include",
        body: formData,
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || result.error) throw new Error(result.detail || result.error || "Erreur lors de l'envoi");

      await refreshConfigs();
      toast.add({ severity: "success", summary: `${result.updated ?? 0} image(s) associée(s)`, life: 3000 });
      if (result.not_found?.length) {
        toast.add({
          severity: "warn",
          summary: `${result.not_found.length} fichier(s) ignoré(s)`,
          detail: result.not_found.join("\n"),
          life: 8000,
        });
      }
      return true;
    } catch (err: any) {
      toast.add({ severity: "error", summary: err.message || "Erreur lors de l'envoi", life: 4000 });
      return false;
    } finally {
      uploadingKey.value = null;
    }
  }

  async function removeImage(teil: any, slot: ImageSlot) {
    try {
      const { ExamsService } = await api();
      const cfg = configWithoutImage(teil.config, slot);
      await ExamsService.updateTeilApiV1ExamsTeileTeilIdPatch(teil.id, { config: cfg });
      teil.config = cfg;
      toast.add({ severity: "success", summary: "Image supprimée", life: 3000 });
    } catch {
      toast.add({ severity: "error", summary: "Erreur lors de la suppression", life: 3000 });
    }
  }

  return { apiBase, loading, subject, examName, uploadingKey, load, uploadImages, removeImage };
}