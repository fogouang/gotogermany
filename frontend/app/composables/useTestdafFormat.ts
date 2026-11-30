/**
 * composables/useTestdafFormat.ts
 *
 * TestDaF digital : URLs des médias, découpage des textes (lacunes, repères)
 * et mise en forme des consignes comme à l'écran officiel.
 */
export type TdPart = { kind: "text" | "gap"; value: string };

// Phrases d'action de la consigne, en gras à l'écran officiel
const ACTION_START =
  /^(Klicken|Ziehen|Ergänzen|Beantworten|Ordnen|Notieren|Bringen|Entscheiden|Markieren|Erläutern|Fassen|Wägen|Sagen|Geben|Äußern|Nehmen)/;

// Durées, nombre de mots et « einmal » : en gras dans la consigne
const EMPHASIS =
  /(\d+\s*(?:Minuten?|Sekunden?)(?:\s*und\s*\d+\s*Sekunden?)?|\d+(?:\s*[–-]\s*\d+)?\s*Wörter|\beinmal\b)/g;

// Types d'Aufgabe officiels, dans l'ordre du TestDaF digital.
// Utilisés si le sujet n'a pas de « name » (sujets importés avant le correctif).
const OFFICIAL_NAMES: Record<string, string[]> = {
  lesen: [
    "Lückentext ergänzen",
    "Textabschnitte ordnen",
    "Multiple Choice",
    "Sprachhandlungen zuordnen",
    "Aussagen Kategorien zuordnen",
    "Aussagen einem Begriffspaar zuordnen",
    "Fehler in Zusammenfassung erkennen",
  ],
  hoeren: [
    "Übersicht ergänzen",
    "Aussagen einem Begriffspaar zuordnen",
    "Fehler in Zusammenfassung erkennen",
    "Aussagen Personen zuordnen",
    "Gliederung ergänzen",
    "Multiple Choice",
    "Laut- und Schriftbild abgleichen",
  ],
  schreiben: [
    "Argumentativen Text schreiben",
    "Lesetext und Grafik zusammenfassen",
  ],
};

const moduleKey = (slug?: string | null) => {
  const s = String(slug || "").toLowerCase();
  if (s.includes("les")) return "lesen";
  if (["hor", "hoer", "hör"].some((p) => s.includes(p))) return "hoeren";
  if (s.includes("schreib")) return "schreiben";
  return "";
};

export function useTestdafFormat() {
  const config = useRuntimeConfig();
  const apiBase =
    (config.public.apiBaseUrl as string) || "http://localhost:8001";

  const escapeHtml = (s: string) =>
    s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const clean = (p?: string | null) =>
    String(p || "")
      .replace(/\\/g, "/")
      .replace(/^\/+/, "");
  const audioUrl = (p?: string | null) =>
    p ? `${apiBase}/audio/${clean(p)}` : "";
  const imageUrl = (p?: string | null) =>
    p ? `${apiBase}/images/${clean(p)}` : "";

  const paragraphs = (text?: string | null) =>
    String(text || "")
      .split(/\n\s*\n/)
      .map((s) => s.trim())
      .filter(Boolean);

  /** « Text _1_ Text » ou « Text [1] Text » -> morceaux de texte et repères (groupe 1 du motif). */
  const splitMarkers = (text: string, pattern: RegExp): TdPart[] => {
    const re = new RegExp(pattern.source, "g");
    const parts: TdPart[] = [];
    let last = 0;
    for (const m of text.matchAll(re)) {
      const at = m.index ?? 0;
      if (at > last) parts.push({ kind: "text", value: text.slice(last, at) });
      parts.push({ kind: "gap", value: m[1] ?? "" });
      last = at + m[0].length;
    }
    if (last < text.length)
      parts.push({ kind: "text", value: text.slice(last) });
    return parts;
  };

  /** Consigne en lignes : phrases d'action en gras, ligne « Sie haben X Zeit » détachée. */
  const instructionLines = (text?: string | null) =>
    String(text || "")
      .replace(/\s+/g, " ")
      .trim()
      .split(/(?<=[.!?])\s+(?=[A-ZÄÖÜ„])/)
      .filter(Boolean)
      .map((s) => ({
        html: escapeHtml(s).replace(EMPHASIS, "<strong>$1</strong>"),
        bold: ACTION_START.test(s),
        spaced: /^Sie haben \d/.test(s),
      }));

  const clock = (seconds: number) => {
    const s = Math.max(0, Math.floor(seconds || 0));
    return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  };

  /** Nom de l'Aufgabe : celui du sujet, sinon le type officiel d'après son numéro. */
  const aufgabeName = (teil: any, moduleSlug?: string | null): string =>
    teil?.config?.name ||
    OFFICIAL_NAMES[moduleKey(moduleSlug)]?.[(teil?.teil_number ?? 0) - 1] ||
    "";

  return {
    apiBase,
    escapeHtml,
    audioUrl,
    imageUrl,
    paragraphs,
    splitMarkers,
    instructionLines,
    clock,
    aufgabeName,
  };
}
