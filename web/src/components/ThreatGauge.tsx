import type { ThreatLevel } from "../api";
import { Icon } from "./Icon";

const LABEL: Record<ThreatLevel, string> = {
  high: "HIGH RISK",
  medium: "MEDIUM RISK",
  low: "LOW RISK",
  clear: "NO THREATS",
};

const R = 104;
const C = 2 * Math.PI * R;

// The big ring: red and pulsing for high risk, amber for medium, green for low,
// cyan when nothing has been checked yet. The number is the risk score (0-100).
export function ThreatGauge({ level, score, size = "big", detail }: {
  level: ThreatLevel;
  score: number;
  size?: "big" | "small";
  detail?: string;
}) {
  const pulse = level === "high" ? " pulse-fast" : level === "medium" ? " pulse-slow" : "";
  const fill = Math.max(0, Math.min(100, score)) / 100;
  const label = LABEL[level];
  return (
    <div
      className={`gauge tone-${level}${pulse}${size === "small" ? " small" : ""}`}
      role="img"
      aria-label={`${label.toLowerCase()}, score ${score} out of 100${detail ? `, ${detail}` : ""}`}
    >
      <div className="gauge-glow" />
      {pulse && (
        <>
          <div className="ripple" />
          <div className="ripple" />
          <div className="ripple" />
        </>
      )}
      <svg className="ring" viewBox="0 0 240 240" aria-hidden="true">
        <circle className="ring-track" cx="120" cy="120" r={R} fill="none" strokeWidth={size === "small" ? 12 : 10} />
        {fill > 0 && (
          <circle
            className="ring-arc"
            cx="120"
            cy="120"
            r={R}
            fill="none"
            strokeWidth={size === "small" ? 12 : 10}
            strokeLinecap="round"
            strokeDasharray={`${Math.max(fill * C, 6)} ${C}`}
          />
        )}
      </svg>
      <div className="gauge-core">
        {size === "big" && (
          <span className="blink">
            <Icon name={level === "high" || level === "medium" ? "shieldAlert" : "shield"} size={34} />
          </span>
        )}
        <span className="gauge-label blink">{label}</span>
        <span className="gauge-score">
          {score}
          {size === "big" && <small>/100</small>}
        </span>
      </div>
    </div>
  );
}

export function levelTone(level: string) {
  return `tone-${level === "high" || level === "medium" || level === "low" ? level : "clear"}`;
}
