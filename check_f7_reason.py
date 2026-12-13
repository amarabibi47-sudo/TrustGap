
import csv
import json
import hashlib

from src.store.db import Store
from src.writing_style.writing_style_analyzer import (
    extract_style_features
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

parsed = {}

for email in emails:
    mid = (email.get("message_id") or "").strip()
    if mid:
        parsed.setdefault(mid, []).append(email)

store = Store()

stored = {
    r[0].lower()
    for r in store.conn.execute(
        "SELECT sender_email FROM writing_style_profiles"
    )
}

train = [
    r for r in rows
    if r["source"] == "enron"
    and r["split"] == "train"
]

missing = {
    r["sender_email"].strip().lower()
    for r in train
    if r.get("sender_email")
} - stored

print("\nF7 SKIPPED EMAIL INVESTIGATION")
print("=" * 60)

for sender in sorted(missing):

    for row in train:

        if row["sender_email"].strip().lower() != sender:
            continue

        mid = (row.get("message_id") or "").strip()

        for email in parsed.get(mid, []):

            body = email.get("body", "")

            features = extract_style_features(body)

            key_source = mid if mid else "|".join([
                email.get("sender_email", ""),
                email.get("date", ""),
                email.get("subject", ""),
                body
            ])

            key = hashlib.sha256(
                key_source.encode("utf-8", errors="replace")
            ).hexdigest()

            existing = store.conn.execute(
                """
                SELECT sender_email, word_count
                FROM writing_style_messages
                WHERE message_key = ?
                """,
                (key,)
            ).fetchone()

            if features["word_count"] == 0:
                reason = "EMPTY AFTER CLEANING"

            elif existing:
                reason = (
                    "DUPLICATE MESSAGE KEY - "
                    f"already owned by {existing[0]}"
                )

            else:
                reason = "NOT INSERTED - INVESTIGATE"

            print("\nSender:", sender)
            print("Message ID:", mid)
            print("Usable words:", features["word_count"])
            print("Database record:", existing)
            print("Reason:", reason)

store.close()

print("\nInvestigation completed.")
