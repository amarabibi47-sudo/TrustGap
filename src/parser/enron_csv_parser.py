"""
Enron CSV Parser — F1 (Enron corpus)
======================================
Parses the Enron emails.csv into the same structured dict format used
by email_parser.py so the rest of the pipeline can consume both sources
identically.

The Enron corpus is a CSV of raw RFC-2822 message strings.
Standard From/To headers often lack display names; we recover them
from the Enron-specific X-From / X-To headers.

Usage:
    python src/parser/enron_csv_parser.py              # 50,000 emails
    python src/parser/enron_csv_parser.py --limit 1000 # custom limit
"""

import argparse
import json
import os

import pandas as pd
from email import policy
from email.parser import Parser
from email.utils import parseaddr, getaddresses


# ── constants ──────────────────────────────────────────────────────────────
DEFAULT_LIMIT      = 50_000
BATCH_SIZE         = 500
DEFAULT_CSV        = "dataset/original/enron/emails.csv"
DEFAULT_OUTPUT     = "dataset/processed/enron_parsed_sample.json"


# ── parser ─────────────────────────────────────────────────────────────────

def parse_enron_message(message_text: str, file_reference: str) -> dict:
    """Extract useful fields from one raw RFC-2822 Enron message string."""
    message = Parser(policy=policy.default).parsestr(str(message_text))

    # Sender — prefer X-From display name over bare From header
    sender_value = message.get("From", "")
    sender_name, sender_email = parseaddr(sender_value)

    x_from = message.get("X-From", "")
    if x_from:
        x_name, x_email = parseaddr(x_from)
        if x_name:
            sender_name = x_name
        elif not sender_name:
            sender_name = x_from.strip()
        if not sender_email and x_email:
            sender_email = x_email

    # Recipients
    receiver_value = message.get("To", "") or message.get("X-To", "")
    receivers      = getaddresses([receiver_value])

    cc_value       = message.get("Cc", "") or message.get("X-cc", "")
    cc_recipients  = getaddresses([cc_value])

    # Body
    body_part = message.get_body(preferencelist=("plain",))
    body_text = ""
    if body_part is not None:
        try:
            body_text = body_part.get_content()
        except Exception:
            body_text = ""

    return {
        "filename":               str(file_reference),
        "sender_name":            sender_name,
        "sender_email":           sender_email.lower().strip(),
        "receiver_name":          receivers[0][0] if receivers else "",
        "receiver_email":         receivers[0][1].lower().strip() if receivers else "",
        "cc_recipients":          [
            {"name": n, "email": e.lower().strip()}
            for n, e in cc_recipients
        ],
        "reply_to":               message.get("Reply-To", ""),
        "return_path":            message.get("Return-Path", ""),
        "subject":                message.get("Subject", ""),
        "date":                   message.get("Date", ""),
        "message_id":             message.get("Message-ID", ""),
        "in_reply_to":            message.get("In-Reply-To", ""),
        "references":             message.get_all("References", []),
        "authentication_results": message.get_all("Authentication-Results", []),
        "x_from":                 x_from,
        "x_to":                   message.get("X-To", ""),
        "x_folder":               message.get("X-Folder", ""),
        "body":                   body_text,
    }


def process_enron_csv(
    csv_path: str,
    output_path: str,
    limit: int = DEFAULT_LIMIT,
) -> list[dict]:
    """
    Parse up to *limit* records from the Enron CSV in batches.
    Writes output JSON and returns the list of dicts.
    """
    results: list[dict] = []
    errors  = 0
    done    = False

    print(f"Parsing Enron CSV  (limit={limit:,}) …")

    for chunk in pd.read_csv(
        csv_path,
        usecols=["file", "message"],
        chunksize=BATCH_SIZE,
        dtype=str,
    ):
        for _, row in chunk.iterrows():
            if len(results) >= limit:
                done = True
                break
            try:
                results.append(
                    parse_enron_message(row["message"], row["file"])
                )
            except Exception as err:
                errors += 1
                if errors <= 5:
                    print(f"  Parse error ({row['file']}): {err}")

        # Progress every 5,000
        n = len(results)
        if n % 5_000 == 0 and n > 0:
            print(f"  … {n:,} parsed")

        if done:
            break

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, ensure_ascii=False)

    print(f"Done.  Parsed: {len(results):,}   Errors skipped: {errors}")
    print(f"Output: {output_path}")
    return results


# ── CLI ────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Parse Enron emails.csv into structured JSON"
    )
    p.add_argument("--csv",    default=DEFAULT_CSV,    help="Path to emails.csv")
    p.add_argument("--output", default=DEFAULT_OUTPUT, help="Output JSON path")
    p.add_argument("--limit",  type=int, default=DEFAULT_LIMIT,
                   help=f"Max emails to parse (default {DEFAULT_LIMIT:,})")
    return p


if __name__ == "__main__":
    args = build_parser().parse_args()
    process_enron_csv(args.csv, args.output, args.limit)
