import { ChangeEvent, useRef, useState } from "react";
import { ApiError, BaselineOutcome, uploadBaseline } from "../api";
import { Icon } from "./Icon";

export function BaselinePage({ onUnauthorized, onChanged }: { onUnauthorized: () => void; onChanged?: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [outcome, setOutcome] = useState<BaselineOutcome | null>(null);
  const [status, setStatus] = useState("");

  async function onFiles(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!files.length) return;
    setStatus(`Uploading ${files.length} email${files.length === 1 ? "" : "s"}…`);
    try {
      setOutcome(await uploadBaseline(files));
      setStatus("");
      onChanged?.();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      else setStatus(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  return (
    <section className="card" aria-labelledby="upload-title">
      <h2 id="upload-title">Upload known emails</h2>
      <p className="muted">
        No mailbox connected, or want to add older mail? Upload .eml files your organization already trusts. TrustGap adds
        their senders to your contacts.
      </p>
      <div className="actions">
        <button className="btn btn-primary" type="button" onClick={() => input.current?.click()}>
          <Icon name="upload" size={16} /> Choose .eml files
        </button>
        {status && <span className="status-line" role="status">{status}</span>}
      </div>
      <input ref={input} type="file" accept=".eml,message/rfc822" multiple className="visually-hidden" onChange={onFiles} tabIndex={-1} aria-hidden="true" />

      {outcome && (
        <>
          <h3 id="baseline-result" style={{ fontSize: 14 }}>Last upload</h3>
          <table className="table">
            <tbody>
              <tr><th scope="row">Files received</th><td className="right num">{outcome.received}</td></tr>
              <tr><th scope="row">Added to history</th><td className="right num">{outcome.added}</td></tr>
              <tr><th scope="row">Already in history</th><td className="right num">{outcome.duplicates}</td></tr>
              <tr><th scope="row">Could not read</th><td className={`right num${outcome.failed.length ? " risk-high" : ""}`}>{outcome.failed.length}</td></tr>
              <tr><th scope="row">Contacts in history</th><td className="right num">{outcome.contacts}</td></tr>
            </tbody>
          </table>
          {outcome.failed.map((item) => (
            <p key={item.filename} className="error">{item.filename}: {item.error}</p>
          ))}
        </>
      )}
    </section>
  );
}
