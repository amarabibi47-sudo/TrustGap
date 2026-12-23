// TrustGap mark: a guilloche seal with a gap, like a broken security seal.
export function Seal({ size = 24 }: { size?: number }) {
  const angles = [0, 30, 60, 90, 120, 150];
  return (
    <svg width={size} height={size} viewBox="-50 -50 100 100" aria-hidden="true" style={{ flex: "none" }}>
      <defs>
        <mask id="tg-gap">
          <rect x="-50" y="-50" width="100" height="100" fill="#fff" />
          <path d="M0 0L50 -17L50 17Z" fill="#000" />
        </mask>
      </defs>
      <g fill="none" stroke="currentColor" strokeWidth="4" mask="url(#tg-gap)">
        <circle r="45" />
        {angles.map((angle) => (
          <ellipse key={angle} rx="39" ry="13" transform={`rotate(${angle})`} />
        ))}
      </g>
    </svg>
  );
}
