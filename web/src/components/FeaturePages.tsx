import type { AuthCounts, Insights } from "../api";
import { RISK_LABEL } from "../format";
import { BaselinePage } from "./BaselinePage";
import { DomainDiff } from "./Diagnostics";
import { Icon } from "./Icon";

interface PageProps {
  insights: Insights | null;
  onInspect: (scanId: number) => void;
}

function Head({ title, text }: { title: string; text: string }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        <p>{text}</p>
      </div>
    </div>
  );
}

function Meter({ name, value, total, tone = "clear" }: { name: string; value: number; total: number; tone?: string }) {
  const percent = total ? Math.round((value / total) * 100) : 0;
  return (
    <div className={`meter tone-${tone}`} title={`${name}: ${value} of ${total} emails (${percent}%)`}>
      <span className="meter-name">{name}</span>
      <span className="meter-bar" aria-hidden="true">
        <span className="meter-fill" style={{ width: `${percent}%` }} />
      </span>
      <span className="meter-figure">
        {value} <span>/ {total}</span>
      </span>
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return <p className="muted">{text}</p>;
}

// ---------- Lookalike domains ----------

export function LookalikePage({ insights, onInspect }: PageProps) {
  if (!insights) return <p className="muted">Loading…</p>;
  const rows = insights.lookalikes;
  return (
    <>
      <Head
        title="Lookalike domains"
        text="Sender domains that imitate a trusted contact, for example rn in place of m, a missing hyphen or a swapped ending. Changed characters are marked."
      />
      <div className="card table-wrap">
        {rows.length ? (
          <table className="table" style={{ minWidth: 760 }}>
            <thead>
              <tr>
                <th scope="col">Lookalike domain</th>
                <th scope="col">Imitates</th>
                <th scope="col">Similarity</th>
                <th scope="col">Tricks</th>
                <th scope="col" className="right">Emails</th>
                <th scope="col">Highest risk</th>
                <th scope="col"><span className="visually-hidden">Open</span></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.observed_domain}>
                  <td className="nowrap" style={{ fontSize: 14 }}><DomainDiff observed={row.observed_domain} trusted={row.trusted_domain} /></td>
                  <td className="mono nowrap" style={{ color: "var(--low)" }}>{row.trusted_domain}</td>
                  <td style={{ minWidth: 150 }}>
                    <div className="meter tone-high" style={{ gridTemplateColumns: "minmax(70px, 1fr) 54px" }}>
                      <span className="meter-bar" aria-hidden="true"><span className="meter-fill" style={{ width: `${row.similarity ?? 0}%` }} /></span>
                      <span className="meter-figure">{row.similarity != null ? `${Math.round(row.similarity)}%` : "–"}</span>
                    </div>
                  </td>
                  <td>
                    <div className="tags">
                      {row.edit_distance != null && <span className="tag">{row.edit_distance} character{row.edit_distance === 1 ? "" : "s"} changed</span>}
                      {row.homoglyph && <span className="tag">Look-alike letters</span>}
                      {row.tld_swap && <span className="tag">Different ending</span>}
                    </div>
                  </td>
                  <td className="right num">{row.emails}</td>
                  <td><span className={`level tone-${row.highest_level}`}>{RISK_LABEL[row.highest_level]}</span></td>
                  <td className="right">
                    <button type="button" className="btn btn-small btn-dark" onClick={() => onInspect(row.last_scan_id)}>
                      <Icon name="inspect" size={14} /> Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <Empty text="No lookalike domains found so far." />
        )}
      </div>
    </>
  );
}

// ---------- Authentication ----------

function AuthRow({ name, counts }: { name: string; counts: AuthCounts }) {
  const total = counts.pass + counts.fail + counts.none;
  const part = (value: number) => (total ? `${(value / total) * 100}%` : "0%");
  return (
    <div className="meter" title={`${name}: ${counts.pass} pass, ${counts.fail} fail, ${counts.none} none`}>
      <span className="meter-name">{name}</span>
      <span className="meter-bar" style={{ background: "rgba(148, 163, 184, .12)" }} aria-hidden="true">
        {counts.pass > 0 && <span className="seg seg-pass" style={{ width: part(counts.pass) }} />}
        {counts.fail > 0 && <span className="seg seg-fail" style={{ width: part(counts.fail) }} />}
        {counts.none > 0 && <span className="seg seg-none" style={{ width: part(counts.none) }} />}
      </span>
      <span className="meter-figure">
        {counts.pass} <span>pass</span>
      </span>
    </div>
  );
}

