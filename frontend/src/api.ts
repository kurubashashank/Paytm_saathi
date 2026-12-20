import type {
  AlertItem,
  AnalyticsSummary,
  AssistantResponse,
  DemoUser,
  GigOverview,
  Grievance,
  InsuranceResponse,
  Transaction,
  WorkerProfileData,
} from "./types";

const API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const API_BASE = API_ORIGIN ? `${API_ORIGIN}/api/v1` : "/api/v1";
const TOKEN_KEY = "saathi_session_token";

export interface AuthUser {
  user_id: string;
  display_name: string;
  role: "PERSON" | "GIG_WORKER";
  mobile_masked: string | null;
  email: string | null;
  preferred_language: string;
  worker_category: string;
  pin_immutable: boolean;
}

export interface AuthSession {
  token: string;
  user: AuthUser;
  email_notification?: { sent: boolean; reason?: string; to?: string };
}

export function getSavedToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function saveToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function req<T>(
  path: string,
  userId: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getSavedToken();
  const headers: Record<string, string> = {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers as Record<string, string>),
  };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail =
      res.status === 503
        ? "Service is temporarily unavailable. Please try again shortly."
        : res.status === 401
        ? "Your session has expired. Please sign in again."
        : `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) detail = String(err.detail);
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  authSendOtp: (payload: { role: "PERSON" | "GIG_WORKER"; email: string }) =>
    req<{ sent: boolean; email: string; expires_in_minutes: number; message: string }>("/auth/send-otp", "anon", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  authRegister: (payload: {
    role: "PERSON" | "GIG_WORKER";
    display_name: string;
    mobile_number: string;
    email: string;
    safety_pin: string;
    otp_code: string;
    preferred_language: string;
    worker_category: string;
    pin_acknowledged_permanent: boolean;
  }) =>
    req<AuthSession>("/auth/register", "anon", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  authLogin: (payload: {
    role: "PERSON" | "GIG_WORKER";
    mobile_number: string;
    email: string;
    safety_pin: string;
    otp_code: string;
  }) =>
    req<AuthSession>("/auth/login", "anon", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  authMe: () => req<AuthUser>("/auth/me", "anon"),

  getDemoUsers: () =>
    req<{ users: DemoUser[] }>("/demo/users", "WK0001"),

  getDailyAnalytics: (userId: string) =>
    req<AnalyticsSummary>("/analytics/daily", userId),

  getWeeklyAnalytics: (userId: string) =>
    req<AnalyticsSummary>("/analytics/weekly", userId),

  getMonthlyAnalytics: (userId: string) =>
    req<AnalyticsSummary>("/analytics/monthly", userId),

  getGigOverview: (userId: string) =>
    req<GigOverview>("/analytics/gig-overview", userId),

  getInsuranceRecommendations: (
    userId: string,
    params: { monthly_savings?: number; age?: number; has_dependents?: boolean } = {}
  ) => {
    const qs = new URLSearchParams();
    if (params.monthly_savings !== undefined && !Number.isNaN(params.monthly_savings)) {
      qs.set("monthly_savings", String(params.monthly_savings));
    }
    if (params.age !== undefined && !Number.isNaN(params.age)) {
      qs.set("age", String(params.age));
    }
    if (params.has_dependents !== undefined) {
      qs.set("has_dependents", String(params.has_dependents));
    }
    const query = qs.toString();
    return req<InsuranceResponse>(
      `/insurance/recommendations${query ? `?${query}` : ""}`,
      userId
    );
  },

  reAnalyzeRisk: (userId: string) =>
    req<{ user_id: string; evaluated_count: number }>("/risk/analyze", userId, {
      method: "POST",
      body: JSON.stringify({ re_evaluate_all_for_user: true }),
    }),

  getWorkerProfile: (userId: string) =>
    req<WorkerProfileData>("/worker/profile", userId),

  updateWorkerProfile: (userId: string, payload: Record<string, unknown>) =>
    req<WorkerProfileData>("/worker/profile", userId, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  getTransactions: (userId: string, params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return req<{ items: Transaction[]; total: number; page: number; page_size: number; data_notice: string }>(
      `/transactions?${qs.toString()}`,
      userId
    );
  },

  getTransaction: (userId: string, id: string) =>
    req<Transaction>(`/transactions/${id}`, userId),

  getTransactionRisk: (userId: string, id: string) =>
    req<{
      transaction_id: string;
      risk_score: number;
      risk_level: string;
      anomaly_detected: boolean;
      fraud_suspicion: boolean;
      is_confirmed_fraud: boolean;
      risk_reasons: { code: string; label: string; points: number; detail: string }[];
      explanation: string;
      recommended_action: string;
      features: Record<string, unknown>;
      detection_method: string;
      model_version: string;
      disclaimer: string;
    }>(`/risk/transactions/${id}`, userId),

  getAlerts: (userId: string, status?: string) =>
    req<AlertItem[]>(`/alerts${status ? `?status=${status}` : ""}`, userId),

  acknowledgeAlert: (userId: string, alertId: string, status: string, userNote?: string) =>
    req<AlertItem>(`/alerts/${alertId}/acknowledge`, userId, {
      method: "POST",
      body: JSON.stringify({ status, user_note: userNote }),
    }),

  askAssistant: (userId: string, message: string, language: string, sessionId?: string) =>
    req<AssistantResponse>("/assistant/query", userId, {
      method: "POST",
      body: JSON.stringify({ message, language, session_id: sessionId }),
    }),

  getAssistantHistory: (userId: string) =>
    req<{
      sessions: {
        session_id: string;
        language: string;
        messages: { id: number; role: "user" | "assistant"; content: string; language: string; intent: string | null; sources: { type: string; id: string; verification_level?: string }[] }[];
      }[];
    }>("/assistant/history", userId),

  getLanguages: (userId: string) =>
    req<{
      languages: { code: string; name: string; native_name: string }[];
      voice: {
        sarvam_configured: boolean;
        groq_configured: boolean;
        groq_model: string | null;
        provider: string;
        stt_model: string;
        tts_model: string;
        tts_speaker: string;
        message: string;
      };
    }>("/languages", userId),

  transcribeAudio: (userId: string, blob: Blob, language: string) => {
    const fd = new FormData();
    fd.append("file", blob, "recording.webm");
    fd.append("language", language);
    fd.append("mode", "codemix");
    return req<{
      success: boolean;
      configured: boolean;
      transcript: string | null;
      language_code: string;
      provider: string;
      message?: string;
    }>("/language/transcribe", userId, { method: "POST", body: fd });
  },

  speakText: (userId: string, text: string, language: string) =>
    req<{
      success: boolean;
      configured: boolean;
      audio_base64?: string | null;
      mime_type?: string;
      provider?: string;
      model?: string;
      speaker?: string;
      message?: string;
    }>("/language/speak", userId, {
      method: "POST",
      body: JSON.stringify({ text, language }),
    }),

  getGrievances: (userId: string) =>
    req<Grievance[]>("/grievances", userId),

  createGrievance: (
    userId: string,
    payload: { transaction_id?: string | null; category: string; user_statement: string; evidence_notes?: string[] }
  ) =>
    req<Grievance>("/grievances", userId, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateGrievance: (userId: string, caseId: string, status: string, note?: string) =>
    req<Grievance>(`/grievances/${caseId}/update`, userId, {
      method: "POST",
      body: JSON.stringify({ status, note }),
    }),

  uploadCsv: (userId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ accepted_rows: number; rejected_rows: number; errors: string[]; verification_level: string }>(
      "/uploads/statement",
      userId,
      { method: "POST", body: fd }
    );
  },

  uploadScreenshot: (userId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ filename: string; ocr_status: string; extracted_text: string | null; proof_of_settlement: boolean; message: string }>(
      "/uploads/screenshot",
      userId,
      { method: "POST", body: fd }
    );
  },

  simulateIncoming: (userId: string, amount = 4500) =>
    req<{ simulated: boolean; notice: string; transaction: Transaction; risk: { risk_score: number; risk_level: string } }>(
      "/demo/simulate-incoming",
      userId,
      {
        method: "POST",
        body: JSON.stringify({
          scenario: "UNUSUAL_DEBIT_4500",
          amount,
          recipient_id: `SIM_UNK_LIVE_${Math.floor(100 + Math.random() * 899)}`,
          note: "Simulated incoming unusual debit (hackathon demo stream)",
        }),
      }
    ),

  resetDemo: (userId: string) =>
    req<{ reset: boolean }>("/demo/reset", userId, { method: "POST" }),

  getPreferences: (userId: string) =>
    req<{
      user_id: string;
      display_name: string;
      preferred_language: string;
      alerts_enabled: boolean;
      voice_enabled: boolean;
      consent_csv_upload: boolean;
      consent_screenshot_ocr: boolean;
    }>("/demo/preferences", userId),

  updatePreferences: (userId: string, prefs: Record<string, unknown>) =>
    req<{ updated: boolean }>("/demo/preferences", userId, {
      method: "POST",
      body: JSON.stringify(prefs),
    }),

  getAuditLogs: (userId: string) =>
    req<{ logs: { id: number; actor_type: string; action: string; entity_type: string; entity_id: string; created_at: string }[] }>(
      "/demo/audit-logs",
      userId
    ),
};
