
import csv
import json

from src.store.db import Store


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


parsed_by_id = {}

for email in emails:

    mid = (email.get("message_id") or "").strip()

    if mid:
        parsed_by_id.setdefault(mid, []).append(email)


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


print("\nF7 MISSING SENDER DIAGNOSTIC")
print("=" * 55)


for sender in sorted(missing):

    sender_rows = [
        row for row in train
        if row.get("sender_email", "").strip().lower() == sender
    ]

    print("\nManifest sender:", sender)

    for row in sender_rows:

        mid = (row.get("message_id") or "").strip()

        matches = parsed_by_id.get(mid, [])

        for email in matches:

            actual_sender = (
                email.get("sender_email") or ""
            ).strip().lower()

            print("Manifest ID:", mid)
            print("Parsed sender:", actual_sender)
            print("Sender matches:", actual_sender == sender)
            print(
                "Body available:",
                bool(email.get("body", "").strip())
            )


store.close()

print("\nDiagnostic completed.")
