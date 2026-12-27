<!-- pages/dashboard/sessions-live/[id].vue -->
<template>
  <div class="space-y-6">
    <!-- ── Chargement ── -->
    <div v-if="loadingSession" class="flex flex-col items-center gap-3 py-20">
      <ProgressSpinner style="width: 42px; height: 42px" stroke-width="3" />
      <p class="text-sm text-muted">{{ t("live_session.room.loading") }}</p>
    </div>

    <template v-else-if="session">
      <header>
        <p class="text-xs font-bold uppercase tracking-widest text-primary">Sprechen · Live-Prüfung</p>
        <h1 class="mt-0.5 text-xl font-bold text-ink">{{ t("live_session.room.title") }}</h1>
        <p class="mt-0.5 text-sm text-muted">{{ t("live_session.room.subtitle") }}</p>
      </header>

      <!-- ══ Connexion ══ -->
      <div
        v-if="connectionStatus === 'connecting'"
        class="rounded-card border border-line bg-card px-6 py-14 text-center shadow-soft"
      >
        <div class="relative mx-auto mb-5 size-14">
          <span class="absolute inset-0 animate-ping rounded-full bg-primary/30 opacity-60" />
          <span class="relative flex size-14 items-center justify-center rounded-full bg-primary/10">
            <i class="pi pi-wifi text-lg text-primary" />
          </span>
        </div>
        <p class="text-sm font-medium text-ink">{{ t("live_session.room.connecting_title") }}</p>
        <p class="mt-1 text-xs text-muted">{{ t("live_session.room.connecting_hint") }}</p>
      </div>

      <!-- ══ Préparation ══ -->
      <LivePrepPanel
        v-else-if="connectionStatus === 'preparing'"
        :duration-minutes="live.preparationInfo.value?.duration_minutes ?? 0"
        :time-left="prepTimeLeft"
        :is-ready="live.iAmReady.value"
        :is-group="live.isGroup.value"
        :ready-count="readyCount"
        :student-count="connectedStudents.length"
        @ready="live.sendReadyToStart"
      />

      <!-- ══ En direct ══ -->
      <section v-else-if="connectionStatus === 'live'" class="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <div class="min-w-0 space-y-4">
          <LiveVideoStage
            :participants="remoteParticipants"
            :speaking-slots="live.speakingSlots.value"
            :local-stream="live.localVideoStream.value"
            :local-speaking="live.localSpeaking.value"
            :mic-enabled="micEnabled"
            :elapsed-time="elapsedTime"
            :hand-raised="handRaised"
            label="Sprechen · Prüfung"
            @attach="live.attachPeerVideo"
          />

          <LiveControls
            :mic-enabled="micEnabled"
            :camera-enabled="cameraEnabled"
            :hand-raised="handRaised"
            :leave-label="t('live_session.room.leave')"
            show-hand
            @toggle-mic="toggleMic"
            @toggle-camera="toggleCamera"
            @toggle-hand="handRaised = !handRaised"
            @leave="live.endSession"
          />

          <p
            class="flex items-center gap-2 rounded-card border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs font-medium text-amber-700"
          >
            <i class="pi pi-exclamation-triangle shrink-0" />
            {{ t("live_session.room.stay_visible") }}
          </p>
        </div>

        <LiveSideTabs v-model="activeSideTab" :tabs="sideTabs" class="min-h-130">
          <template #chat>
            <LiveChatPanel
              :messages="live.chatMessages.value"
              :my-slot="live.mySlot.value"
              :participants="live.participants.value"
              @send="live.sendChatMessage"
            />
          </template>
          <template #people>
            <LiveParticipantsPanel
              :participants="live.participants.value"
              :my-slot="live.mySlot.value"
              :speaking-slots="live.speakingSlots.value"
              :local-speaking="live.localSpeaking.value"
              :show-ready="false"
            />
          </template>
          <template #status>
            <LiveStatusPanel
              :mic-enabled="micEnabled"
              :camera-enabled="cameraEnabled"
              :note="t('live_session.room.status_note')"
            />
          </template>
        </LiveSideTabs>
      </section>

      <!-- ══ Terminée ══ -->
      <div v-else-if="connectionStatus === 'ended'" class="space-y-5">
        <div class="rounded-card border border-primary/20 bg-primary/10 px-8 py-10 text-center">
          <div class="mx-auto mb-4 flex size-14 items-center justify-center rounded-full bg-card">
            <i class="pi pi-check text-2xl text-primary" />
          </div>
          <p class="text-lg font-semibold text-ink">{{ t("live_session.room.ended_title") }}</p>
          <p class="mt-1 text-sm text-muted">{{ t("live_session.room.ended_text") }}</p>
        </div>

        <div v-if="session.examiner_notes" class="overflow-hidden rounded-card border border-line bg-card shadow-soft">
          <div class="flex items-center gap-3 border-b border-line bg-card-2 px-5 py-4">
            <div class="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm text-primary">
              <i class="pi pi-user" />
            </div>
            <div>
              <p class="text-sm font-semibold text-ink">{{ t("live_session.room.feedback_title") }}</p>
              <p v-if="session.notes_sent_at" class="text-xs text-faint">{{ formatDate(session.notes_sent_at) }}</p>
            </div>
          </div>
          <p class="whitespace-pre-wrap px-5 py-4 text-sm leading-relaxed text-ink">{{ session.examiner_notes }}</p>
        </div>
        <div v-else class="rounded-card border border-dashed border-line bg-card px-6 py-10 text-center">
          <i class="pi pi-clock mb-2 block text-2xl text-faint" />
          <p class="text-sm text-muted">{{ t("live_session.room.no_notes") }}</p>
        </div>

        <div class="flex justify-center">
          <NuxtLink
            :to="localePath('/dashboard/sessions-live')"
            class="flex items-center gap-1.5 rounded px-1 text-sm font-medium text-primary hover:underline"
          >
            <i class="pi pi-arrow-left text-xs" />
            {{ t("live_session.room.back") }}
          </NuxtLink>
        </div>
      </div>

      <!-- ══ Erreur ══ -->
      <div
        v-else-if="connectionStatus === 'error'"
        class="rounded-card border border-red-500/30 bg-red-500/5 px-6 py-10 text-center"
      >
        <i class="pi pi-exclamation-triangle mb-2 block text-2xl text-red-500" />
        <p class="text-sm text-red-600">{{ live.errorMessage.value }}</p>
      </div>

      <!-- Sujet : visible uniquement pendant la préparation. Bloc indépendant de
           la chaîne v-if ci-dessus (ne jamais l'imbriquer au milieu) -->
      <div v-if="connectionStatus === 'preparing' && subjectContent" class="mt-6 space-y-3">
        <p class="px-1 text-xs font-bold uppercase tracking-widest text-faint">
          {{ t("live_session.room.subject_to_prepare") }}
        </p>
        <LiveSubjectPanel :content="subjectContent" variant="cards" />
      </div>
    </template>

    <!-- ── Introuvable ── -->
    <div v-else class="py-20 text-center">
      <i class="pi pi-inbox mb-3 block text-3xl text-faint" />
      <p class="text-sm text-muted">{{ t("live_session.room.not_found") }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useLiveRoom } from "~/composables/useLiveRoom";
import LiveVideoStage from "~/components/live/LiveVideoStage.vue";
import LiveControls from "~/components/live/LiveControls.vue";
import LiveSideTabs from "~/components/live/LiveSideTabs.vue";
import LiveChatPanel from "~/components/live/LiveChatPanel.vue";
import LiveParticipantsPanel from "~/components/live/LiveParticipantsPanel.vue";
import LiveStatusPanel from "~/components/live/LiveStatusPanel.vue";
import LiveSubjectPanel from "~/components/live/LiveSubjectPanel.vue";
import LivePrepPanel from "~/components/live/LivePrepPanel.vue";
import type { LiveSessionResponse, SubjectContentResponse } from "#shared/api";
import type { LiveSideTabItem } from "#shared/liveSessionWebSocketTypes";

definePageMeta({ layout: "dashboard" });

const { t, locale } = useI18n();
const localePath = useLocalePath();
const route = useRoute();
const liveSessionId = route.params.id as string;

const liveSessionStore = useLiveSessionStore();

const loadingSession = ref(true);
const session = ref<LiveSessionResponse | null>(null);
const subjectContent = ref<SubjectContentResponse | null>(null);

const {
  live,
  micEnabled,
  cameraEnabled,
  toggleMic,
  toggleCamera,
  remoteParticipants,
  connectedStudents,
  readyCount,
  elapsedTime,
  prepTimeLeft,
  activeSideTab,
  unreadChatCount,
} = useLiveRoom({ liveSessionId, role: "student" });

const connectionStatus = computed(() => live.status.value);

// Main levée : cosmétique, aucun signal envoyé
const handRaised = ref(false);

const sideTabs = computed<LiveSideTabItem[]>(() => [
  { key: "chat", icon: "pi-comments", label: t("live_room.tabs.chat"), badge: unreadChatCount.value },
  { key: "people", icon: "pi-users", label: t("live_room.tabs.people") },
  { key: "status", icon: "pi-shield", label: t("live_room.tabs.status") },
]);

function formatDate(d: string) {
  return new Date(d).toLocaleDateString(locale.value, {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// Une fois « ended », recharger la session : les notes peuvent arriver après la fin.
watch(connectionStatus, async (status) => {
  if (status !== "ended") return;
  const result = await liveSessionStore.getSession(liveSessionId);
  if (result.success && result.session) session.value = result.session;
});

onMounted(async () => {
  const result = await liveSessionStore.getSession(liveSessionId);
  if (result.success && result.session) session.value = result.session;

  const contentResult = await liveSessionStore.getSubjectContent(liveSessionId);
  if (contentResult.success) subjectContent.value = contentResult.content;

  loadingSession.value = false;
  live.connect();
});
</script>