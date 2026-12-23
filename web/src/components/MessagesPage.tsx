import { ChangeEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, Decision, ScanDetail, ScanSummary, decide, getScan, listScans, scanEmail } from "../api";
import { DECISION_LABEL, RISK_LABEL, STYLE_LABEL, category, fullTime, intents, shortTime } from "../format";
import { DomainDiff, Diagnostics, TrustGapNote, authState } from "./Diagnostics";
import { Icon } from "./Icon";
import { ThreatGauge } from "./ThreatGauge";

interface Props {
  search: string;
  focusId: number | null;
  version: number;
  onUnauthorized: () => void;
  onOpenBaseline: () => void;
  onChanged: () => void;
  onAsk: (scan: ScanSummary) => void;
  notify: (text: string, kind?: "info" | "success") => void;
}

export function MessagesPage({ search, focusId, version, onUnauthorized, onOpenBaseline, onChanged, onAsk, notify }: Props) {
  const [scans, setScans] = useState<ScanSummary[] | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(focusId);
  const [detail, setDetail] = useState<ScanDetail | null>(null);
  const [status, setStatus] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const fail = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      else setStatus(err instanceof Error ? err.message : "Something went wrong.");
    },
    [onUnauthorized],
  );

  const refresh = useCallback(async () => {
    try {
      setScans(await listScans());
    } catch (err) {
      fail(err);
    }
  }, [fail]);

  useEffect(() => {
    refresh();
  }, [refresh, version]);

  useEffect(() => {
    if (focusId != null) setSelectedId(focusId);
  }, [focusId]);

  useEffect(() => {
    if (selectedId == null) {
      setDetail(null);
      return;
    }
    let current = true;
    getScan(selectedId)
      .then((scan) => current && setDetail(scan))
      .catch(fail);
    return () => {
      current = false;
    };
  }, [selectedId, fail]);

  const groups = useMemo(() => {
    const query = search.trim().toLowerCase();
    const visible = (scans ?? []).filter(
      (scan) => !query || scan.sender_email.toLowerCase().includes(query) || scan.subject.toLowerCase().includes(query),
    );
    return {
      // Highest risk first, so the most dangerous email is handled first.
      needs: visible
        .filter((scan) => !scan.decision && scan.risk_level !== "low")
        .sort((a, b) => b.risk_score - a.risk_score || b.id - a.id),
      low: visible.filter((scan) => !scan.decision && scan.risk_level === "low"),
      decided: visible.filter((scan) => scan.decision),
    };
  }, [scans, search]);

  const order = useMemo(() => [...groups.needs, ...groups.low, ...groups.decided], [groups]);

  // Open the first message that needs a decision when the list first loads.
  useEffect(() => {
    if (selectedId == null && order.length) setSelectedId(order[0].id);
  }, [order, selectedId]);

  const makeDecision = useCallback(
    async (decision: Decision) => {
      if (!detail) return;
      try {
        await decide(detail.id, decision);
        notify(DECISION_LABEL[decision], "success");
        const nextNeeding = groups.needs.find((scan) => scan.id !== detail.id);
        setScans((list) => list?.map((scan) => (scan.id === detail.id ? { ...scan, decision } : scan)) ?? list);
        setDetail((scan) => (scan ? { ...scan, decision } : scan));
        if (nextNeeding) setSelectedId(nextNeeding.id);
        onChanged();
      } catch (err) {
        fail(err);
      }
    },
    [detail, groups.needs, notify, fail, onChanged],
  );

  const move = useCallback(
    (step: number) => {
      if (!order.length) return;
      const index = order.findIndex((scan) => scan.id === selectedId);
      const next = order[Math.min(order.length - 1, Math.max(0, index + step))];
      setSelectedId(next.id);
    },
    [order, selectedId],
  );

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (target.closest("input, textarea, select, [contenteditable='true'], [role='dialog']")) return;
      const key = event.key.toLowerCase();
      if (key === "q") makeDecision("quarantine");
      else if (key === "s") makeDecision("safe");
      else if (key === "e") makeDecision("escalate");
      else if (key === "j") move(1);
      else if (key === "k") move(-1);
      else return;
      event.preventDefault();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [makeDecision, move]);

  async function onFiles(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    let lastId: number | null = null;
    for (const [index, file] of files.entries()) {
      setStatus(`Scanning ${file.name} (${index + 1} of ${files.length})…`);
      try {
        lastId = (await scanEmail(file)).id;
      } catch (err) {
        fail(err);
        return;
      }
    }
    setStatus("");
    await refresh();
    if (lastId != null) setSelectedId(lastId);
    if (files.length) notify(files.length === 1 ? "Scanned" : `Scanned ${files.length} emails`, "success");
    onChanged();
  }

  return (
    <div className="panes">
      <section className="queue" aria-labelledby="queue-title">
        <div className="queue-head">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 8 }}>
            <h2 id="queue-title">Needs a decision</h2>
            <span className="muted" style={{ fontSize: 13 }}>
              {groups.needs.length} of {scans?.length ?? 0}
            </span>
          </div>
          <button className="btn" type="button" onClick={() => fileInput.current?.click()}>
            <Icon name="upload" size={16} /> Scan an email
          </button>
          <input ref={fileInput} type="file" accept=".eml,message/rfc822" multiple className="visually-hidden" onChange={onFiles} tabIndex={-1} aria-hidden="true" />
          {status && <span className="status-line" role="status">{status}</span>}
        </div>

        {scans === null && <p className="empty">Loading…</p>}
        {scans && scans.length === 0 && <p className="empty">No emails checked yet.</p>}
        <QueueGroup items={groups.needs} selectedId={selectedId} onSelect={setSelectedId} />
        {groups.low.length > 0 && <h3 className="queue-group">Low risk</h3>}
        <QueueGroup items={groups.low} selectedId={selectedId} onSelect={setSelectedId} />
        {groups.decided.length > 0 && <h3 className="queue-group">Decided</h3>}
        <QueueGroup items={groups.decided} selectedId={selectedId} onSelect={setSelectedId} />
      </section>

      {detail ? (
        <>
          <Detail scan={detail} onDecide={makeDecision} onAsk={() => onAsk(detail)} />
          <Inspector scan={detail} />
        </>
      ) : (
        <main className="detail">
          {scans && scans.length === 0 ? (
            <>
              <h1>Start with your contacts</h1>
              <p className="muted" style={{ maxWidth: "60ch" }}>
                Connect a mailbox or upload emails your organization already trusts, so TrustGap learns your real contacts. Then
                check an email.
              </p>
              <div className="actions">
                <button className="btn btn-primary" type="button" onClick={onOpenBaseline}>
                  Upload known emails
                </button>
                <button className="btn" type="button" onClick={() => fileInput.current?.click()}>
                  Scan an email
                </button>
              </div>
            </>
          ) : (
            <p className="muted">Select an alert to see why TrustGap scored it.</p>
          )}
        </main>
      )}
    </div>
  );
}

