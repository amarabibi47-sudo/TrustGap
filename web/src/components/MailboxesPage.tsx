import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  MailboxBaselineOutcome,
  MailboxScanOutcome,
  MailboxView,
  checkMailbox,
  gmailConnectUrl,
  learnFromMailbox,
  listMailboxes,
  removeMailbox,
} from "../api";
import { fullTime } from "../format";
import { Icon } from "./Icon";

export interface MailboxNotice {
  kind: "connected" | "error";
  text: string;
}

interface Props {
  onUnauthorized: () => void;
  notify: (text: string, kind?: "info" | "success") => void;
  onChanged: () => void;
  notice: MailboxNotice | null;
}

interface Progress {
  label: string;
  done: number;
  total: number; // 0 while the total is not known yet
}

type Result =
  | { kind: "learned"; added: number; trusted: number; total: number }
  | { kind: "checked"; outcome: MailboxScanOutcome }
  | { kind: "nothing"; text: string };

export function MailboxesPage({ onUnauthorized, notify, onChanged, notice }: Props) {
  const [boxes, setBoxes] = useState<MailboxView[] | null>(null);
  const [progress, setProgress] = useState<Record<number, Progress>>({});
  const [results, setResults] = useState<Record<number, Result>>({});
  const [confirmRemove, setConfirmRemove] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [connecting, setConnecting] = useState(false);

  const fail = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      else setError(err instanceof Error ? err.message : "Something went wrong.");
    },
    [onUnauthorized],
  );

  const refresh = useCallback(async () => {
    try {
      setBoxes(await listMailboxes());
    } catch (err) {
      fail(err);
    }
  }, [fail]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function connect() {
    setError("");
    setConnecting(true);
    try {
      const { url } = await gmailConnectUrl();
      window.location.assign(url);
    } catch (err) {
      fail(err);
      setConnecting(false);
    }
  }

  const setBoxProgress = (id: number, value: Progress | null) =>
    setProgress((state) => {
      const next = { ...state };
      if (value) next[id] = value;
      else delete next[id];
      return next;
    });

  async function learn(box: MailboxView) {
    setError("");
    setBoxProgress(box.id, { label: "Finding emails from 7 to 60 days ago", done: 0, total: 0 });
    let total = 0;
    let read = 0;
    let added = 0;
    try {
      let outcome: MailboxBaselineOutcome;
      // The server reads 40 emails per call and says how many are left.
      do {
        outcome = await learnFromMailbox(box.id);
        total = total || outcome.processed + outcome.remaining;
        read += outcome.processed;
        added += outcome.added;
        setBoxProgress(box.id, { label: "Learning from your inbox", done: read, total });
        refresh();
      } while (outcome.remaining > 0 && outcome.processed > 0);
      if (!total) {
        setResults((state) => ({ ...state, [box.id]: { kind: "nothing", text: "No new emails to learn from." } }));
      } else {
        setResults((state) => ({ ...state, [box.id]: { kind: "learned", added, trusted: outcome.trusted_domains.length, total } }));
        notify(`Learned from ${added} emails`, "success");
      }
      onChanged();
    } catch (err) {
      fail(err);
    } finally {
      setBoxProgress(box.id, null);
      refresh();
    }
  }

  async function check(box: MailboxView) {
    setError("");
    setBoxProgress(box.id, { label: "Checking the last 7 days of mail", done: 0, total: 0 });
    try {
      const outcome = await checkMailbox(box.id);
      setResults((state) => ({
        ...state,
        [box.id]: outcome.scanned ? { kind: "checked", outcome } : { kind: "nothing", text: "No new mail to check." },
      }));
      onChanged();
    } catch (err) {
      fail(err);
    } finally {
      setBoxProgress(box.id, null);
      refresh();
    }
  }

  async function remove(box: MailboxView) {
    setConfirmRemove(null);
    try {
      await removeMailbox(box.id);
      notify("Mailbox disconnected", "info");
      refresh();
      onChanged();
    } catch (err) {
      fail(err);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Mailboxes</h1>
          <p>
            TrustGap learns your real contacts from mail 7 to 60 days old, then checks the last 7 days against them. It only
            reads email. It never sends, moves or deletes anything.
          </p>
        </div>
      </div>

      {notice && (
        <p className={notice.kind === "error" ? "error" : "risk-low"} role="status">
          {notice.text}
        </p>
      )}
      {error && <p className="error" role="alert">{error}</p>}

      <section className="card connect-hero" aria-labelledby="connect-title">
        <span className="connect-icon"><Icon name="mail" size={36} /></span>
        <div>
          <h2 id="connect-title">{boxes && boxes.length ? "Connect another mailbox" : "Connect your company mailbox"}</h2>
          <p>
            Sign in with Google and allow read-only access. TrustGap keeps the access key encrypted and you can disconnect at
            any time.
          </p>
          <div className="provider-row">
            <button className="btn btn-primary btn-big" type="button" onClick={connect} disabled={connecting}>
              <Icon name="mail" size={18} /> {connecting ? "Opening Google…" : "Connect Google Workspace or Gmail"}
            </button>
            <button className="btn btn-big" type="button" disabled>
              Microsoft 365 comes in a later step
            </button>
          </div>
        </div>
      </section>

      {boxes === null && <p className="muted">Loading…</p>}

      {boxes?.map((box) => {
        const busy = progress[box.id];
        const result = results[box.id];
        const connected = box.status === "connected";
        const percent = busy && busy.total ? Math.round((busy.done / busy.total) * 100) : 0;
        return (
          <section key={box.id} className="card box-card" aria-label={box.email_address}>
            <div className="box-head">
              <span className={`sync-dot${connected ? "" : " off"}`} aria-hidden="true" />
              <div style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
                <span className="addr">{box.email_address}</span>
                <span className="muted" style={{ fontSize: 13 }}>Gmail, connected {fullTime(box.connected_at)}</span>
              </div>
              <span className={`box-status ${connected ? "risk-low" : "risk-high"}`}>
                {connected ? (busy ? "Syncing" : "Connected") : "Connect again"}
              </span>
            </div>

            <div className="box-stats">
              <div className="box-stat"><div className="v">{box.baseline_messages}</div><div className="k">Emails learned from</div></div>
              <div className="box-stat"><div className="v">{box.scanned_messages}</div><div className="k">Emails checked</div></div>
              <div className="box-stat"><div className="v" style={{ fontSize: 15, paddingTop: 4 }}>{box.last_sync_at ? fullTime(box.last_sync_at) : "Never"}</div><div className="k">Last sync</div></div>
            </div>

            {busy && (
              <div className="progress" role="status" aria-live="polite">
                <div className="progress-top">
                  <span>{busy.label}…</span>
                  <span className="num">{busy.total ? `${busy.done} of ${busy.total} · ${percent}%` : ""}</span>
                </div>
                <div className="progress-bar" aria-hidden="true">
                  <div className={`progress-fill busy${busy.total ? "" : " indeterminate"}`} style={{ width: `${Math.max(percent, 3)}%` }} />
                </div>
              </div>
            )}

            {!busy && result?.kind === "learned" && (
              <div className="progress">
                <div className="progress-top">
                  <span>Learned from {result.added} emails. {result.trusted} trusted domain{result.trusted === 1 ? "" : "s"}.</span>
                  <span className="num">{result.total} of {result.total} · 100%</span>
                </div>
                <div className="progress-bar" aria-hidden="true"><div className="progress-fill done" style={{ width: "100%" }} /></div>
              </div>
            )}
            {!busy && result?.kind === "checked" && (
              <div className="result-line" role="status">
                <span>Checked {result.outcome.scanned} new emails:</span>
                <span className="pill pill-high"><strong>{result.outcome.high}</strong> High</span>
                <span className="pill pill-medium"><strong>{result.outcome.medium}</strong> Medium</span>
                <span className="pill pill-pass" style={{ fontFamily: "var(--sans)" }}>{result.outcome.low} Low</span>
              </div>
            )}
            {!busy && result?.kind === "nothing" && <p className="muted" role="status">{result.text}</p>}
            {box.last_error && <p className="error">{box.last_error}</p>}

            <div className="actions">
              {connected ? (
                <>
                  <button className="btn btn-primary" type="button" disabled={Boolean(busy)} onClick={() => learn(box)}>
                    <Icon name="refresh" size={16} /> Learn from last 60 days
                  </button>
                  <button className="btn btn-dark" type="button" disabled={Boolean(busy)} onClick={() => check(box)}>
                    <Icon name="shield" size={16} /> Check new mail
                  </button>
                </>
              ) : (
                <button className="btn btn-primary" type="button" onClick={connect}>
                  Connect Gmail again
                </button>
              )}
              {confirmRemove === box.id ? (
                <>
                  <span className="muted">Disconnect this mailbox? Past alerts stay.</span>
                  <button className="btn" type="button" onClick={() => remove(box)}>Yes, disconnect</button>
                  <button className="btn" type="button" onClick={() => setConfirmRemove(null)}>Keep it</button>
                </>
              ) : (
                <button className="btn" type="button" onClick={() => setConfirmRemove(box.id)} disabled={Boolean(busy)}>
                  Disconnect
                </button>
              )}
            </div>
          </section>
        );
      })}
    </>
  );
}
