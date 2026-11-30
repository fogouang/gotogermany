// app/composables/useTeilSlots.ts
// Fonctions pures : emplacements d'images, phases audio et état d'un Teil.

export interface ImageSlot {
  id: string;
  type: string;
  key?: string;
  badge: string;
  label: string;
  path: string | null;
  expected?: string;
  wide?: boolean;
}

export interface PhaseSlot {
  id: string;
  kind: string;
  label: string;
  seconds: number | null;
  file: string | null;
  audio: boolean;
  ready: boolean;
}

const PHASE_LABELS: Record<string, string> = {
  instructions_audio: "Consigne lue",
  preview: "Temps de lecture",
  media: "Hörtext",
  review: "Temps de contrôle",
  prep: "Préparation",
  stimulus_audio: "Beitrag",
  prompt_audio: "Question",
  speak: "Parole",
};

const AUDIO_PHASES = new Set([
  "instructions_audio",
  "media",
  "stimulus_audio",
  "prompt_audio",
]);

const basename = (p: unknown) =>
  String(p ?? "")
    .split("/")
    .pop() ?? "";

export function teilImageSlots(teil: any): ImageSlot[] {
  const c = teil?.config ?? {};
  const slots: ImageSlot[] = [];

  if (c.context_image !== undefined) {
    const uploaded = String(c.context_image || "").startsWith("exams/");
    slots.push({
      id: "context_image",
      type: "context_image",
      badge: "Contexte",
      label: "Photo de contexte",
      path: uploaded ? c.context_image : null,
      expected: uploaded ? undefined : basename(c.context_image) || undefined,
      wide: true,
    });
  }
  if (c.persons) {
    for (const [key, person] of Object.entries<any>(c.persons)) {
      slots.push({
        id: `persons-${key}`,
        type: "persons",
        key,
        badge: key,
        label: person?.name || "Personne",
        path: person?.image ?? null,
      });
    }
  }
  if (c.speakers) {
    for (const [key, speaker] of Object.entries<any>(c.speakers)) {
      const isObj = typeof speaker === "object" && speaker !== null;
      slots.push({
        id: `speakers-${key}`,
        type: "speakers",
        key,
        badge: key,
        label: isObj ? speaker?.name || "Speaker" : String(speaker),
        path: isObj ? (speaker?.image ?? null) : null,
      });
    }
  }
  if (c.audio_images) {
    for (const [num, path] of Object.entries<any>(c.audio_images)) {
      slots.push({
        id: `audio-${num}`,
        type: "audio_images",
        key: num,
        badge: `Audio ${num}`,
        label: "Image d'audio",
        path: path || null,
      });
    }
  }
  if (c.anzeigen) {
    for (const [key, anzeige] of Object.entries<any>(c.anzeigen)) {
      const isObj = typeof anzeige === "object" && anzeige !== null;
      slots.push({
        id: `anzeigen-${key}`,
        type: "anzeigen",
        key,
        badge: String(key).toUpperCase(),
        label: (isObj && anzeige?.title) || "Annonce",
        path: isObj ? (anzeige?.image ?? null) : null,
      });
    }
  }
  if (Array.isArray(c.bilder)) {
    c.bilder.forEach((path: string | null, i: number) => {
      slots.push({
        id: `bilder-${i}`,
        type: "bilder",
        key: String(i),
        badge: `Bild ${i + 1}`,
        label: "Bildmontage",
        path: path || null,
      });
    });
  }
  if (c.question_images) {
    for (const [num, path] of Object.entries<any>(c.question_images)) {
      slots.push({
        id: `qimg-${num}`,
        type: "question_images",
        key: num,
        badge: `Q${num}`,
        label: "Image de question",
        path: path || null,
      });
    }
  }
  if (c.option_images) {
    for (const [num, opts] of Object.entries<any>(c.option_images)) {
      for (const [opt, path] of Object.entries<any>(opts ?? {})) {
        slots.push({
          id: `oimg-${num}-${opt}`,
          type: "option_images",
          key: `${num}:${opt}`,
          badge: `Q${num} ${opt.toUpperCase()}`,
          label: "Image d'option",
          path: path || null,
        });
      }
    }
  }
  const singles: Array<[string, string]> = [
    ["article_image", "Article"],
    ["stimulus_image", "Stimulus"],
    ["topic_image", "Topic"],
    ["image", "Image"],
  ];
  for (const [field, label] of singles) {
    if (c[field] !== undefined) {
      slots.push({
        id: field,
        type: field,
        badge: label,
        label,
        path: c[field] || null,
        wide: true,
      });
    }
  }
  return slots;
}

export function teilPhaseSlots(teil: any): PhaseSlot[] {
  const raw = teil?.config?.phases;
  if (!raw) return [];
  const entries: Array<[string, any]> = Array.isArray(raw)
    ? raw.map((p: any, i: number) => [
        p?.type ?? p?.kind ?? p?.phase ?? String(i),
        p,
      ])
    : Object.entries<any>(raw);

  return entries.map(([kind, p], i) => {
    const audio = AUDIO_PHASES.has(kind) || !!p?.file;
    return {
      id: `${kind}-${i}`,
      kind,
      label: PHASE_LABELS[kind] ?? kind,
      seconds: p?.duration_seconds ?? p?.seconds ?? null,
      file: p?.file ? basename(p.file) : null,
      audio,
      ready: audio ? p?.duration_seconds != null : true,
    };
  });
}

export function teilStatus(teil: any) {
  const images = teilImageSlots(teil);
  const audios = teilPhaseSlots(teil).filter((p) => p.audio);
  const imgFilled = images.filter((s) => !!s.path).length;
  const audioFilled = audios.filter((p) => p.ready).length;
  return {
    imgTotal: images.length,
    imgFilled,
    audioTotal: audios.length,
    audioFilled,
    complete: imgFilled === images.length && audioFilled === audios.length,
  };
}

/** Copie du config sans l'image visée (pour la suppression). */
export function configWithoutImage(config: any, slot: ImageSlot): any {
  const c = JSON.parse(JSON.stringify(config ?? {}));
  const key = slot.key ?? "";
  switch (slot.type) {
    case "context_image":
      // On garde le nom attendu pour pouvoir réimporter la photo
      c.context_image = `img/${basename(c.context_image)}`;
      break;
    case "persons":
      if (c.persons?.[key]) delete c.persons[key].image;
      break;
    case "speakers":
    case "anzeigen":
      if (typeof c[slot.type]?.[key] === "object")
        delete c[slot.type][key].image;
      break;
    case "audio_images":
    case "question_images":
      if (c[slot.type]) {
        delete c[slot.type][key];
        if (!Object.keys(c[slot.type]).length) delete c[slot.type];
      }
      break;
    case "bilder":
      if (Array.isArray(c.bilder)) c.bilder[Number(key)] = null;
      break;
    case "option_images": {
      const [num = "", opt = ""] = key.split(":");
      if (num && opt && c.option_images?.[num]) {
        delete c.option_images[num][opt];
        if (!Object.keys(c.option_images[num]).length)
          delete c.option_images[num];
      }
      break;
    }
    default:
      delete c[slot.type];
  }
  return c;
}

export function formatSeconds(s: number | null | undefined): string {
  if (s == null) return "-";
  const total = Math.round(s);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
}

export function questionText(q: any): string {
  const c = q?.content ?? {};
  if (typeof c === "string") return c;
  return (
    c.statement ||
    c.stem ||
    c.text ||
    c.question ||
    c.satz ||
    c.aussage ||
    c.scenario ||
    c.situation ||
    c.prompt ||
    "-"
  );
}
