
import csv
import json

from src.store.db import Store
from src.writing_style.writing_style_analyzer import clean_email_body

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

email_by_id = {
    (e.get("message_id") or "").strip(): e
    for e in emails
    if e.get("message_id")
}

for sender in sorted(missing):

    sender_rows = [
        r for r in train
        if r.get("sender_email", "").strip().lower() == sender
    ]

    for row in sender_rows:

        mid = (row.get("message_id") or "").strip()
        email = email_by_id.get(mid)

        if not email:
            continue

        body = email.get("body") or ""
        cleaned = clean_email_body(body)

        if cleaned:
            continue

        print("\nSENDER:", sender)
        print("MESSAGE:", mid)
        print("ORIGINAL FIRST LINES:")

        for number, line in enumerate(
            body.splitlines()[:5],
            start=1
        ):
            print(f"{number}: {line[:180]!r}")

store.close()

print("\nInspection completed.")
