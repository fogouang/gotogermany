/**
 * composables/useTestdafAudio.ts
 *
 * Un seul élément audio pour tout le Hören TestDaF. Le clic sur
 * « Hören beginnen » le débloque : les Aufgaben suivantes peuvent alors
 * démarrer sans nouveau clic, y compris sur iPhone.
 */
const SILENCE =
  "data:audio/wav;base64,UklGRnQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YVAAAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgA==";

let element: HTMLAudioElement | null = null;

export function useTestdafAudio() {
  const getAudio = (): HTMLAudioElement => {
    if (!element) {
      element = new Audio();
      element.preload = "auto";
    }
    return element;
  };

  /** À appeler directement dans un clic, avant tout await. */
  const unlockAudio = () => {
    const el = getAudio();
    el.src = SILENCE;
    el.play().catch(() => {});
  };

  return { getAudio, unlockAudio };
}