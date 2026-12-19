export interface User {
  id: string;
  email: string;
  display_name: string;
  is_demo: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  user: User;
  default_workspace_id: string | null;
}

export interface Workspace {
  id: string;
  name: string;
  mode: "personal" | "team";
  year: number;
  is_demo: boolean;
  created_at: string;
  gemini_configured: boolean;
  primary_model: string;
  evidence_count: number;
  private_count: number;
  insight_count: number;
  cache_entries: number;
}

export interface Evidence {
  id: string;
  workspace_id: string;
  source_name: string;
  source_type: string;
  date: string;
  month: string;
  text: string;
  numeric_value: number | null;
  unit: string | null;
  category: string | null;
  tags: string[];
  is_private: boolean;
}

export interface CsvColumnMapping {
  date_col: string | null;
  text_col: string | null;
  numeric_col: string | null;
  category_col: string | null;
  private_col: string | null;
  source_type: "journal" | "calendar" | "expense" | "project" | "retro" | "note";
  unit: string | null;
  confidence: "high" | "medium" | "thin";
  reasoning: string;
  mode: "gemini" | "heuristic";
}

export interface CsvPreview {
  filename: string;
  headers: string[];
  sample_rows: Record<string, string>[];
  total_rows_estimate: number;
  mapping: CsvColumnMapping;
}

export interface InsightSnapshot {
  title: string;
  claim: string;
  why: string;
  confidence: "high" | "medium" | "thin";
  thin_evidence_reason: string | null;
}

export interface Insight {
  id: string;
  workspace_id: string;
  kind: "pattern" | "turning_point" | "blind_spot";
  title: string;
  claim: string;
  why: string;
  evidence_ids: string[];
  confidence: "high" | "medium" | "thin";
  thin_evidence_reason: string | null;
  months_affected: string[];
  status: "active" | "updated" | "dismissed";
  user_override: string | null;
  previous_snapshot: InsightSnapshot | null;
  updated_at: string;
}

export interface ChallengeResponse {
  insight: Insight;
  before: InsightSnapshot;
  after: InsightSnapshot;
  flagged_plan_item_ids: string[];
  flagged_plan_count: number;
  mode: "gemini" | "heuristic";
}

export interface MonthlyStat {
  month: string;
  month_label: string;
  total_items: number;
  journal_count: number;
  calendar_hours: number;
  expense_total: number;
  project_count: number;
  drain_mentions: number;
  energy_mentions: number;
  net_energy: number;
  is_gap: boolean;
  gap_reason: string | null;
}

export interface CategoryBreakdownItem {
  category: string;
  count: number;
  amount: number;
  hours: number;
}

export interface AnalysisResponse {
  insights: Insight[];
  monthly_stats: MonthlyStat[];
  category_breakdown: CategoryBreakdownItem[];
  data_gaps: string[];
  mode: "gemini" | "heuristic";
  generated_at: string;
  cached: boolean;
  evidence_hash: string;
  model_used: string;
  latency_ms: number;
  metadata: Record<string, unknown>;
}

export interface AskResponse {
  answer: string;
  evidence_ids: string[];
  confidence: "high" | "medium" | "thin";
  caveat: string | null;
  mode: "gemini" | "heuristic";
  model_used: string;
  latency_ms: number;
}

export interface PlanItem {
  id: string;
  kind: "commitment" | "stop_doing" | "experiment";
  title: string;
  action: string;
  why_from_this_year: string;
  first_step: string;
  risk_to_watch: string;
  linked_insight_ids: string[];
  cadence: string;
  needs_review: boolean;
  flagged_reason: string | null;
}

export interface PlanResponse {
  summary: string;
  items: PlanItem[];
  mode: "gemini" | "heuristic";
  cached: boolean;
  model_used: string;
  latency_ms: number;
}

export interface StorySlide {
  slide_number: number;
  kicker: string;
  headline: string;
  body: string;
  stat_label: string | null;
  stat_value: string | null;
  theme: "ink" | "ember" | "sage" | "slate" | "sand";
}

export interface PrivacyAuditItem {
  source_name: string;
  date: string;
  category: string | null;
  reason: string;
}

export interface PrivacyAuditReport {
  total_evidence_scanned: number;
  public_evidence_used: number;
  excluded_private_evidence: number;
  excluded_private_insights: number;
  excluded_sources: PrivacyAuditItem[];
  leak_scan_status: "clean" | "warning";
  leak_warnings: string[];
  llm_storage_policy: string;
}

export interface StoryResponse {
  title: string;
  subtitle: string;
  slides: StorySlide[];
  excluded_private_evidence: number;
  excluded_private_insights: number;
  leak_warnings: string[];
  audit: PrivacyAuditReport;
  html_export: string;
  markdown_export: string;
  mode: "gemini" | "heuristic";
  cached: boolean;
  model_used: string;
  latency_ms: number;
}

