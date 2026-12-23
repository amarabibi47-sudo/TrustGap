import { useEffect, useRef } from "react";
import { Icon } from "./Icon";

export interface ToastItem {
  id: number;
  kind: "alert" | "info" | "success";
  title: string;
  subject?: string;
  from?: string;
  scanId?: number;
  score?: number;
}

interface Props {
  items: ToastItem[];
  besideDrawer?: boolean;
  onClose: (id: number) => void;
  onQuarantine: (item: ToastItem) => void;
  onInspect: (item: ToastItem) => void;
}

const LIFETIME = { alert: 15000, info: 3500, success: 3500 };

export function Toasts({ items, besideDrawer, onClose, onQuarantine, onInspect }: Props) {
  return (
    <div className={`toasts${besideDrawer ? " beside-drawer" : ""}`}>
      {items.map((item) => (
        <Toast key={item.id} item={item} onClose={onClose} onQuarantine={onQuarantine} onInspect={onInspect} />
      ))}
    </div>
  );
}

function Toast({ item, onClose, onQuarantine, onInspect }: { item: ToastItem } & Omit<Props, "items" | "besideDrawer">) {
  const timer = useRef<number | undefined>(undefined);
  const start = () => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => onClose(item.id), LIFETIME[item.kind]);
  };
  useEffect(() => {
    start();
    return () => window.clearTimeout(timer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (item.kind !== "alert") {
    return (
      <div className={`toast toast-simple ${item.kind === "success" ? "tone-low" : "tone-clear"}`} role="status">
        <span className="toast-icon"><Icon name={item.kind === "success" ? "check" : "bell"} size={18} /></span>
        <span className="toast-title">{item.title}</span>
        <button type="button" className="icon-btn" aria-label="Close" onClick={() => onClose(item.id)}>
          <Icon name="close" size={16} />
        </button>
      </div>
    );
  }

  return (
    <div
      className="toast tone-high"
      role="alert"
      onMouseEnter={() => window.clearTimeout(timer.current)}
      onMouseLeave={start}
    >
      <span className="toast-icon"><Icon name="bell" size={18} /></span>
      <div className="toast-body">
        <span className="toast-title">
          {item.title}
          {item.score != null && <small>score {item.score}</small>}
        </span>
        {item.subject && <span className="toast-subject">{item.subject}</span>}
        {item.from && <span className="toast-from">{item.from}</span>}
        <div className="actions">
          <button type="button" className="btn btn-danger btn-small" onClick={() => onQuarantine(item)}>
            <Icon name="quarantine" size={15} /> Quarantine Now
          </button>
          <button type="button" className="btn btn-dark btn-small" onClick={() => onInspect(item)}>
            <Icon name="inspect" size={15} /> Inspect
          </button>
        </div>
      </div>
      <button type="button" className="icon-btn" aria-label="Close" onClick={() => onClose(item.id)}>
        <Icon name="close" size={16} />
      </button>
    </div>
  );
}
