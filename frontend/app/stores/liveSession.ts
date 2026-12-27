// store/liveSession.ts
import { defineStore } from "pinia";
import { LiveSessionService, OpenAPI } from "#shared/api";
import type {
  LiveSessionResponse,
  CreateLiveSessionRequest,
  CreateGroupLiveSessionRequest,
  SubmitNotesRequest,
} from "#shared/api";

// Doit rester aligné avec MAX_GROUP_SIZE dans app/modules/live_session/schemas.py
export const MAX_LIVE_GROUP_SIZE = 4;

interface LiveSessionState {
  launched: LiveSessionResponse[];
  mine: LiveSessionResponse[];
  loading: boolean;
  error: string | null;
}

export const useLiveSessionStore = defineStore("liveSession", {
  state: (): LiveSessionState => ({
    launched: [],
    mine: [],
    loading: false,
    error: null,
  }),

  actions: {
    _ensureApiConfig() {
      const config = useRuntimeConfig();
      OpenAPI.BASE = config.public.apiBaseUrl || "http://localhost:8001";
      const tokenCookie = useCookie("access_token");
      OpenAPI.TOKEN = tokenCookie.value ?? undefined;
      return tokenCookie.value ?? undefined;
    },

    // ── Commun (candidat ou examinateur) ──

    async getSession(liveSessionId: string): Promise<{
      success: boolean;
      session?: LiveSessionResponse;
      error?: string;
    }> {
      const accessToken = this._ensureApiConfig();
      try {
        const session =
          await LiveSessionService.getLiveSessionApiV1LiveSessionLiveSessionIdGet(
            liveSessionId,
            accessToken,
          );
        return { success: true, session };
      } catch (error: any) {
        return {
          success: false,
          error: error.body?.detail || "Erreur chargement de la session",
        };
      }
    },

    async getSubjectContent(liveSessionId: string): Promise<{
      success: boolean;
      content?: any;
      error?: string;
    }> {
      const accessToken = this._ensureApiConfig();
      try {
        const content =
          await LiveSessionService.getLiveSessionSubjectApiV1LiveSessionLiveSessionIdSubjectGet(
            liveSessionId,
            accessToken,
          );
        return { success: true, content };
      } catch (error: any) {
        return {
          success: false,
          error: error.body?.detail || "Erreur chargement du sujet",
        };
      }
    },

    // ── Examinateur ────────────────────────

    async createSession(data: CreateLiveSessionRequest): Promise<{
      success: boolean;
      session?: LiveSessionResponse;
      error?: string;
    }> {
      const accessToken = this._ensureApiConfig();
      this.loading = true;
      this.error = null;
      try {
        const session =
          await LiveSessionService.createLiveSessionApiV1LiveSessionPost(
            data,
            accessToken,
          );
        this.launched.unshift(session);
        return { success: true, session };
      } catch (error: any) {
        this.error = error.body?.detail || "Erreur lors du lancement de la session";
        return { success: false, error: this.error ?? undefined };
      } finally {
        this.loading = false;
      }
    },

    /** Live de groupe : une session par candidat, même group_id. */
    async createGroupSession(data: CreateGroupLiveSessionRequest): Promise<{
      success: boolean;
      sessions?: LiveSessionResponse[];
      error?: string;
    }> {
      const accessToken = this._ensureApiConfig();
      this.loading = true;
      this.error = null;
      try {
        const response =
          await LiveSessionService.createGroupLiveSessionApiV1LiveSessionGroupPost(
            data,
            accessToken,
          );
        this.launched.unshift(...response.items);
        return { success: true, sessions: response.items };
      } catch (error: any) {
        this.error = error.body?.detail || "Erreur lors du lancement de la session de groupe";
        return { success: false, error: this.error ?? undefined };
      } finally {
        this.loading = false;
      }
    },

    /** Toutes les sessions du groupe (une par candidat). Solo : [session]. */
    async getGroup(liveSessionId: string): Promise<{
      success: boolean;
      sessions?: LiveSessionResponse[];
      error?: string;
    }> {
      const accessToken = this._ensureApiConfig();
      try {
        const response =
          await LiveSessionService.getLiveSessionGroupApiV1LiveSessionLiveSessionIdGroupGet(
            liveSessionId,
            accessToken,
          );
        return { success: true, sessions: response.items };
      } catch (error: any) {
        return {
          success: false,
          error: error.body?.detail || "Erreur chargement du groupe",
        };
      }
    },

    async submitNotes(
      liveSessionId: string,
      data: SubmitNotesRequest,
    ): Promise<{ success: boolean; session?: LiveSessionResponse; error?: string }> {
      const accessToken = this._ensureApiConfig();
      try {
        const session =
          await LiveSessionService.submitExaminerNotesApiV1LiveSessionLiveSessionIdNotesPatch(
            liveSessionId,
            data,
            accessToken,
          );
        const index = this.launched.findIndex((s) => s.id === liveSessionId);
        if (index !== -1) this.launched[index] = session;
        return { success: true, session };
      } catch (error: any) {
        return {
          success: false,
          error: error.body?.detail || "Erreur lors de l'envoi des notes",
        };
      }
    },

    async fetchLaunched(): Promise<{ success: boolean; error?: string }> {
      const accessToken = this._ensureApiConfig();
      this.loading = true;
      this.error = null;
      try {
        const response =
          await LiveSessionService.getLaunchedLiveSessionsApiV1LiveSessionLaunchedGet(
            20,
            0,
            accessToken,
          );
        this.launched = response.items;
        return { success: true };
      } catch (error: any) {
        this.error = error.body?.detail || "Erreur chargement des sessions";
        return { success: false, error: this.error ?? undefined };
      } finally {
        this.loading = false;
      }
    },

    // ── Étudiant ───────────────────────────

    async fetchMine(): Promise<{ success: boolean; error?: string }> {
      const accessToken = this._ensureApiConfig();
      this.loading = true;
      this.error = null;
      try {
        const response =
          await LiveSessionService.getMyLiveSessionsApiV1LiveSessionMineGet(
            20,
            0,
            accessToken,
          );
        this.mine = response.items;
        return { success: true };
      } catch (error: any) {
        this.error = error.body?.detail || "Erreur chargement des sessions";
        return { success: false, error: this.error ?? undefined };
      } finally {
        this.loading = false;
      }
    },

    clearError() {
      this.error = null;
    },
  },
});