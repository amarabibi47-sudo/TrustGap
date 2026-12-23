import { FormEvent, useState } from "react";
import { login, register } from "../api";
import { Seal } from "./Seal";

export function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [organization, setOrganization] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "login") await login(email, password);
      else await register(organization, email, password);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <form className="card login-card" onSubmit={submit}>
        <div className="brand">
          <Seal size={28} />
          TrustGap
        </div>
        <p className="muted">Stops lookalike emails that pass SPF, DKIM and DMARC.</p>
        <div className="tabs" role="tablist" aria-label="Account">
          <button type="button" role="tab" className="tab" aria-selected={mode === "login"} onClick={() => setMode("login")}>
            Log in
          </button>
          <button type="button" role="tab" className="tab" aria-selected={mode === "register"} onClick={() => setMode("register")}>
            Create organization
          </button>
        </div>

        {mode === "register" && (
          <label className="field">
            Organization name
            <input value={organization} onChange={(e) => setOrganization(e.target.value)} required autoComplete="organization" />
          </label>
        )}
        <label className="field">
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" />
        </label>
        <label className="field">
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === "register" ? 10 : undefined}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
        </label>
        {mode === "register" && <span className="dim">At least 10 characters.</span>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Please wait…" : mode === "login" ? "Log in" : "Create organization"}
        </button>
      </form>
    </main>
  );
}