function QueueGroup({ items, selectedId, onSelect }: { items: ScanSummary[]; selectedId: number | null; onSelect: (id: number) => void }) {
  if (!items.length) return null;
  return (
    <ul>
      {items.map((scan) => (
        <li key={scan.id}>
          <button type="button" className="row" aria-current={scan.id === selectedId} onClick={() => onSelect(scan.id)}>
            <span className="row-main">
              <span className="row-subject">{scan.subject || "(No subject)"}</span>
              <span className="row-sender">{scan.sender_email || "Unknown sender"}</span>
            </span>
            <span className="row-side">
              <span className={`level tone-${scan.risk_level}`}>
                <span className="row-score">{scan.risk_score}</span>
              </span>
              <span className="row-time">{scan.decision ? DECISION_LABEL[scan.decision] : shortTime(scan.created_at)}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Detail({ scan, onDecide, onAsk }: { scan: ScanDetail; onDecide: (decision: Decision) => void; onAsk: () => void }) {
  const { risk } = scan;
  const domain = scan.sender_email.slice(scan.sender_email.lastIndexOf("@") + 1);
  return (
    <main className="detail" aria-labelledby="subject">
      <div className="detail-head">
        <ThreatGauge level={risk.level} score={risk.score} size="small" />
        <div className="detail-meta">
          <div className="meta-line">
            <span className={`level tone-${risk.level}`}>{RISK_LABEL[risk.level]}</span>
            <span>{category(scan)}</span>
            <span>{fullTime(scan.created_at)}</span>
          </div>
          <h1 id="subject">{scan.subject || "(No subject)"}</h1>
          <span className="mono muted" style={{ overflowWrap: "anywhere" }}>{scan.sender_name ? `${scan.sender_name} · ` : ""}{scan.sender_email}</span>
        </div>
      </div>

      <Diagnostics scan={scan} align="left" />
      <TrustGapNote scan={scan} />

      <section className="card" aria-labelledby="compare-title">
        <h2 id="compare-title">{scan.lookalike ? "Sender against your trusted contact" : "Sender"}</h2>
        <div className="compare">
          {scan.lookalike && (
            <>
              <span className="muted">Trusted</span>
              <span className="addr" style={{ color: "var(--low)" }}>{scan.lookalike.trusted_domain}</span>
              <span className="dim">in your contacts</span>
            </>
          )}
          <span className="muted">This email</span>
          <span className="addr">
            {scan.lookalike && domain ? (
              <>
                {scan.sender_email.slice(0, scan.sender_email.lastIndexOf("@") + 1)}
                <DomainDiff observed={domain} trusted={scan.lookalike.trusted_domain} />
              </>
            ) : (
              scan.sender_email
            )}
          </span>
          <span className={scan.known_sender ? "muted" : "risk-high"}>
            {scan.known_sender ? `known, ${scan.sender_message_count} earlier` : "first message"}
          </span>
        </div>
        {scan.lookalike && <p className="note">{scan.lookalike.reason}</p>}
      </section>

      <section className="card" aria-labelledby="score-title">
        <h2 id="score-title">Why the score is {risk.score}</h2>
        {risk.contributions.length ? (
          <div className="meters">
            {risk.contributions.map((item) => (
              <div key={item.label} className={`meter tone-${risk.level}`} title={`${item.label}: +${item.points} points`}>
                <span className="meter-name">{item.label}</span>
                <span className="meter-bar" aria-hidden="true">
                  <span className="meter-fill" style={{ width: `${Math.min(100, item.points)}%` }} />
                </span>
                <span className="meter-figure">+{item.points}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">No risk signals found.</p>
        )}
      </section>

      <section className="card" aria-labelledby="found-title">
        <h2 id="found-title">What the engine found</h2>
        <ul className="signal-list">
          {scan.signals.map((signal) => (
            <li key={signal}>{signal}</li>
          ))}
        </ul>
      </section>

      <div className="actions">
        <button type="button" className={`btn btn-danger${scan.decision === "quarantine" ? " btn-active" : ""}`} onClick={() => onDecide("quarantine")}>
          <Icon name="quarantine" size={16} /> Quarantine <kbd>Q</kbd>
        </button>
        <button type="button" className={`btn${scan.decision === "safe" ? " btn-active" : ""}`} onClick={() => onDecide("safe")}>
          Mark safe <kbd>S</kbd>
        </button>
        <button type="button" className={`btn btn-dark${scan.decision === "escalate" ? " btn-active" : ""}`} onClick={() => onDecide("escalate")}>
          Escalate <kbd>E</kbd>
        </button>
        <button type="button" className="btn" onClick={onAsk}>
          <Icon name="sparkles" size={16} /> Ask AI
        </button>
        {scan.decision && <span className="status-line">{DECISION_LABEL[scan.decision]}</span>}
      </div>
    </main>
  );
}

function Inspector({ scan }: { scan: ScanDetail }) {
  const auth = scan.authentication ?? {};
  const replyMismatch = scan.behaviour?.reply_to_mismatch;
  const found = intents(scan);
  const provider = scan.llama_intent?.provider === "ollama" ? "Llama 3.2" : "rules";
  const tone = (value?: string) => {
    const state = authState(value);
    return state === "pass" ? "risk-low" : state === "fail" ? "risk-high" : "muted";
  };
  return (
    <aside className="inspector" aria-labelledby="signals-title">
      <h2 id="signals-title">Signals</h2>
      <dl>
        <dt>Source</dt>
        <dd>{scan.source ? `Gmail, ${scan.source.mailbox}` : "Uploaded .eml file"}</dd>
        <dt>From</dt>
        <dd className="mono">{scan.sender_email}</dd>
        <dt>Name shown</dt>
        <dd>{scan.sender_name || "None"}</dd>
        <dt>Auth</dt>
        <dd className="mono">
          <span className={tone(auth.spf)}>spf {auth.spf ?? "none"}</span>,{" "}
          <span className={tone(auth.dkim)}>dkim {auth.dkim ?? "none"}</span>,{" "}
          <span className={tone(auth.dmarc)}>dmarc {auth.dmarc ?? "none"}</span>
        </dd>
        <dt>Reply-To</dt>
        <dd className={replyMismatch ? "risk-high" : undefined}>
          {replyMismatch === true ? "Different domain" : replyMismatch === false ? "Same as sender" : "Not set"}
        </dd>
        <dt>Domain age</dt>
        <dd>{scan.domain_age_days != null ? `${scan.domain_age_days} days` : "Not checked"}</dd>
        {scan.lookalike && (
          <>
            <dt>Similarity</dt>
            <dd>{scan.lookalike.similarity_score}% to {scan.lookalike.trusted_domain}</dd>
            <dt>Edit distance</dt>
            <dd className="mono">{scan.lookalike.edit_distance}</dd>
          </>
        )}
        <dt>Intent</dt>
        <dd className={found.length ? "risk-medium" : undefined}>{found.length ? found.join(", ") : "None found"} ({provider})</dd>
        <dt>Style</dt>
        <dd>{STYLE_LABEL[scan.writing_style?.status ?? "unavailable"] ?? scan.writing_style?.status}</dd>
        <dt>Score</dt>
        <dd>{scan.risk.method === "rules_v1" ? "Rules v1, ML off" : scan.risk.method}</dd>
      </dl>
      <p className="note">The email text is checked on this server and never stored.</p>
    </aside>
  );
}
