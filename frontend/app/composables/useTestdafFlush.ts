/**
 * composables/useTestdafFlush.ts
 *
 * Les champs à saisie différée (textes, réponses courtes) s'enregistrent ici :
 * le lecteur les vide avant de fermer une Aufgabe, pour ne rien perdre.
 */
import type { InjectionKey } from "vue";

const KEY: InjectionKey<Set<() => void>> = Symbol("testdaf-flush");

/** Côté lecteur : renvoie la fonction qui vide tous les champs ouverts. */
export function provideTestdafFlush() {
  const registry = new Set<() => void>();
  provide(KEY, registry);
  return () => registry.forEach((fn) => fn());
}

/** Côté champ : fn envoie la saisie en attente. Appelée aussi au démontage. */
export function useTestdafFlush(fn: () => void) {
  const registry = inject(KEY, null);
  onMounted(() => registry?.add(fn));
  onBeforeUnmount(() => {
    fn();
    registry?.delete(fn);
  });
}