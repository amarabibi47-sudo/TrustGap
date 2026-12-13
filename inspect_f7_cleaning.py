
import csv
import json
import re

from src.store.db import Store

from src.writing_style.writing_style_analyzer import (
    clean_email_body,
    WORD_RE
)


with open(
    "dataset/processed/dataset_manifest.csv",
    encoding="utf-8-sig"
) as f:
    rows = list(csv.DictReader(f))

with open(
    "dataset/processed/enron_parsed_sample.json",
    encoding="utf-8"
) as f:
    emails = json.load(f)

train = [
    row for row in rows
    if row["source"] == "enron"
    and row["split"] == "train"
]

store = Store()

stored = {
    row[0].strip().lower()
    for row in store.conn.execute(
        "SELECT sender_email FROM writing_style_profiles"
    )
}

missing = {
    row["sender_email"].strip().lower()
    for row in train
    if row.get("sender_email")
} - stored

email_by_id = {}

for email in emails:
    mid = (email.get("message_id") or "").strip()

    if mid:
        email_by_id.setdefault(mid, []).append(email)

print("\nF7 CLEANING DIAGNOSTIC")
print("=" * 65)

for sender in sorted(missing):

    sender_rows = [
        row for row in train
        if row.get("sender_email", "").strip().lower() == sender
    ]

    print("\nSENDER:", sender)

    for row in sender_rows:

        mid = (row.get("message_id") or "").strip()

        for email in email_by_id.get(mid, []):

            raw = email.get("body") or ""
            cleaned = clean_email_body(raw)

            raw_words = len(WORD_RE.findall(raw))
            clean_words = len(WORD_RE.findall(cleaned))

            unicode_words = len(
                re.findall(r"\b\w+\b", raw)
            )

            lines = raw.splitlines()

            quoted_lines = sum(
                line.strip().startswith(">")
                for line in lines
            )

            stop_line = None

            for number, line in enumerate(lines, 1):

                lower = line.strip().lower()

                if (
                    "-----original message-----" in lower
                    or "begin forwarded message" in lower
                    or "forwarded message" in lower
                    or (
                        lower.startswith("on ")
                        and lower.endswith(" wrote:")
                    )
                ):
                    stop_line = number
                    break

            print(
                "ID:", mid,
                "| Raw words:", raw_words,
                "| Clean words:", clean_words,
                "| Unicode tokens:", unicode_words,
                "| Quoted lines:", quoted_lines,
                "| Stop marker line:", stop_line
            )

store.close()

print("\nDiagnostic completed.")
