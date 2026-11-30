/**
 * composables/useTestdafResult.ts
 *
 * TestDaF digital, page de résultat : note sur 20, niveau TDN,
 * réponses affichées en clair (mot, phrase, affirmation) plutôt qu'en lettres.
 */
const TDN_BANDS = [
  { tdn: "unter TDN 3", min: 0, max: 4 },
  { tdn: "TDN 3", min: 5, max: 9 },
  { tdn: "TDN 4", min: 10, max: 15 },
  { tdn: "TDN 5", min: 16, max: 20 },
];

export function useTestdafResult() {
  const toTwenty = (got: number, max: number) => (max > 0 ? Math.round((got / max) * 20) : 0);
  const tdnOf = (points: number) => TDN_BANDS.find((b) => points >= b.min && points <= b.max)?.tdn ?? "";
  const fmt = (n: number) => String(Math.round((Number(n) || 0) * 10) / 10).replace(".", ",");

  const letter = (v: unknown) => String(v ?? "").trim().toLowerCase();

  const userValue = (a: any): string => {
    const ua = a?.user_answer || {};
    return String(ua.answer ?? ua.text ?? "").trim();
  };

  const shorten = (text: string, n = 8) => {
    const w = String(text || "").split(/\s+/).filter(Boolean);
    return w.length > n ? `${w.slice(0, n).join(" ")} …` : w.join(" ");
  };

  /** Texte d'un choix (lettre, numéro de phrase...) pour l'Aufgabe donnée. */
  function choiceText(teil: any, a: any, key: string): string {
    if (!key) return "";
    const cfg = teil?.config || {};
    const c = a?.content || {};
    const k = letter(key);
    switch (teil?.format_type) {
      case "fehler_in_zusammenfassung":
        return String(cfg.summary_sentences?.[key] ?? cfg.summary_sentences?.[k] ?? key);
      case "woerter_im_transkript":
      case "kurzantwort":
        return key;
      case "textabschnitte_ordnen":
        return shorten(String((cfg.segments || c.segments || {})[k] ?? key));
    }
    const opts: Record<string, string> = c.options || cfg.options || {};
    if (cfg.options_reusable && cfg.tabelle?.columns) {
      const i = Object.keys(opts).map(letter).indexOf(k);
      if (i >= 0 && cfg.tabelle.columns[i]) return String(cfg.tabelle.columns[i]);
    }
    return String(opts[k] ?? opts[key] ?? opts[k.toUpperCase()] ?? key);
  }

  return { toTwenty, tdnOf, fmt, letter, userValue, shorten, choiceText };
}