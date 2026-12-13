"""
TrustGap Pipeline Orchestrator
===============================
Ties together F1 (parsing), F2 (authentication), F3 (contact baseline),
F4 (lookalike detection) and F5 (domain intelligence) into a single
end-to-end run.

Also supports:
  --generate-attacks   Run the synthetic attack generator (v2, Enron-based)
  --f7-gate            Run the F7 gate check (style layer decision)

Usage:
    python src/pipeline/pipeline.py [--input <folder>] [--reset-cache]
    python src/pipeline/pipeline.py --generate-attacks
    python src/pipeline/pipeline.py --f7-gate

The pipeline processes every .eml file in the input folder (default:
dataset/original/test_emails), then writes results to dataset/processed/.
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Resolve project root so this script works from any cwd.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.parser.email_parser import process_email_folder
from src.authentication.auth_checker import process_authentication
from src.contact_baseline.contact_analyzer import get_sender_history
from src.lookalike.lookalike_detector import (
    load_observed_domains,
    load_trusted_domains,
    detect_lookalikes,
)
from src.domain_intelligence.domain_intelligence import (
    analyze_domain,
    load_cache,
    save_cache,
)

PROCESSED_DIR = PROJECT_ROOT / "dataset" / "processed"

# ------------------------------------------------------------------
# Step helpers
# ------------------------------------------------------------------


def step_parse(input_folder: Path) -> list[dict]:
    """F1 — Parse all .eml files in *input_folder*."""
    print("\n[F1] Parsing emails from:", input_folder)
    emails = process_email_folder(str(input_folder))
    print(f"     {len(emails)} emails parsed.")
    return emails


def step_save_parsed(emails: list[dict], output_file: Path) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as fh:
        json.dump(emails, fh, indent=4, ensure_ascii=False)
    print(f"     Saved to {output_file}")


def step_authenticate(parsed_file: Path, auth_file: Path) -> list[dict]:
    """F2 — Extract SPF/DKIM/DMARC from Authentication-Results headers."""
    print("\n[F2] Extracting authentication results …")
    process_authentication(str(parsed_file), str(auth_file))
    with open(auth_file, "r", encoding="utf-8") as fh:
        emails = json.load(fh)
    print(f"     Authentication done for {len(emails)} emails.")
    return emails


def step_contact_baseline(
    emails: list[dict], baseline_file: Path
) -> dict:
    """F3 — Build per-sender contact baseline."""
    print("\n[F3] Building contact baseline …")
    baseline = get_sender_history(emails)
    baseline_file.parent.mkdir(parents=True, exist_ok=True)
    with open(baseline_file, "w", encoding="utf-8") as fh:
        json.dump(baseline, fh, indent=4, ensure_ascii=False)
    print(f"     {len(baseline)} unique senders profiled.")
    print(f"     Saved to {baseline_file}")
    return baseline


def step_lookalike(lookalike_file: Path) -> dict:
    """F4 — Score lookalike domains against the trusted list."""
    print("\n[F4] Running lookalike domain detection …")
    domain_senders = load_observed_domains()
    trusted_domains = load_trusted_domains()
    results = detect_lookalikes(domain_senders, trusted_domains)

    output = {
        "total_observed_domains": len(domain_senders),
        "total_trusted_domains": len(trusted_domains),
        "similarity_threshold": 85,
        "total_possible_lookalikes": len(results),
        "results": results,
    }
    lookalike_file.parent.mkdir(parents=True, exist_ok=True)
    with open(lookalike_file, "w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=4)
    print(f"     {len(results)} possible lookalike(s) found.")
    print(f"     Saved to {lookalike_file}")
    return output


def step_domain_intelligence(
    emails: list[dict], di_file: Path, reset_cache: bool = False
) -> list[dict]:
    """F5 — DNS and RDAP enrichment for every sender domain."""
    print("\n[F5] Running domain intelligence (DNS + RDAP) …")

    cache_file = PROCESSED_DIR / "domain_intelligence_cache.json"
    cache = {} if reset_cache else load_cache()

    # Collect unique authenticated domains from the email list.
    domains = sorted(
        {
            rec.get("authentication", {}).get("authenticated_domain", "")
            for rec in emails
        }
        - {""}
    )
    print(f"     {len(domains)} unique domain(s) to check.")

    results = []
    for domain in domains:
        try:
            result = analyze_domain(domain, cache)
            results.append(result)
        except Exception as exc:
            results.append(
                {"domain": domain, "status": "error", "reason": str(exc)[:200]}
            )

    save_cache(cache)
    di_file.parent.mkdir(parents=True, exist_ok=True)
    with open(di_file, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=4)
    print(f"     Results saved to {di_file}")
    return results


# ------------------------------------------------------------------
# Summary helpers
# ------------------------------------------------------------------


def print_summary(emails, baseline, lookalike_output, di_results):
    """Print a readable pipeline summary to the console."""
    print("\n" + "=" * 60)
    print("TRUSTGAP PIPELINE — OCTOBER RUN SUMMARY")
    print("=" * 60)
    print(f"Emails processed          : {len(emails)}")
    print(f"Unique senders in baseline: {len(baseline)}")
    print(
        f"Lookalike domains flagged : "
        f"{lookalike_output['total_possible_lookalikes']}"
        f" of {lookalike_output['total_observed_domains']} observed"
    )

    # Auth failure counts
    auth_fail = sum(
        1
        for e in emails
        if any(
            e.get("authentication", {}).get(k) not in ("pass", "none", "")
            for k in ("spf", "dkim", "dmarc")
        )
    )
    print(f"Emails with any auth fail : {auth_fail}")

    # Domain intelligence highlights
    aged_domains = [
        r for r in di_results if isinstance(r.get("domain_age_days"), int)
    ]
    new_domains = [r for r in aged_domains if r["domain_age_days"] < 365]
    print(f"Domains with age data     : {len(aged_domains)}")
    print(f"Domains younger than 1 yr : {len(new_domains)}")

    print("\nLookalike hits:")
    for hit in lookalike_output.get("results", []):
        print(
            f"  {hit['observed_domain']:35s}  "
            f"→  {hit['trusted_domain']:30s}  "
            f"{hit['similarity_score']:5.1f}%  [{hit['severity']}]"
        )

    print("\nAll output files in:", PROCESSED_DIR)
    print("=" * 60)


# ------------------------------------------------------------------
# Main
# ------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="TrustGap end-to-end pipeline (F1–F5)"
    )
    parser.add_argument(
        "--input",
        type=str,
        default=str(PROJECT_ROOT / "dataset" / "original" / "test_emails"),
        help="Folder containing .eml files to process (default: test_emails).",
    )
    parser.add_argument(
        "--reset-cache",
        action="store_true",
        help="Ignore the domain intelligence cache and re-query everything.",
    )
    parser.add_argument(
        "--generate-attacks",
        action="store_true",
        help="Run the synthetic attack generator (v2, Enron-based).",
    )
    parser.add_argument(
        "--f7-gate",
        action="store_true",
        help="Run the F7 gate check (style layer November decision).",
    )
    return parser


def main():
    args = build_arg_parser().parse_args()

    # -- Optional side tasks --------------------------------------------------
    if args.generate_attacks:
        print("\n[GEN] Running Synthetic Attack Generator v2 …")
        from src.dataset_generator.synthetic_attack_generator import main as gen_main
        gen_main()
        return

    if args.f7_gate:
        print("\n[F7-GATE] Running F7 gate check …")
        from src.dataset_generator.f7_gate_check import main as gate_main
        gate_main()
        return

    # -- Main pipeline --------------------------------------------------------
    input_folder = Path(args.input)

    if not input_folder.is_dir():
        print(f"Error: input folder not found: {input_folder}")
        sys.exit(1)

    parsed_file   = PROCESSED_DIR / "parsed_emails.json"
    auth_file     = PROCESSED_DIR / "authenticated_emails.json"
    baseline_file = PROCESSED_DIR / "contact_baseline.json"
    lookalike_file = PROCESSED_DIR / "lookalike_results.json"
    di_file       = PROCESSED_DIR / "domain_intelligence_results.json"

    # Run each stage in order.
    emails_raw = step_parse(input_folder)
    step_save_parsed(emails_raw, parsed_file)

    emails_auth    = step_authenticate(parsed_file, auth_file)
    baseline       = step_contact_baseline(emails_auth, baseline_file)
    lookalike_output = step_lookalike(lookalike_file)
    di_results     = step_domain_intelligence(
        emails_auth, di_file, reset_cache=args.reset_cache
    )

    print_summary(emails_auth, baseline, lookalike_output, di_results)


if __name__ == "__main__":
    main()
