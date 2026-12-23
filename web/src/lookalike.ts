// Splits a lookalike domain into the part that matches the trusted domain
// and the part that differs, so the screen can mark exactly what changed.
// silver-rnaple.example vs silver-maple.example -> ["silver-", "rn", "aple.example"]

export interface DomainDiff {
  before: string;
  changed: string;
  after: string;
  // True when characters were removed (nothing to mark, show a caret).
  removed: boolean;
}

export function diffDomain(observed: string, trusted: string): DomainDiff {
  const a = observed.toLowerCase();
  const b = trusted.toLowerCase();

  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;

  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA--;
    endB--;
  }

  return {
    before: observed.slice(0, start),
    changed: observed.slice(start, endA),
    after: observed.slice(endA),
    removed: endA === start && endB > start,
  };
}
