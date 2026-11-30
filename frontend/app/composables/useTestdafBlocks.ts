/**
 * composables/useTestdafBlocks.ts
 *
 * TestDaF digital : une Aufgabe = un bloc chronométré par le serveur
 * (block_deadline, block_seconds). Même ordre que le backend :
 * modules dans l'ordre d'affichage, Aufgaben par numéro, Sprechen exclu.
 */
export function useTestdafBlocks() {
  const store = useSessionStore();

  const blocks = computed(() =>
    store.modules.flatMap((m: any, mi: number) =>
      [...(m.teile || [])]
        .sort((a: any, b: any) => a.teil_number - b.teil_number)
        .map((teil: any) => ({ mi, module: m, teil })),
    ),
  );

  const index = ref(0);
  const deadline = ref<number | null>(null);
  const blockSeconds = ref(0);
  const now = ref(Date.now());
  let ticker: ReturnType<typeof setInterval> | null = null;

  const current = computed(() => blocks.value[index.value] ?? null);

  const remaining = computed(() =>
    deadline.value === null ? 0 : Math.max(0, Math.ceil((deadline.value - now.value) / 1000)),
  );

  // Temps écoulé dans l'Aufgabe (sert à dérouler les phases du Hören, reprise comprise)
  const elapsed = computed(() =>
    deadline.value === null ? 0 : Math.max(0, blockSeconds.value - (deadline.value - now.value) / 1000),
  );

  /** Même calcul que le serveur : phases (durées fixes + audios), sinon time_minutes. */
  function teilSeconds(teil: any): number {
    const phases = (teil?.config?.phases || []).filter((p: any) => p && typeof p === "object");
    if (phases.length) {
      let total = 0;
      let complete = true;
      for (const p of phases) {
        const v = p.seconds ?? p.duration_seconds;
        if (v == null) {
          complete = false;
          break;
        }
        total += Number(v) || 0;
      }
      if (complete && total > 0) return Math.ceil(total);
    }
    return (Number(teil?.time_minutes) || 0) * 60 || 60;
  }

  // Aufgaben terminées dans cet onglet (passage anticipé, Beenden) : pas de reprise dessus
  const doneKey = computed(() => `gtg_td_done_${store.sessionId}`);

  function readDone(): number {
    try {
      const raw = sessionStorage.getItem(doneKey.value);
      if (raw === null) return -1;
      const v = Number(raw);
      return Number.isInteger(v) ? v : -1;
    } catch {
      return -1;
    }
  }

  function markDone(i: number) {
    try {
      sessionStorage.setItem(doneKey.value, String(Math.max(i, readDone())));
    } catch {
      /* stockage indisponible */
    }
  }

  // Heure de fin du serveur, corrigée de l'écart d'horloge du navigateur
  const serverDeadline = (s: any) =>
    Date.parse(s.block_deadline) + (Date.now() - Date.parse(s.server_now));

  function apply(state: any, i: number) {
    index.value = i;
    const fallback = teilSeconds(blocks.value[i]?.teil);
    deadline.value = state?.block_deadline ? serverDeadline(state) : Date.now() + fallback * 1000;
    blockSeconds.value = Number(state?.block_seconds) || fallback;
    now.value = Date.now();
  }

  async function start(i: number) {
    const state = await store.advanceBlock(i);
    apply(state, i);
  }

  /** Reprise : Aufgabe en cours et temps restant donnés par le serveur. */
  async function load() {
    const state = await store.fetchBlockState();
    if (!state?.block_deadline || !blocks.value.length) return { started: false, expired: false };
    const i = Math.min(state.current_block, blocks.value.length - 1);
    apply(state, i);
    return { started: true, expired: (deadline.value ?? 0) <= Date.now() || i <= readDone() };
  }

  const questionsOf = (teil: any) =>
    store.questions
      .filter((q: any) => q.teil_id === teil?.id)
      .sort((a: any, b: any) => a.question_number - b.question_number);

  onMounted(() => {
    ticker = setInterval(() => (now.value = Date.now()), 250);
  });
  onBeforeUnmount(() => {
    if (ticker) clearInterval(ticker);
  });

  return { blocks, index, current, remaining, elapsed, teilSeconds, start, load, markDone, questionsOf };
}