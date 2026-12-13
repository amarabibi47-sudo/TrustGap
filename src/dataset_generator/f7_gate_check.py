"""
F7 Gate Check — November Decision Gate
========================================
The build plan says: "End Nov gate — is style (F7) worth building?
Check how often contacts have enough history."

Literature says ≥500 words per contact gives reliable authorship signals.
This script counts how many contacts in the Enron sample meet that threshold
and outputs a recommendation.

Run:
    python src/dataset_generator/f7_gate_check.py
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENRON_FILE   = PROJECT_ROOT / "dataset" / "processed" / "enron_parsed_sample.json"
OUTPUT_FILE  = PROJECT_ROOT / "dataset" / "processed" / "f7_gate_result.json"

WORD_THRESHOLD = 500   # minimum words for a reliable style signal


def main():
    with open(ENRON_FILE, encoding="utf-8") as fh:
        emails = json.load(fh)

    # Accumulate word counts per sender
    word_counts: dict[str, int] = {}
    email_counts: dict[str, int] = {}

    for e in emails:
        sender = e.get("sender_email", "").lower().strip()
        if not sender or "@" not in sender:
            continue
        body  = e.get("body", "") or ""
        words = len(body.split())
        word_counts[sender]  = word_counts.get(sender, 0)  + words
        email_counts[sender] = email_counts.get(sender, 0) + 1

    total_senders   = len(word_counts)
    enough          = {k: v for k, v in word_counts.items() if v >= WORD_THRESHOLD}
    not_enough      = total_senders - len(enough)
    coverage_pct    = round(len(enough) / total_senders * 100, 1) if total_senders else 0

    # Recommendation logic (matches build plan rule)
    if coverage_pct >= 50:
        recommendation = "BUILD"
        reason = (
            f"{coverage_pct}% of senders have ≥{WORD_THRESHOLD} words. "
            "Style layer is worth building (F7 gate: PASS)."
        )
    elif coverage_pct >= 20:
        recommendation = "BUILD_WITH_FALLBACK"
        reason = (
            f"Only {coverage_pct}% of senders have ≥{WORD_THRESHOLD} words. "
            "Build F7 but gate it on history size; fall back to domain+behaviour signals."
        )
    else:
        recommendation = "SKIP"
        reason = (
            f"Only {coverage_pct}% of senders have ≥{WORD_THRESHOLD} words. "
            "F7 style layer would apply too rarely to be useful. "
            "Treat as a null result and report it honestly."
        )

    result = {
        "threshold_words":         WORD_THRESHOLD,
        "total_unique_senders":    total_senders,
        "senders_with_enough":     len(enough),
        "senders_without_enough":  not_enough,
        "coverage_percent":        coverage_pct,
        "recommendation":          recommendation,
        "reason":                  reason,
        "top_senders_by_words": sorted(
            [
                {
                    "sender":      k,
                    "total_words": v,
                    "emails":      email_counts[k],
                }
                for k, v in enough.items()
            ],
            key=lambda x: x["total_words"],
            reverse=True,
        )[:10],
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=4)

    print("F7 Gate Check Results")
    print("=" * 50)
    print(f"Total unique senders : {total_senders}")
    print(f"With ≥{WORD_THRESHOLD} words    : {len(enough)} ({coverage_pct}%)")
    print(f"Without enough       : {not_enough}")
    print(f"\nRecommendation: {recommendation}")
    print(f"Reason: {reason}")
    print(f"\nTop senders by word count:")
    for s in result["top_senders_by_words"]:
        print(f"  {s['sender']:40s}  {s['total_words']:6d} words  ({s['emails']} emails)")
    print(f"\nResult saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