export function AuthenticationPage({ insights }: PageProps) {
  if (!insights) return <p className="muted">Loading…</p>;
  const auth = insights.authentication;
  return (
    <>
      <Head
        title="Authentication"
        text="SPF, DKIM and DMARC prove that an email came from the domain it names. They cannot tell that the domain itself is a fake. TrustGap checks that part."
      />
      <section className="card threat" style={{ alignItems: "flex-start", textAlign: "left" }} aria-labelledby="gap-hero">
        <h2 id="gap-hero">Risky emails that passed every check</h2>
        <span className="gauge-score" style={{ fontSize: 56 }}>{auth.all_pass_but_risky}</span>
        <p className="gap-note">
          of {auth.all_pass} emails that passed SPF, DKIM and DMARC were still medium or high risk. A normal mail filter
          would deliver them.
        </p>
      </section>
      <section className="card" aria-labelledby="auth-title">
        <h2 id="auth-title">Results per check</h2>
        <div className="meters">
          <AuthRow name="SPF" counts={auth.spf} />
          <AuthRow name="DKIM" counts={auth.dkim} />
          <AuthRow name="DMARC" counts={auth.dmarc} />
        </div>
        <div className="legend">
          <span><i style={{ background: "var(--low)" }} />Pass</span>
          <span><i style={{ background: "var(--high)" }} />Fail</span>
          <span><i style={{ background: "#3a4a63" }} />None</span>
        </div>
      </section>
    </>
  );
}

// ---------- Contacts and baseline ----------

export function ContactsPage({ insights, onUnauthorized, onChanged }: PageProps & { onUnauthorized: () => void; onChanged: () => void }) {
  if (!insights) return <p className="muted">Loading…</p>;
  const base = insights.baseline;
  return (
    <>
      <Head
        title="Contacts and baseline"
        text="The people and domains your organization really writes with. A domain counts as trusted after 3 emails. Lookalikes are measured against these."
      />
      <div className="kpis">
        <div className="card kpi"><span className="kpi-label">Contacts</span><span className="kpi-value">{base.contacts}</span><span className="kpi-foot">Known sender addresses</span></div>
        <div className="card kpi"><span className="kpi-label">Emails in history</span><span className="kpi-value">{base.messages}</span><span className="kpi-foot">From mailboxes and uploads</span></div>
        <div className="card kpi tone-low"><span className="kpi-label"><span className="dot" />Trusted domains</span><span className="kpi-value">{base.trusted_domains.length}</span><span className="kpi-foot">3 or more emails each</span></div>
      </div>
      <section className="card" aria-labelledby="trusted-title">
        <h2 id="trusted-title">Trusted domains</h2>
        {base.trusted_domains.length ? (
          <div className="domain-pills">
            {base.trusted_domains.map((domain) => <span key={domain} className="domain-pill">{domain}</span>)}
          </div>
        ) : (
          <Empty text="None yet. Learn from a mailbox or upload at least 3 emails from the same domain." />
        )}
      </section>
      <BaselinePage onUnauthorized={onUnauthorized} onChanged={onChanged} />
    </>
  );
}

// ---------- Behaviour ----------

export function BehaviourPage({ insights }: PageProps) {
  if (!insights) return <p className="muted">Loading…</p>;
  const b = insights.behaviour;
  const total = insights.totals.scanned;
  return (
    <>
      <Head title="Behaviour" text="How each email behaves compared with the sender's history: who it comes from, where replies go and when it was sent." />
      <section className="card" aria-labelledby="beh-title">
        <h2 id="beh-title">Signals in {total} checked emails</h2>
        {total ? (
          <div className="meters">
            <Meter name="First message from this address" value={b.first_time_sender ?? 0} total={total} tone="medium" />
            <Meter name="Replies go to a different domain" value={b.reply_to_mismatch ?? 0} total={total} tone="high" />
            <Meter name="Fake reply thread" value={b.fake_thread_suspected ?? 0} total={total} tone="high" />
            <Meter name="Unusual sending hour" value={b.unusual_sending_hour ?? 0} total={total} tone="medium" />
            <Meter name="New recipient for this sender" value={b.new_recipient ?? 0} total={total} tone="medium" />
          </div>
        ) : (
          <Empty text="No emails checked yet." />
        )}
      </section>
    </>
  );
}

// ---------- Writing style ----------

