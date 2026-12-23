import { useEffect, useState } from "react";
import { ApiError, AuditEntry, auditLog } from "../api";
import { fullTime } from "../format";

const ACTION_LABEL: Record<string, string> = {
  "organization.created": "Created the organization",
  "user.login": "Logged in",
  "baseline.imported": "Uploaded baseline emails",
  "scan.created": "Scanned an email",
  "scan.decision": "Made a decision",
  "mailbox.connected": "Connected a mailbox",
  "mailbox.baseline": "Learned from a mailbox",
  "mailbox.scanned": "Checked new mail",
  "mailbox.removed": "Disconnected a mailbox",
};

function describe(entry: AuditEntry): string {
  const details = entry.details ?? {};
  if (entry.action === "scan.created") return `Scan ${entry.target}, ${details.risk_level ?? ""} risk`;
  if (entry.action === "scan.decision") return `Scan ${entry.target}: ${details.decision ?? ""}`;
  if (entry.action === "baseline.imported") return `${details.added ?? 0} added`;
  if (entry.action === "mailbox.connected" || entry.action === "mailbox.removed") return String(details.email ?? "");
  if (entry.action === "mailbox.baseline") return `${details.added ?? 0} learned`;
  if (entry.action === "mailbox.scanned") return `${details.scanned ?? 0} checked, ${details.high ?? 0} high`;
  return "";
}

export function AuditPage({ onUnauthorized }: { onUnauthorized: () => void }) {
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    auditLog()
      .then(setEntries)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) onUnauthorized();
        else setError(err instanceof Error ? err.message : "Could not load the audit log.");
      });
  }, [onUnauthorized]);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Audit log</h1>
          <p>Every login, upload, scan, mailbox action and decision in your organization, newest first.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {entries === null && !error && <p className="muted">Loading…</p>}
      {entries && (
        <div className="card table-wrap">
          <table className="table" style={{ minWidth: 640 }}>
            <thead>
              <tr>
                <th scope="col" style={{ width: "24%" }}>When</th>
                <th scope="col" style={{ width: "26%" }}>Who</th>
                <th scope="col" style={{ width: "26%" }}>What</th>
                <th scope="col" style={{ width: "24%" }}>Detail</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry, index) => (
                <tr key={`${entry.at}-${index}`}>
                  <td className="dim">{fullTime(entry.at)}</td>
                  <td className="mono" style={{ fontSize: 13 }}>{entry.user ?? "Unknown"}</td>
                  <td>{ACTION_LABEL[entry.action] ?? entry.action}</td>
                  <td className="muted">{describe(entry)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
