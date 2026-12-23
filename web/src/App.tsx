import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  Decision,
  Insights,
  MailboxView,
  Me,
  ScanSummary,
  decide,
  getInsights,
  getToken,
  listMailboxes,
  listScans,
  me,
  setToken,
} from "./api";
import { DECISION_LABEL } from "./format";
import { AssistantDrawer } from "./components/AssistantDrawer";
import { AuditPage } from "./components/AuditPage";
import {
  AuthenticationPage,
  BehaviourPage,
  ContactsPage,
  DomainAgePage,
  IntentPage,
  LookalikePage,
  WritingStylePage,
} from "./components/FeaturePages";
import { Icon, IconName } from "./components/Icon";
import { Login } from "./components/Login";
import { MailboxNotice, MailboxesPage } from "./components/MailboxesPage";
import { MessagesPage } from "./components/MessagesPage";
import { OverviewPage } from "./components/OverviewPage";
import { Seal } from "./components/Seal";
import { ToastItem, Toasts } from "./components/Toasts";

type Page =
  | "overview" | "alerts" | "mailboxes"
  | "lookalike" | "authentication" | "contacts" | "behaviour" | "style" | "intent" | "domain_age"
  | "audit";

const NAV: { title: string; items: { id: Page | "assistant"; label: string; icon: IconName }[] }[] = [
  {
    title: "Monitor",
    items: [
      { id: "overview", label: "Overview", icon: "overview" },
      { id: "alerts", label: "Alerts", icon: "alert" },
      { id: "mailboxes", label: "Mailboxes", icon: "mail" },
    ],
  },
  {
    title: "Detection",
    items: [
      { id: "lookalike", label: "Lookalike domains", icon: "lookalike" },
      { id: "authentication", label: "Authentication", icon: "badge" },
      { id: "contacts", label: "Contacts and baseline", icon: "users" },
      { id: "behaviour", label: "Behaviour", icon: "activity" },
      { id: "style", label: "Writing style", icon: "pen" },
      { id: "intent", label: "Intent", icon: "target" },
      { id: "domain_age", label: "Domain age", icon: "clock" },
    ],
  },
  {
    title: "Tools",
    items: [
      { id: "assistant", label: "AI assistant", icon: "sparkles" },
      { id: "audit", label: "Audit log", icon: "list" },
    ],
  },
];

const POLL_MS = 20000;

// Google sends the browser back to /app/?mailbox=connected (or =error&reason=...).
function readMailboxNotice(): MailboxNotice | null {
  const params = new URLSearchParams(window.location.search);
  const result = params.get("mailbox");
  if (!result) return null;
  window.history.replaceState(null, "", window.location.pathname);
  if (result === "connected") return { kind: "connected", text: "Gmail connected. Learn from the last 60 days first, then check new mail." };
  return { kind: "error", text: params.get("reason") || "Gmail could not be connected. Try again." };
}

function alreadyToasted(id: number) {
  try {
    const key = `trustgap.toasted.${id}`;
    if (sessionStorage.getItem(key)) return true;
    sessionStorage.setItem(key, "1");
  } catch {
    // Without storage the toast may show again after a reload.
  }
  return false;
}

