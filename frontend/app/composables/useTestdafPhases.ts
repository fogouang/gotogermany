/**
 * composables/useTestdafPhases.ts
 *
 * Hören (et plus tard Sprechen) : déroule les phases d'une Aufgabe
 * (consigne lue, lecture, Hörtext, contrôle...) à partir du temps écoulé.
 * Sujet ancien sans phases : l'audio du Teil est joué comme Hörtext.
 */
import type { Ref } from "vue";

export const AUDIO_PHASES = new Set(["instructions_audio", "media", "stimulus_audio", "prompt_audio"]);

export function useTestdafPhases(teil: Ref<any>, elapsed: Ref<number>) {
  const { audioUrl } = useTestdafFormat();
  const measured = reactive<Record<string, number>>({});

  const phases = computed<any[]>(() => {
    const list = (teil.value?.config?.phases || []).filter((p: any) => p && typeof p === "object");
    if (list.length) return list;
    const file = teil.value?.config?.audio_file;
    return file ? [{ type: "media", file }] : [];
  });

  const durationOf = (p: any): number | null => {
    if (p.seconds != null) return Number(p.seconds) || 0;
    if (p.duration_seconds != null) return Number(p.duration_seconds) || 0;
    if (p.file && measured[p.file] != null) return measured[p.file] ?? 0;
    return null;
  };

  // Audio sans durée connue (import ancien) : durée lue dans le fichier
  function measure(list: any[]) {
    if (!import.meta.client) return;
    for (const p of list) {
      if (!p.file || p.seconds != null || p.duration_seconds != null || measured[p.file] != null) continue;
      const a = new Audio();
      a.preload = "metadata";
      a.onloadedmetadata = () => (measured[p.file] = Number.isFinite(a.duration) ? a.duration : 0);
      a.onerror = () => (measured[p.file] = 0);
      a.src = audioUrl(p.file);
    }
  }
  watch(phases, measure, { immediate: true });

  const timeline = computed(() => {
    let at = 0;
    return phases.value.map((p, index) => {
      const duration = durationOf(p);
      const item = { ...p, index, start: at, duration };
      at += duration ?? Number.POSITIVE_INFINITY;
      return item;
    });
  });

  const currentIndex = computed(() => {
    const e = elapsed.value;
    const i = timeline.value.findIndex((p) => e < p.start + (p.duration ?? Number.POSITIVE_INFINITY));
    return i === -1 ? timeline.value.length : i;
  });

  const current = computed(() => timeline.value[currentIndex.value] ?? null);
  const offset = computed(() => (current.value ? Math.max(0, elapsed.value - current.value.start) : 0));

  const mediaIndex = computed(() => timeline.value.findIndex((p) => p.type === "media"));
  const media = computed(() => timeline.value[mediaIndex.value] ?? null);
  const mediaState = computed(() => {
    if (mediaIndex.value < 0) return "none";
    if (currentIndex.value < mediaIndex.value) return "before";
    if (currentIndex.value === mediaIndex.value) return "playing";
    return "after";
  });

  return { timeline, current, currentIndex, offset, media, mediaState };
}