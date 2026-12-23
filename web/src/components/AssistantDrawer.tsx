import { FormEvent, useEffect, useRef, useState } from "react";
import { ApiError, ScanSummary, askAssistant } from "../api";
import { Icon } from "./Icon";

interface Message {
  role: "user" | "ai";
  text: string;
  source?: "llama" | "rules";
  model?: string | null;
}

interface Props {
  context: ScanSummary | null;
  onClearContext: () => void;
  onClose: () => void;
  onUnauthorized: () => void;
}

const ALERT_QUESTIONS = ["Why is this risky?", "What should I do?", "Explain the lookalike domain", "It passed SPF. Why is it still risky?"];
const ORG_QUESTIONS = ["Summarize today's threats", "Which contact is imitated most?", "What should I do first?", "Why do SPF checks miss these emails?"];

export function AssistantDrawer({ context, onClearContext, onClose, onUnauthorized }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [llama, setLlama] = useState<boolean | null>(null);
  const chat = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    input.current?.focus();
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    chat.current?.scrollTo({ top: chat.current.scrollHeight });
  }, [messages, busy]);

  async function send(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setQuestion("");
    setMessages((list) => [...list, { role: "user", text: q }]);
    setBusy(true);
    try {
      const reply = await askAssistant(q, context?.id ?? null);
      setLlama(reply.llama_enabled);
      setMessages((list) => [...list, { role: "ai", text: reply.answer, source: reply.source, model: reply.model }]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      const message = err instanceof Error ? err.message : "The assistant could not answer.";
      setMessages((list) => [...list, { role: "ai", text: message }]);
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    send(question);
  }

  const suggestions = context ? ALERT_QUESTIONS : ORG_QUESTIONS;
  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="assistant-title">
        <div className="drawer-head">
          <Icon name="sparkles" size={22} className="ai" />
          <h2 id="assistant-title">TrustGap AI</h2>
          <span className="source-chip">{llama ? "Local Llama" : "Rules, Llama off"}</span>
          <button type="button" className="icon-btn" style={{ marginLeft: "auto" }} aria-label="Close assistant" onClick={onClose}>
            <Icon name="close" size={18} />
          </button>
        </div>

        {context && (
          <div className="context-chip">
            <span className="muted">About</span>
            <span className="mono">{context.sender_email || "unknown sender"}</span>
            <span className={`level tone-${context.risk_level}`}>{context.risk_score}</span>
            <button type="button" className="icon-btn" style={{ marginLeft: "auto", width: 28, height: 28 }} aria-label="Ask about all mail instead" onClick={onClearContext}>
              <Icon name="close" size={14} />
            </button>
          </div>
        )}

        <div className="chat" ref={chat} aria-live="polite">
          {messages.length === 0 && (
            <div className="msg msg-ai">
              {context
                ? "Ask me about this alert. I answer from what TrustGap found, on this computer. The email is not sent to any online service."
                : "Ask me about your alerts and contacts. I answer from what TrustGap found, on this computer. Open an alert to ask about one email."}
            </div>
          )}
          {messages.map((message, index) => (
            <div key={index} className={`msg msg-${message.role}`}>
              {message.text}
              {message.role === "ai" && message.source && (
                <div className="msg-meta">{message.source === "llama" ? `Local ${message.model ?? "Llama"}` : "From TrustGap's findings"}</div>
              )}
            </div>
          ))}
          {busy && <div className="msg msg-ai">Thinking…</div>}
        </div>

        <div className="suggestions">
          {suggestions.map((text) => (
            <button key={text} type="button" className="suggestion" onClick={() => send(text)} disabled={busy}>
              {text}
            </button>
          ))}
        </div>

        <form className="composer" onSubmit={onSubmit}>
          <label className="visually-hidden" htmlFor="assistant-input">Question</label>
          <textarea
            id="assistant-input"
            ref={input}
            value={question}
            maxLength={500}
            placeholder={context ? "Ask about this alert" : "Ask about your mail"}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                send(question);
              }
            }}
          />
          <button type="submit" className="btn btn-primary" aria-label="Send" disabled={busy || !question.trim()}>
            <Icon name="send" size={18} />
          </button>
        </form>
      </aside>
    </>
  );
}