export function App() {
  const [user, setUser] = useState<Me | null>(null);
  const [checking, setChecking] = useState(Boolean(getToken()));
  const [notice] = useState<MailboxNotice | null>(readMailboxNotice);
  const [page, setPage] = useState<Page>(notice ? "mailboxes" : "overview");
  const [search, setSearch] = useState("");
  const [focusId, setFocusId] = useState<number | null>(null);
  const [version, setVersion] = useState(0);
  const [insights, setInsights] = useState<Insights | null>(null);
  const [mailboxes, setMailboxes] = useState<MailboxView[] | null>(null);
  const [recent, setRecent] = useState<ScanSummary[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [assistant, setAssistant] = useState<{ open: boolean; context: ScanSummary | null }>({ open: false, context: null });
  const [menuOpen, setMenuOpen] = useState(false);
  const lastSeenId = useRef<number | null>(null);
  const toastId = useRef(0);

  const loadUser = useCallback(async () => {
    try {
      setUser(await me());
    } catch {
      setToken(null);
      setUser(null);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    if (getToken()) loadUser();
  }, [loadUser]);

  const logOut = useCallback(() => {
    setToken(null);
    setUser(null);
    setPage("overview");
    setInsights(null);
    setMailboxes(null);
    lastSeenId.current = null;
  }, []);

  const pushToast = useCallback((item: Omit<ToastItem, "id">) => {
    toastId.current += 1;
    const next = { ...item, id: toastId.current };
    // One short notice at a time; alerts stack (newest first), at most three.
    setToasts((list) => {
      const alerts = list.filter((toast) => toast.kind === "alert");
      const notes = list.filter((toast) => toast.kind !== "alert");
      return item.kind === "alert" ? [next, ...alerts].slice(0, 3).concat(notes) : [next, ...alerts];
    });
  }, []);

  const dropAlertToasts = useCallback((scanIds: Set<number>) => {
    if (scanIds.size) setToasts((list) => list.filter((toast) => !(toast.scanId != null && scanIds.has(toast.scanId))));
  }, []);

  const notify = useCallback(
    (text: string, kind: "info" | "success" = "info") => pushToast({ kind, title: text }),
    [pushToast],
  );

  // Keeps the dashboard live: numbers, mailboxes and a toast for each new high-risk email.
  const poll = useCallback(async () => {
    try {
      const [nextInsights, boxes, scans] = await Promise.all([getInsights(), listMailboxes(), listScans(30)]);
      setInsights(nextInsights);
      setMailboxes(boxes);
      setRecent(scans.slice(0, 6));
      // An alert that already has a decision no longer needs its toast.
      dropAlertToasts(new Set(scans.filter((scan) => scan.decision).map((scan) => scan.id)));
      const newest = scans.reduce((max, scan) => Math.max(max, scan.id), 0);
      if (lastSeenId.current === null) {
        lastSeenId.current = newest;
        const focus = nextInsights.threat.focus;
        if (focus && focus.risk.level === "high" && !alreadyToasted(focus.id)) {
          pushToast({ kind: "alert", title: "Open high-risk alert", subject: focus.subject, from: focus.sender_email, scanId: focus.id, score: focus.risk.score });
        }
        return;
      }
      const fresh = scans.filter((scan) => scan.id > (lastSeenId.current ?? 0) && scan.risk_level === "high" && !scan.decision);
      lastSeenId.current = Math.max(lastSeenId.current, newest);
      fresh.slice(0, 3).forEach((scan) => {
        alreadyToasted(scan.id);
        pushToast({ kind: "alert", title: "High-risk email detected", subject: scan.subject, from: scan.sender_email, scanId: scan.id, score: scan.risk_score });
      });
      if (fresh.length) setVersion((v) => v + 1);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) logOut();
    }
  }, [logOut, pushToast, dropAlertToasts]);

  useEffect(() => {
    if (!user) return;
    poll();
    const timer = window.setInterval(poll, POLL_MS);
    return () => window.clearInterval(timer);
  }, [user, poll]);

  const changed = useCallback(() => {
    setVersion((v) => v + 1);
    poll();
  }, [poll]);

  const go = useCallback((next: Page | "assistant") => {
    setMenuOpen(false);
    if (next === "assistant") setAssistant({ open: true, context: null });
    else setPage(next);
  }, []);

  const inspect = useCallback((scanId: number) => {
    setFocusId(scanId);
    setPage("alerts");
  }, []);

  const decideAndTell = useCallback(
    async (scanId: number, decision: Decision) => {
      try {
        await decide(scanId, decision);
        dropAlertToasts(new Set([scanId]));
        notify(DECISION_LABEL[decision], "success");
        changed();
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) logOut();
        else notify(err instanceof Error ? err.message : "Could not save the decision.");
      }
    },
    [changed, dropAlertToasts, logOut, notify],
  );

  if (checking) return null;
  if (!user) return <Login onDone={loadUser} />;

  const openAlerts = insights?.totals.needs_decision ?? 0;
  const connected = (mailboxes ?? []).filter((box) => box.status === "connected");
  const pageProps = { insights, onInspect: inspect };

  return (
    <div className="app">
      <aside className={`sidebar${menuOpen ? " open" : ""}`} aria-label="TrustGap">
        <div className="brand">
          <Seal size={26} />
          TrustGap
        </div>
        {NAV.map((group) => (
          <nav key={group.title} className="nav-group" aria-label={group.title}>
            <span className="nav-title">{group.title}</span>
            {group.items.map((item) => (
              <button
                key={item.id}
                type="button"
                className="nav-item"
                aria-current={item.id === page ? "page" : undefined}
                onClick={() => go(item.id)}
              >
                <Icon name={item.icon} size={18} />
                {item.label}
                {item.id === "alerts" && openAlerts > 0 && <span className="nav-badge">{openAlerts}</span>}
              </button>
            ))}
          </nav>
        ))}
        <div className="sidebar-foot">
          <span className="protect">
            <Icon name={connected.length ? "shield" : "shieldAlert"} size={16} />
            {connected.length ? "Protection on" : "No mailbox connected"}
          </span>
          <span className="who">
            <span>{user.email}</span>
            <button type="button" className="icon-btn" aria-label="Log out" title="Log out" onClick={logOut}>
              <Icon name="logout" size={16} />
            </button>
          </span>
        </div>
      </aside>
      {menuOpen && <div className="drawer-backdrop" style={{ zIndex: 54 }} onClick={() => setMenuOpen(false)} />}

      <div className="main">
        <header className="topbar">
          <button type="button" className="icon-btn menu-btn" aria-label="Open menu" onClick={() => setMenuOpen(true)}>
            <Icon name="menu" size={20} />
          </button>
          <div className="mailbar" aria-label="Connected mailboxes">
            <span className="mailbar-label">Mailboxes</span>
            {connected.map((box) => (
              <button key={box.id} type="button" className="chip" onClick={() => go("mailboxes")} title={`${box.email_address}, Gmail, syncing`}>
                <span className="sync-dot" aria-hidden="true" />
                <span className="mono">{box.email_address}</span>
              </button>
            ))}
            {(mailboxes ?? []).filter((box) => box.status !== "connected").map((box) => (
              <button key={box.id} type="button" className="chip" onClick={() => go("mailboxes")}>
                <span className="sync-dot off" aria-hidden="true" />
                <span className="mono">{box.email_address}</span>
                <span className="risk-high" style={{ fontSize: 12 }}>connect again</span>
              </button>
            ))}
            <span className="chip chip-soon" title="Microsoft 365 comes in a later step">Microsoft 365, soon</span>
            <button type="button" className="chip chip-add" onClick={() => go("mailboxes")}>
              <Icon name="plus" size={14} /> {connected.length ? "Add" : "Connect mailbox"}
            </button>
          </div>
          <div className="topbar-right">
            {page === "alerts" && (
              <label className="search">
                <span className="visually-hidden">Search alerts</span>
                <input type="search" placeholder="Search sender or subject" value={search} onChange={(e) => setSearch(e.target.value)} />
              </label>
            )}
          </div>
        </header>

        <div className={`content${page === "alerts" ? " flush" : ""}`}>
          {page === "overview" && (
            <OverviewPage
              insights={insights}
              mailboxes={mailboxes}
              recent={recent}
              onQuarantine={(scan) => decideAndTell(scan.id, "quarantine")}
              onSafe={(scan) => decideAndTell(scan.id, "safe")}
              onInspect={inspect}
              onAsk={(scan) => setAssistant({ open: true, context: scan })}
              onOpen={(target) => go(target)}
            />
          )}
          {page === "alerts" && (
            <MessagesPage
              search={search}
              focusId={focusId}
              version={version}
              onUnauthorized={logOut}
              onOpenBaseline={() => go("contacts")}
              onChanged={changed}
              onAsk={(scan) => setAssistant({ open: true, context: scan })}
              notify={notify}
            />
          )}
          {page === "mailboxes" && <MailboxesPage onUnauthorized={logOut} notify={notify} onChanged={changed} notice={notice} />}
          {page === "lookalike" && <LookalikePage {...pageProps} />}
          {page === "authentication" && <AuthenticationPage {...pageProps} />}
          {page === "contacts" && <ContactsPage {...pageProps} onUnauthorized={logOut} onChanged={changed} />}
          {page === "behaviour" && <BehaviourPage {...pageProps} />}
          {page === "style" && <WritingStylePage {...pageProps} />}
          {page === "intent" && <IntentPage {...pageProps} />}
          {page === "domain_age" && <DomainAgePage {...pageProps} />}
          {page === "audit" && <AuditPage onUnauthorized={logOut} />}
        </div>
      </div>

      {!assistant.open && (
        <button type="button" className="assistant-fab" onClick={() => setAssistant({ open: true, context: null })}>
          <Icon name="sparkles" size={18} /> <span>Ask TrustGap AI</span>
        </button>
      )}
      {assistant.open && (
        <AssistantDrawer
          context={assistant.context}
          onClearContext={() => setAssistant({ open: true, context: null })}
          onClose={() => setAssistant({ open: false, context: null })}
          onUnauthorized={logOut}
        />
      )}

      <Toasts
        items={toasts}
        besideDrawer={assistant.open}
        onClose={(id) => setToasts((list) => list.filter((item) => item.id !== id))}
        onQuarantine={(item) => {
          setToasts((list) => list.filter((t) => t.id !== item.id));
          if (item.scanId != null) decideAndTell(item.scanId, "quarantine");
        }}
        onInspect={(item) => {
          setToasts((list) => list.filter((t) => t.id !== item.id));
          if (item.scanId != null) inspect(item.scanId);
        }}
      />
    </div>
  );
}