export function WritingStylePage({ insights, onInspect }: PageProps) {
  if (!insights) return <p className="muted">Loading…</p>;
  const w = insights.writing_style;
  return (
    <>
      <Head title="Writing style" text="TrustGap learns how each known contact writes. An email that claims to be from them but writes very differently is flagged." />
      <div className="kpis">
        <div className="card kpi"><span className="kpi-label">Compared with history</span><span className="kpi-value">{w.compared}</span><span className="kpi-foot">Emails with enough history</span></div>
        <div className="card kpi tone-medium"><span className="kpi-label"><span className="dot" />Style differs</span><span className="kpi-value">{w.anomalies}</span><span className="kpi-foot">Possible impersonation</span></div>
        <div className="card kpi"><span className="kpi-label">No history yet</span><span className="kpi-value">{w.no_history}</span><span className="kpi-foot">New or rare senders</span></div>
      </div>
      <section className="card" aria-labelledby="style-title">
        <h2 id="style-title">Senders whose style changed</h2>
        {w.senders.length ? (
          <ul className="alert-list">
            {w.senders.map((item) => (
              <li key={item.sender}>
                <button type="button" className="alert-row" onClick={() => onInspect(item.last_scan_id)}>
                  <span className="score-badge tone-medium">{item.emails}</span>
                  <span className="alert-text"><span className="subject mono">{item.sender}</span><span className="from">emails with a different style</span></span>
                  <Icon name="arrowRight" size={16} />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <Empty text="No style changes found so far." />
        )}
      </section>
    </>
  );
}

// ---------- Intent ----------

export function IntentPage({ insights }: PageProps) {
  if (!insights) return <p className="muted">Loading…</p>;
  const i = insights.intent;
  const total = insights.totals.scanned;
  const provider = insights.intent_provider === "ollama" ? "local Llama" : "rules";
  return (
    <>
      <Head title="Intent" text="What the email asks you to do. Payment changes and login requests from a new or lookalike sender are the core of business email compromise." />
      <section className="card" aria-labelledby="intent-title">
        <div className="card-head">
          <h2 id="intent-title">Requests found in {total} checked emails</h2>
          <span className="muted" style={{ fontSize: 13 }}>Found by {provider}{insights.llama_enabled ? "" : ". Llama is off"}</span>
        </div>
        {total ? (
          <div className="meters">
            <Meter name="Payment redirection" value={i.payment_redirection} total={total} tone="high" />
            <Meter name="Credential request" value={i.credential_request} total={total} tone="high" />
            <Meter name="Urgency" value={i.urgency} total={total} tone="medium" />
            <Meter name="Impersonation" value={i.impersonation} total={total} tone="medium" />
          </div>
        ) : (
          <Empty text="No emails checked yet." />
        )}
        <p className="note">These are clues, not proof of fraud. They add points only together with who the sender is.</p>
      </section>
    </>
  );
}

// ---------- Domain age ----------

export function DomainAgePage({ insights, onInspect }: PageProps) {
  if (!insights) return <p className="muted">Loading…</p>;
  const d = insights.domain_age;
  return (
    <>
      <Head title="Domain age" text="Attackers usually register a lookalike domain days before they use it. A domain younger than 30 days adds points." />
      {!d.enabled && (
        <section className="card" style={{ borderColor: "rgba(0, 240, 255, .35)" }}>
          <h2>Domain age checks are off</h2>
          <p className="muted">
            Turning them on looks up each new sender domain in public registration records (RDAP). Only the domain name is sent,
            never the email. To turn it on, add <span className="mono" style={{ color: "#fff" }}>TRUSTGAP_CHECK_DOMAIN=1</span> to{" "}
            <span className="mono" style={{ color: "#fff" }}>backend\.env</span> and restart the server.
          </p>
        </section>
      )}
      <section className="card" aria-labelledby="young-title">
        <h2 id="young-title">Domains younger than {d.young_limit_days} days</h2>
        {d.young.length ? (
          <table className="table">
            <thead><tr><th scope="col">Domain</th><th scope="col" className="right">Age</th><th scope="col"><span className="visually-hidden">Open</span></th></tr></thead>
            <tbody>
              {d.young.map((item) => (
                <tr key={item.domain}>
                  <td className="mono">{item.domain}</td>
                  <td className={`right num${item.days <= 30 ? " risk-high" : ""}`}>{item.days} days</td>
                  <td className="right"><button type="button" className="btn btn-small btn-dark" onClick={() => onInspect(item.last_scan_id)}>Inspect</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <Empty text={d.enabled ? `No young domains among ${d.checked} checked.` : "No domain ages yet."} />
        )}
      </section>
    </>
  );
}
