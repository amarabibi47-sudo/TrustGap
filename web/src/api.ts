// Talks to the TrustGap API. Same origin: the API serves this app at /app.

export type RiskLevel = "high" | "medium" | "low";
export type Decision = "quarantine" | "safe" | "escalate";

export interface ScanSummary {
  id: number;
  created_at: string;
  sender_email: string;
  subject: string;
  risk_score: number;
  risk_level: RiskLevel;
  decision: Decision | null;
}

export interface Lookalike {
  observed_domain: string;
  trusted_domain: string;
  similarity_score: number;
  edit_distance: number;
  homoglyph_match: boolean;
  tld_swap: boolean;
  reason: string;
}

export interface ScanDetail extends ScanSummary {
  decided_at: string | null;
  filename: string;
  sender_name: string;
  sender_domain: string;
  authentication: { spf?: string; dkim?: string; dmarc?: string };
  known_sender: boolean;
  sender_message_count: number;
  domain_is_trusted: boolean;
  lookalike: Lookalike | null;
  domain_age_days: number | null;
  behaviour: Record<string, unknown>;
  signals: string[];
  writing_style?: { status?: string; anomaly?: boolean | null };
  llama_intent?: { provider?: string; intent?: Record<string, boolean> };
  source?: { provider: string; mailbox: string };
  risk: {
    score: number;
    level: RiskLevel;
    method: string;
    contributions: { label: string; points: number }[];
  };
}

export interface BaselineOutcome {
  received: number;
  added: number;
  duplicates: number;
  failed: { filename: string; error: string }[];
  contacts: number;
  trusted_domains: string[];
}

export interface MailboxView {
  id: number;
  provider: string;
  email_address: string;
  status: "connected" | "reconnect_needed" | string;
  last_error: string | null;
  connected_at: string;
  last_sync_at: string | null;
  baseline_messages: number;
  scanned_messages: number;
}

export interface MailboxBaselineOutcome extends BaselineOutcome {
  messages_found: number;
  already_used: number;
  processed: number;
  remaining: number;
}

export interface MailboxScanOutcome {
  messages_found: number;
  already_seen: number;
  scanned: number;
  high: number;
  medium: number;
  low: number;
  failed: { message: string; error: string }[];
}

export interface LookalikeInsight {
  observed_domain: string;
  trusted_domain: string;
  similarity: number | null;
  edit_distance: number | null;
  homoglyph: boolean;
  tld_swap: boolean;
  emails: number;
  highest_score: number;
  highest_level: RiskLevel;
  last_seen: string;
  last_scan_id: number;
}

export type ThreatLevel = RiskLevel | "clear";

export interface Insights {
  totals: {
    scanned: number;
    high: number;
    medium: number;
    low: number;
    needs_decision: number;
    quarantined: number;
    marked_safe: number;
    escalated: number;
  };
  threat: { level: ThreatLevel; score: number; open_high: number; open_medium: number; focus: ScanDetail | null };
  lookalikes: LookalikeInsight[];
  authentication: {
    spf: AuthCounts;
    dkim: AuthCounts;
    dmarc: AuthCounts;
    all_pass: number;
    all_pass_but_risky: number;
  };
  intent: Record<"payment_redirection" | "credential_request" | "urgency" | "impersonation", number>;
  intent_provider: string;
  llama_enabled: boolean;
  behaviour: Record<string, number>;
  writing_style: {
    compared: number;
    anomalies: number;
    no_history: number;
    too_short: number;
    senders: { sender: string; emails: number; last_scan_id: number }[];
  };
  domain_age: {
    enabled: boolean;
    checked: number;
    young_limit_days: number;
    young: { domain: string; days: number; last_scan_id: number }[];
  };
  timeline: { date: string; high: number; medium: number; low: number }[];
  baseline: { contacts: number; messages: number; trusted_domains: string[] };
}

export interface AuthCounts {
  pass: number;
  fail: number;
  none: number;
}

export interface AssistantReply {
  answer: string;
  source: "llama" | "rules";
  model: string | null;
  scan_id: number | null;
  llama_enabled: boolean;
}

export interface AuditEntry {
  at: string;
  user: string | null;
  action: string;
  target: string | null;
  details: Record<string, unknown> | null;
}

export interface Me {
  email: string;
  role: string;
  organization: { id: string; name: string };
}

const TOKEN_KEY = "trustgap.token";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be blocked; the session then lasts until the tab reloads.
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) message = body.detail[0].msg;
    } catch {
      // Keep the generic message.
    }
    throw new ApiError(response.status, message);
  }
  return response.json() as Promise<T>;
}

export async function login(email: string, password: string) {
  const form = new URLSearchParams({ username: email, password });
  const body = await request<{ access_token: string }>("/api/v1/auth/login", {
    method: "POST",
    body: form,
  });
  setToken(body.access_token);
}

export async function register(organizationName: string, email: string, password: string) {
  const body = await request<{ access_token: string }>("/api/v1/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ organization_name: organizationName, email, password }),
  });
  setToken(body.access_token);
}

export const me = () => request<Me>("/api/v1/me");
export const listScans = (limit = 200) => request<ScanSummary[]>(`/api/v1/scans?limit=${limit}`);
export const getInsights = () => request<Insights>("/api/v1/insights");

export function askAssistant(question: string, scanId: number | null) {
  return request<AssistantReply>("/api/v1/assistant", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, scan_id: scanId }),
  });
}
export const getScan = (id: number) => request<ScanDetail>(`/api/v1/scans/${id}`);
export const auditLog = () => request<AuditEntry[]>("/api/v1/audit?limit=200");

export function decide(id: number, decision: Decision) {
  return request<{ id: number; decision: Decision }>(`/api/v1/scans/${id}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision }),
  });
}

export function scanEmail(file: File) {
  const form = new FormData();
  form.append("file", file);
  return request<ScanDetail>("/api/v1/scans", { method: "POST", body: form });
}

export function uploadBaseline(files: File[]) {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  return request<BaselineOutcome>("/api/v1/baseline", { method: "POST", body: form });
}

export const listMailboxes = () => request<MailboxView[]>("/api/v1/mailboxes");
export const gmailConnectUrl = () => request<{ url: string }>("/api/v1/integrations/gmail/connect");
export const learnFromMailbox = (id: number, days = 60, batch = 40) =>
  request<MailboxBaselineOutcome>(`/api/v1/mailboxes/${id}/baseline?days=${days}&batch=${batch}`, { method: "POST" });
export const checkMailbox = (id: number, days = 7) =>
  request<MailboxScanOutcome>(`/api/v1/mailboxes/${id}/scan?days=${days}`, { method: "POST" });
export const removeMailbox = (id: number) =>
  request<{ id: number; removed: boolean }>(`/api/v1/mailboxes/${id}`, { method: "DELETE" });
