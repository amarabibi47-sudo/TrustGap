"""
F4 — Lookalike Domain Detector
================================
Detects domains that visually resemble trusted sender domains using:
  1. Damerau-Levenshtein edit distance  (via RapidFuzz)
  2. Homoglyph / confusable-character substitutions
  3. TLD swap detection
  4. Added-word / hyphen variants

Compares every domain observed in the contact baseline against the
manually curated trusted-domains list (dataset/trusted_domains.json).
"""

import json
from pathlib import Path

from rapidfuzz.distance import DamerauLevenshtein
from rapidfuzz import fuzz

# ── project paths ──────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parents[2]

BASELINE_FILE = BASE_DIR / "dataset" / "processed" / "contact_baseline.json"
TRUSTED_FILE  = BASE_DIR / "dataset" / "trusted_domains.json"
OUTPUT_FILE   = BASE_DIR / "dataset" / "processed" / "lookalike_results.json"

# ── thresholds ─────────────────────────────────────────────────────────────
SIMILARITY_THRESHOLD = 85   # token-set ratio minimum to report
MAX_EDIT_DISTANCE    = 3    # Damerau-Levenshtein max to flag

# ── homoglyph table ────────────────────────────────────────────────────────
# Maps each visually-similar Unicode character to its ASCII equivalent.
# Covers the most commonly registered lookalike characters.
HOMOGLYPH_MAP: dict[str, str] = {
    # digits → letters
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s",
    "6": "g", "7": "t", "8": "b",
    # Cyrillic confusables
    "\u0430": "a",  # а → a
    "\u0435": "e",  # е → e
    "\u043e": "o",  # о → o
    "\u0440": "r",  # р → r
    "\u0441": "c",  # с → c
    "\u0445": "x",  # х → x
    "\u0440": "r",
    # Latin look-alikes
    "\u00f6": "o",  # ö → o
    "\u00fc": "u",  # ü → u
    "\u00e4": "a",  # ä → a
    "\u00ec": "i",  # ì → i
    "\u00ed": "i",  # í → i
    "\u00ef": "i",  # ï → i
    "\u00e9": "e",  # é → e
    "\u00e8": "e",  # è → e
    "\u00ea": "e",  # ê → e
    # rn → m lookalike (handled at string level below)
}

COMMON_TLDS = {
    ".com", ".net", ".org", ".co", ".io",
    ".pk", ".com.pk", ".net.pk",
    ".info", ".biz", ".co.uk",
}


def normalise_homoglyphs(text: str) -> str:
    """Replace known confusable characters with their ASCII equivalents."""
    result = []
    for ch in text.lower():
        result.append(HOMOGLYPH_MAP.get(ch, ch))
    # Handle "rn" → "m" substring (common visual trick)
    return "".join(result).replace("rn", "m")


def strip_tld(domain: str) -> str:
    """Remove the public suffix to get the registrable label only."""
    domain = domain.lower().strip().rstrip(".")
    # Handle two-part TLDs (.com.pk, .co.uk)
    for tld in sorted(COMMON_TLDS, key=len, reverse=True):
        if domain.endswith(tld):
            return domain[: -len(tld)]
    # Fallback: strip last label
    return domain.rsplit(".", 1)[0]


def get_tld(domain: str) -> str:
    """Extract the TLD portion of a domain."""
    domain = domain.lower().strip().rstrip(".")
    for tld in sorted(COMMON_TLDS, key=len, reverse=True):
        if domain.endswith(tld):
            return tld
    parts = domain.rsplit(".", 1)
    return "." + parts[-1] if len(parts) > 1 else ""


def calculate_similarity(domain1: str, domain2: str) -> float:
    """
    Composite similarity score (0–100).

    Uses RapidFuzz token_set_ratio on the registrable labels.
    This handles reordered words and extra hyphen-words correctly.
    """
    label1 = strip_tld(domain1).replace("-", " ")
    label2 = strip_tld(domain2).replace("-", " ")
    return round(fuzz.token_set_ratio(label1, label2), 2)


def edit_distance(domain1: str, domain2: str) -> int:
    """Damerau-Levenshtein distance on registrable labels."""
    label1 = strip_tld(domain1)
    label2 = strip_tld(domain2)
    return DamerauLevenshtein.distance(label1, label2)


def homoglyph_match(domain1: str, domain2: str) -> bool:
    """
    Return True if normalising homoglyphs in domain1 makes it
    identical (or near-identical) to domain2's label.
    """
    norm1 = normalise_homoglyphs(strip_tld(domain1))
    norm2 = normalise_homoglyphs(strip_tld(domain2))
    return norm1 == norm2


def tld_swap(domain1: str, domain2: str) -> bool:
    """Return True if the two domains share the same label but differ only in TLD."""
    return (
        strip_tld(domain1) == strip_tld(domain2)
        and get_tld(domain1) != get_tld(domain2)
    )


