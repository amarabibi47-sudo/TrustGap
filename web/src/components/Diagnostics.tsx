import type { ScanDetail } from "../api";
import { intents } from "../format";
import { diffDomain } from "../lookalike";
import { Icon } from "./Icon";

export function authState(value?: string): "pass" | "fail" | "none" {
  const v = (value ?? "").toLowerCase();
  if (v === "pass") return "pass";
  if (["fail", "softfail", "hardfail", "permerror", "temperror"].includes(v)) return "fail";
  return "none";
}

export function allAuthPass(scan: ScanDetail) {
  const auth = scan.authentication ?? {};
  return [auth.spf, auth.dkim, auth.dmarc].every((value) => authState(value) === "pass");
}

// The spoofed domain with the changed characters marked, next to the real one.
export function DomainDiff({ observed, trusted }: { observed: string; trusted: string }) {
  const diff = diffDomain(observed, trusted);
  return (
    <span className="mono">
      {diff.before}
      {diff.removed ? <span className="caret" title="Characters removed here">^</span> : <span className="mark">{diff.changed}</span>}
      {diff.after}
    </span>
  );
}

export function LookalikePill({ scan }: { scan: ScanDetail }) {
  if (!scan.lookalike) return null;
  const domain = scan.sender_email.slice(scan.sender_email.lastIndexOf("@") + 1);
  return (
    <div className="pill pill-high lookalike-pill">
      <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <Icon name="alert" size={16} className="risk-high" />
        <strong>Lookalike domain detected</strong>
      </span>
      <span className="lookalike-row">
        <DomainDiff observed={domain} trusted={scan.lookalike.trusted_domain} />
        <span className="vs">imitates your contact</span>
        <span className="real">{scan.lookalike.trusted_domain}</span>
      </span>
    </div>
  );
}

export function AuthPills({ scan }: { scan: ScanDetail }) {
  const auth = scan.authentication ?? {};
  return (
    <>
      {(["spf", "dkim", "dmarc"] as const).map((name) => {
        const state = authState(auth[name]);
        return (
          <span key={name} className={`pill pill-${state}`}>
            {state === "pass" && <Icon name="check" size={14} />}
            {name.toUpperCase()} {state === "none" ? "NONE" : state.toUpperCase()}
          </span>
        );
      })}
    </>
  );
}

// Everything the engine found, as pills. Used on the threat center and alert detail.
export function Diagnostics({ scan, align = "center" }: { scan: ScanDetail; align?: "center" | "left" }) {
  const found = intents(scan);
  const behaviour = scan.behaviour ?? {};
  return (
    <div className={`diag${align === "left" ? " left" : ""}`}>
      <LookalikePill scan={scan} />
      <AuthPills scan={scan} />
      {behaviour.reply_to_mismatch === true && <span className="pill pill-medium">Replies go to a different domain</span>}
      {found.map((label) => (
        <span key={label} className="pill pill-medium">{label}</span>
      ))}
      {behaviour.first_time_sender === true && <span className="pill">First message from this address</span>}
      {scan.domain_age_days != null && (
        <span className={`pill${scan.domain_age_days <= 30 ? " pill-high" : ""}`}>Domain {scan.domain_age_days} days old</span>
      )}
      {scan.writing_style?.anomaly === true && <span className="pill pill-medium">Writing style differs from this sender</span>}
    </div>
  );
}

// The one-line explanation of the trust gap, when the alert passed every check.
export function TrustGapNote({ scan }: { scan: ScanDetail }) {
  if (scan.risk.level === "low" || !allAuthPass(scan)) return null;
  return (
    <p className="gap-note">
      <strong>Passed SPF, DKIM and DMARC, but still {scan.risk.level} risk.</strong>{" "}
      {scan.lookalike
        ? `Those checks only prove the email came from its own domain. The domain itself imitates ${scan.lookalike.trusted_domain}. This is the trust gap.`
        : "Those checks only prove the email came from its own domain, not that the sender is who they seem."}
    </p>
  );
}
