import type { Decision, RiskLevel, ScanDetail } from "./api";

// SQLite returns times without a zone; they are UTC.
export function parseTime(value: string): Date {
  const hasZone = /[zZ]|[+-]\d\d:?\d\d$/.test(value);
  return new Date(hasZone ? value : `${value}Z`);
}

export function shortTime(value: string): string {
  const date = parseTime(value);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  return date.toLocaleDateString([], { day: "numeric", month: "short" });
}

export function fullTime(value: string): string {
  return parseTime(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

export const RISK_LABEL: Record<RiskLevel, string> = {
  high: "High risk",
  medium: "Medium risk",
  low: "Low risk",
};

export const DECISION_LABEL: Record<Decision, string> = {
  quarantine: "Quarantined",
  safe: "Marked safe",
  escalate: "Escalated",
};

const INTENT_LABEL: Record<string, string> = {
  payment_redirection: "Payment redirection",
  credential_request: "Credential request",
  urgency: "Urgency",
  impersonation: "Impersonation",
};

export function intents(scan: ScanDetail): string[] {
  const found = scan.llama_intent?.intent ?? {};
  return Object.keys(INTENT_LABEL).filter((key) => found[key]).map((key) => INTENT_LABEL[key]);
}

export function category(scan: ScanDetail): string {
  const first = intents(scan)[0];
  if (first) return first;
  if (scan.lookalike) return "Lookalike sender";
  return scan.risk.level === "low" ? "Normal email" : "Unusual sender";
}

export const STYLE_LABEL: Record<string, string> = {
  analyzed: "Compared with sender history",
  insufficient_history: "Not enough history yet",
  no_profile: "No history for this sender",
  message_too_short: "Email too short to compare",
  unavailable: "Not checked",
};