def build_reason(
    score: float,
    dist: int,
    is_homoglyph: bool,
    is_tld_swap: bool,
    observed: str,
    trusted: str,
) -> str:
    """Build a human-readable reason string."""
    parts = []
    if is_homoglyph:
        parts.append("contains visually confusable characters")
    if is_tld_swap:
        parts.append(f"same name as '{trusted}' but different TLD")
    if dist <= MAX_EDIT_DISTANCE and not is_tld_swap:
        parts.append(f"edit distance {dist} from '{trusted}'")
    if score >= 85 and not parts:
        parts.append(f"{score:.1f}% similar to '{trusted}'")
    return "Domain " + "; ".join(parts) + "." if parts else f"{score:.1f}% similar to '{trusted}'."


def classify_severity(score: float, dist: int, is_homoglyph: bool) -> str:
    if is_homoglyph or dist == 1 or score >= 95:
        return "high_similarity"
    if dist <= 2 or score >= 85:
        return "medium_similarity"
    return "low_similarity"


def load_json(file_path: Path) -> dict | list:
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    with open(file_path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_observed_domains() -> dict[str, set]:
    """Collect all domains seen in the contact baseline."""
    baseline = load_json(BASELINE_FILE)
    domain_senders: dict[str, set] = {}
    for sender_email, details in baseline.items():
        for domain in details.get("domains", []):
            domain = domain.lower().strip()
            if domain:
                domain_senders.setdefault(domain, set())
                domain_senders[domain].add(sender_email)
    return domain_senders


def load_trusted_domains() -> set[str]:
    trusted_data = load_json(TRUSTED_FILE)
    domains = trusted_data.get("trusted_domains", [])
    result = {d.lower().strip() for d in domains if isinstance(d, str) and d.strip()}
    if not result:
        raise ValueError("Trusted domain list is empty.")
    return result


def detect_lookalikes(
    domain_senders: dict[str, set],
    trusted_domains: set[str],
) -> list[dict]:
    """
    Compare every observed domain against every trusted domain.
    A domain is flagged when ANY of the following is true:
      - token_set_ratio similarity >= SIMILARITY_THRESHOLD
      - Damerau-Levenshtein distance <= MAX_EDIT_DISTANCE
      - Homoglyph normalisation produces an identical label
      - TLD swap (same label, different TLD)
    """
    results = []

    for observed, senders in domain_senders.items():
        if observed in trusted_domains:
            continue   # skip — it IS a trusted domain

        for trusted in sorted(trusted_domains):
            score      = calculate_similarity(observed, trusted)
            dist       = edit_distance(observed, trusted)
            is_hg      = homoglyph_match(observed, trusted)
            is_tld_sw  = tld_swap(observed, trusted)

            flagged = (
                score >= SIMILARITY_THRESHOLD
                or dist <= MAX_EDIT_DISTANCE
                or is_hg
                or is_tld_sw
            )

            if not flagged:
                continue

            severity = classify_severity(score, dist, is_hg)
            reason   = build_reason(score, dist, is_hg, is_tld_sw, observed, trusted)

            results.append({
                "observed_domain":  observed,
                "trusted_domain":   trusted,
                "similarity_score": score,
                "edit_distance":    dist,
                "homoglyph_match":  is_hg,
                "tld_swap":         is_tld_sw,
                "severity":         severity,
                "status":           "possible_lookalike",
                "review_required":  True,
                "reason":           reason,
                "senders":          sorted(senders),
            })

    results.sort(key=lambda x: x["similarity_score"], reverse=True)
    return results


def main():
    try:
        domain_senders  = load_observed_domains()
        trusted_domains = load_trusted_domains()
        results         = detect_lookalikes(domain_senders, trusted_domains)

        output = {
            "total_observed_domains":   len(domain_senders),
            "total_trusted_domains":    len(trusted_domains),
            "similarity_threshold":     SIMILARITY_THRESHOLD,
            "max_edit_distance":        MAX_EDIT_DISTANCE,
            "total_possible_lookalikes": len(results),
            "results": results,
        }

        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
            json.dump(output, fh, indent=4)

        print("F4 Lookalike Detection Complete")
        print(f"Observed domains : {len(domain_senders)}")
        print(f"Trusted domains  : {len(trusted_domains)}")
        print(f"Lookalikes found : {len(results)}")
        print()
        for r in results:
            flags = []
            if r["homoglyph_match"]: flags.append("HOMOGLYPH")
            if r["tld_swap"]:        flags.append("TLD-SWAP")
            flags_str = " ".join(flags)
            print(
                f"  {r['observed_domain']:35s} → {r['trusted_domain']:30s} "
                f"score={r['similarity_score']:5.1f}%  "
                f"edit={r['edit_distance']}  "
                f"{flags_str}  [{r['severity']}]"
            )
        print(f"\nOutput: {OUTPUT_FILE}")

    except (FileNotFoundError, ValueError, json.JSONDecodeError) as err:
        print("Error:", err)


if __name__ == "__main__":
    main()
