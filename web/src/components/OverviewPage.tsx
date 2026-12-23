import type { Insights, MailboxView, ScanDetail, ScanSummary } from "../api";
import { DECISION_LABEL, RISK_LABEL, shortTime } from "../format";
import { Diagnostics, TrustGapNote } from "./Diagnostics";
import { Icon } from "./Icon";
import { ThreatGauge } from "./ThreatGauge";

interface Props {
  insights: Insights | null;
  mailboxes: MailboxView[] | null;
  recent: ScanSummary[];
  onQuarantine: (scan: ScanDetail) => void;
  onSafe: (scan: ScanDetail) => void;
  onInspect: (scanId: number) => void;
  onAsk: (scan: ScanDetail | null) => void;
  onOpen: (page: "mailboxes" | "alerts" | "authentication" | "contacts") => void;
}

export function OverviewPage({ insights, mailboxes, recent, onQuarantine, onSafe, onInspect, onAsk, onOpen }: Props) {
  if (!insights) return <p className="muted">Loading…</p>;
  const { threat, totals, authentication, baseline } = insights;
  const focus = threat.focus;
  const connected = (mailboxes ?? []).filter((box) => box.status === "connected").length;

  let sub;
  if (threat.level === "high" || threat.level === "medium") {
    sub = (
      <p className="threat-sub">
        <strong>{threat.open_high}</strong> open high-risk alert{threat.open_high === 1 ? "" : "s"},{" "}
        <strong>{threat.open_medium}</strong> medium
      </p>
    );
  } else if (threat.level === "low") {
    sub = <p className="threat-sub">No open threats. Every checked email looks normal or has a decision.</p>;
  } else {
    sub = <p className="threat-sub">Nothing checked yet. Connect a mailbox to start protection.</p>;
  }

  return (
    <>
      <section className="card threat" aria-labelledby="threat-title">
        <div className="card-head" style={{ width: "100%" }}>
          <h2 id="threat-title">Threat center</h2>
          <span className="muted" style={{ fontSize: 13 }}>
            {connected ? `${connected} mailbox${connected === 1 ? "" : "es"} protected` : "No mailbox connected"}
          </span>
        </div>
        <ThreatGauge level={threat.level} score={threat.score} detail={`${threat.open_high} open high-risk alerts`} />
        {sub}

        {focus && (
          <>
            <div style={{ display: "flex", flexDirection: "column", gap: 4, alignItems: "center", maxWidth: "100%" }}>
              <span className="muted" style={{ fontSize: 13 }}>Most dangerous open alert</span>
              <strong style={{ fontSize: 17, color: "#fff", maxWidth: "70ch" }}>{focus.subject || "(No subject)"}</strong>
              <span className="mono muted" style={{ fontSize: 13, overflowWrap: "anywhere" }}>{focus.sender_email}</span>
            </div>
            <Diagnostics scan={focus} />
            <TrustGapNote scan={focus} />
            <div className="actions center">
              <button type="button" className="btn btn-danger" onClick={() => onQuarantine(focus)}>
                <Icon name="quarantine" size={16} /> Quarantine Now
              </button>
              <button type="button" className="btn" onClick={() => onSafe(focus)}>Mark safe</button>
              <button type="button" className="btn btn-dark" onClick={() => onInspect(focus.id)}>
                <Icon name="inspect" size={16} /> Inspect
              </button>
              <button type="button" className="btn" onClick={() => onAsk(focus)}>
                <Icon name="sparkles" size={16} /> Ask AI
              </button>
            </div>
          </>
        )}
        {!focus && threat.level === "clear" && (
          <div className="actions center">
            <button type="button" className="btn btn-primary btn-big" onClick={() => onOpen("mailboxes")}>
              <Icon name="mail" size={18} /> Connect a mailbox
            </button>
          </div>
        )}
      </section>

      <div className="kpis">
        <Kpi label="Emails checked" value={totals.scanned} foot={`${totals.needs_decision} need a decision`} />
        <Kpi label="High risk" tone="high" value={totals.high} foot={`${totals.quarantined} quarantined`} />
        <Kpi label="Medium risk" tone="medium" value={totals.medium} foot={`${totals.escalated} escalated`} />
        <Kpi label="Low risk" tone="low" value={totals.low} foot={`${totals.marked_safe} marked safe`} />
      </div>

      <div className="grid-2">
        <section className="card" aria-labelledby="recent-title">
          <div className="card-head">
            <h2 id="recent-title">Recent alerts</h2>
            <button type="button" className="btn btn-small" onClick={() => onOpen("alerts")}>
              All alerts <Icon name="arrowRight" size={14} />
            </button>
          </div>
          {recent.length ? (
            <ul className="alert-list">
              {recent.map((scan) => (
                <li key={scan.id}>
                  <button type="button" className="alert-row" onClick={() => onInspect(scan.id)}>
                    <span className={`score-badge tone-${scan.risk_level}`}>{scan.risk_score}</span>
                    <span className="alert-text">
                      <span className="subject">{scan.subject || "(No subject)"}</span>
                      <span className="from">{scan.sender_email}</span>
                    </span>
                    <span className="alert-side">
                      <span className={`level tone-${scan.risk_level}`}>{RISK_LABEL[scan.risk_level]}</span>
                      <span>{scan.decision ? DECISION_LABEL[scan.decision] : shortTime(scan.created_at)}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No alerts yet.</p>
          )}
        </section>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section className="card" aria-labelledby="gap-title">
            <div className="card-head">
              <h2 id="gap-title">The trust gap</h2>
              <button type="button" className="btn btn-small" onClick={() => onOpen("authentication")}>
                Details <Icon name="arrowRight" size={14} />
              </button>
            </div>
            <p className="gap-note">
              <strong className="num" style={{ fontSize: 22 }}>{authentication.all_pass_but_risky}</strong> risky email
              {authentication.all_pass_but_risky === 1 ? "" : "s"} passed SPF, DKIM and DMARC. A normal filter lets these through;
              TrustGap caught them by checking the sender against your history.
            </p>
          </section>
          <section className="card" aria-labelledby="base-title">
            <div className="card-head">
              <h2 id="base-title">Known contacts</h2>
              <button type="button" className="btn btn-small" onClick={() => onOpen("contacts")}>
                Details <Icon name="arrowRight" size={14} />
              </button>
            </div>
            <p className="muted">
              <strong style={{ color: "#fff" }}>{baseline.contacts}</strong> contacts and{" "}
              <strong style={{ color: "#fff" }}>{baseline.trusted_domains.length}</strong> trusted domains learned from{" "}
              {baseline.messages} emails.
            </p>
            {baseline.trusted_domains.length > 0 && (
              <div className="domain-pills">
                {baseline.trusted_domains.slice(0, 6).map((domain) => (
                  <span key={domain} className="domain-pill">{domain}</span>
                ))}
                {baseline.trusted_domains.length > 6 && <span className="muted">+{baseline.trusted_domains.length - 6} more</span>}
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  );
}

function Kpi({ label, value, foot, tone }: { label: string; value: number; foot: string; tone?: "high" | "medium" | "low" }) {
  return (
    <div className={`card kpi${tone ? ` tone-${tone}` : ""}`}>
      <span className="kpi-label">
        {tone && <span className="dot" />}
        {label}
      </span>
      <span className="kpi-value">{value.toLocaleString()}</span>
      <span className="kpi-foot">{foot}</span>
    </div>
  );
}