export interface AnalysisProgressEvent {
  stage: string;
  label: string;
  pct: number;
}

const TOKEN_STORAGE_KEY = "yearlens_token_v2";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage quota issues
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      // Fallback to status text
    }
    const err = new Error(detail) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  // Auth
  startDemo: () => request<AuthResponse>("/api/auth/demo", { method: "POST" }),
  register: (email: string, password: string, display_name: string) =>
    request<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, display_name }),
    }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/api/auth/me"),

  // Workspaces
  listWorkspaces: () => request<Workspace[]>("/api/workspaces"),
  createWorkspace: (name: string, mode: "personal" | "team", year = 2026) =>
    request<Workspace>("/api/workspaces", {
      method: "POST",
      body: JSON.stringify({ name, mode, year }),
    }),
  seedDemo: (wsId: string, mode: "personal" | "team") =>
    request<Workspace>(`/api/workspaces/${wsId}/seed-demo?mode=${mode}`, {
      method: "POST",
    }),

  // Evidence & Auto-Schema Mapper
  listEvidence: (wsId: string) => request<Evidence[]>(`/api/workspaces/${wsId}/evidence`),
  previewCsv: (wsId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<CsvPreview>(`/api/workspaces/${wsId}/sources/preview-csv`, {
      method: "POST",
      body: fd,
    });
  },
  uploadFile: (wsId: string, file: File, mapping?: CsvColumnMapping) => {
    const fd = new FormData();
    fd.append("file", file);
    if (mapping) {
      fd.append("mapping_json", JSON.stringify(mapping));
    }
    return request<Evidence[]>(`/api/workspaces/${wsId}/sources/upload`, {
      method: "POST",
      body: fd,
    });
  },
  addNote: (
    wsId: string,
    payload: {
      source_name: string;
      source_type: "journal" | "project" | "retro" | "note";
      date?: string;
      text: string;
      is_private: boolean;
    }
  ) =>
    request<Evidence[]>(`/api/workspaces/${wsId}/sources/note`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  patchEvidence: (wsId: string, evId: string, patch: { is_private?: boolean; tags?: string[] }) =>
    request<Evidence>(`/api/workspaces/${wsId}/evidence/${evId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  deleteEvidence: (wsId: string, evId: string) =>
    request<{ deleted: boolean }>(`/api/workspaces/${wsId}/evidence/${evId}`, {
      method: "DELETE",
    }),

  // Analysis
  getAnalysis: (wsId: string) => request<AnalysisResponse>(`/api/workspaces/${wsId}/analysis`),
  runAnalysisStream: async (
    wsId: string,
    force: boolean,
    onProgress: (ev: AnalysisProgressEvent) => void
  ): Promise<AnalysisResponse> => {
    const token = getStoredToken();
    const res = await fetch(`/api/workspaces/${wsId}/analyze/stream?force=${force ? "true" : "false"}`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok || !res.body) {
      throw new Error(`Analysis stream failed (${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalPayload: AnalysisResponse | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";

      for (const block of blocks) {
        const lines = block.split("\n");
        let eventName = "message";
        let dataLine = "";
        for (const line of lines) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLine += line.slice(5).trim();
        }
        if (!dataLine) continue;
        const parsed = JSON.parse(dataLine);
        if (eventName === "step") {
          onProgress(parsed as AnalysisProgressEvent);
        } else if (eventName === "complete") {
          finalPayload = parsed as AnalysisResponse;
        }
      }
    }
    if (!finalPayload) {
      throw new Error("Analysis stream ended without a final payload.");
    }
    return finalPayload;
  },

  // Challenge -> Diff -> Plan Cascade
  challengeInsight: (
    wsId: string,
    insId: string,
    action: "reframe" | "add_context" | "downgrade" | "dismiss",
    feedback: string
  ) =>
    request<ChallengeResponse>(`/api/workspaces/${wsId}/insights/${insId}/challenge`, {
      method: "POST",
      body: JSON.stringify({ action, feedback }),
    }),

  // Ask
  ask: (wsId: string, question: string) =>
    request<AskResponse>(`/api/workspaces/${wsId}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  // Plan
  getPlan: (wsId: string) => request<PlanResponse | null>(`/api/workspaces/${wsId}/plan`),
  generatePlan: (wsId: string, force = false) =>
    request<PlanResponse>(`/api/workspaces/${wsId}/plan?force=${force ? "true" : "false"}`, {
      method: "POST",
    }),

  // Story
  generateStory: (wsId: string, force = false) =>
    request<StoryResponse>(`/api/workspaces/${wsId}/story?force=${force ? "true" : "false"}`, {
      method: "POST",
    }),
};
