
"""Build numeric F1-F7 training features from the existing manifest."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

from src.parser.email_parser import extract_email_data_from_bytes
from src.modeling.feature_builder import build_feature_vector
from src.writing_style.writing_style_analyzer import (
    new_profile,
    update_profile
)

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MANIFEST = (
    ROOT / "dataset" / "processed" / "dataset_manifest.csv"
)

DEFAULT_ENRON = (
    ROOT / "dataset" / "processed" / "enron_parsed_sample.json"
)

DEFAULT_OUTPUT = (
    ROOT / "dataset" / "processed" / "model_features.csv"
)

META_COLUMNS = [
    "filename",
    "label",
    "split",
    "source",
    "scenario",
    "contact_group",
    "sender_email",
    "message_id"
]


def norm(value):
    return str(value or "").strip().lower()


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def date_key(value):

    if not value:
        return datetime.min

    try:
        parsed = parsedate_to_datetime(str(value))

        if parsed.tzinfo is not None:
            parsed = parsed.replace(tzinfo=None)

        return parsed

    except Exception:
        return datetime.min


def load_enron_lookup(path):

    records = load_json(path)

    by_id = {}
    by_filename = {}

    for item in records:

        mid = norm(item.get("message_id"))
        filename = norm(item.get("filename"))

        if mid:
            by_id[mid] = item

        if filename:
            by_filename[filename] = item

    return by_id, by_filename


def load_email(row, enron_by_id, enron_by_filename):

    if row.get("source") == "enron":

        record = enron_by_id.get(
            norm(row.get("message_id"))
        )

        if record is None:
            record = enron_by_filename.get(
                norm(row.get("filename"))
            )

        if record is None:
            raise FileNotFoundError(
                "Could not match Enron email: "
                f"{row.get('filename')}"
            )

        email = dict(record)

    else:

        relative = str(row.get("file_path") or "").strip()

        if not relative:
            raise FileNotFoundError(
                f"No file_path for {row.get('filename')}"
            )

        path = Path(relative)

        if not path.is_absolute():
            path = ROOT / path

        if not path.exists():
            raise FileNotFoundError(
                f"Synthetic email missing: {path}"
            )

        email = extract_email_data_from_bytes(
            path.read_bytes(),
            source_name=path.name
        )

    email.setdefault("filename", row.get("filename", ""))
    email.setdefault("message_id", row.get("message_id", ""))

    if not email.get("sender_email"):
        email["sender_email"] = row.get("sender_email", "")

    return email


def new_history():

    return {
        "sender_name": "",
        "sender_email": "",
        "message_count": 0,
        "domains": [],
        "display_names": [],
        "reply_to_addresses": [],
        "sending_hours": [],
        "recipients": [],
        "first_seen": None,
        "last_seen": None,
        "message_ids": []
    }


def add_legitimate_to_history(history, email):

    from email.utils import parseaddr
    from src.contact_baseline.contact_analyzer import get_email_domain

    sender = norm(email.get("sender_email"))

    if not sender:
        return history

    if history is None:
        history = new_history()

    name = str(email.get("sender_name") or "").strip()

    domain = get_email_domain(sender)

    reply_to = (
        parseaddr(str(email.get("reply_to") or ""))[1]
        or ""
    ).strip().lower()

    mid = norm(email.get("message_id"))

    history["sender_name"] = name or history["sender_name"]
    history["sender_email"] = sender
    history["message_count"] += 1

    if domain and domain not in history["domains"]:
        history["domains"].append(domain)

    if name and name not in history["display_names"]:
        history["display_names"].append(name)

    if reply_to and reply_to not in history["reply_to_addresses"]:
        history["reply_to_addresses"].append(reply_to)

    recipients = []

    if email.get("receiver_email"):
        recipients.append(norm(email["receiver_email"]))

    for item in email.get("cc_recipients") or []:

        if isinstance(item, dict):
            recipients.append(norm(item.get("email")))

        elif isinstance(item, (list, tuple)) and len(item) > 1:
            recipients.append(norm(item[1]))

    for recipient in recipients:

        if recipient and recipient not in history["recipients"]:
            history["recipients"].append(recipient)

    if mid and mid not in history["message_ids"]:
        history["message_ids"].append(mid)

    parsed = date_key(email.get("date"))

    if parsed != datetime.min:

        iso = parsed.isoformat()

        if (
            history["first_seen"] is None
            or iso < history["first_seen"]
        ):
            history["first_seen"] = iso

        if (
            history["last_seen"] is None
            or iso > history["last_seen"]
        ):
            history["last_seen"] = iso

        history["sending_hours"].append(parsed.hour)

    return history


def build_features(
    manifest_path=DEFAULT_MANIFEST,
    enron_path=DEFAULT_ENRON,
    output_path=DEFAULT_OUTPUT
):

    manifest_path = Path(manifest_path)
    enron_path = Path(enron_path)
    output_path = Path(output_path)

    if not manifest_path.exists():
        raise FileNotFoundError(manifest_path)

    if not enron_path.exists():
        raise FileNotFoundError(enron_path)

    with open(
        manifest_path,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as fh:
        manifest_rows = list(csv.DictReader(fh))

    if not manifest_rows:
        raise ValueError("Manifest is empty.")

    enron_by_id, enron_by_filename = load_enron_lookup(
        enron_path
    )

    prepared = []

    for row in manifest_rows:

        label = norm(row.get("label"))
        split = norm(row.get("split"))

        if label not in {"attack", "legitimate"}:
            raise ValueError(f"Invalid label: {label}")

        if split not in {"train", "validation", "test"}:
            raise ValueError(f"Invalid split: {split}")

        email = load_email(
            row,
            enron_by_id,
            enron_by_filename
        )

        group = norm(
            row.get("contact_group")
            or row.get("sender_email")
        )

        prepared.append({
            "row": row,
            "email": email,
            "group": group
        })

    split_order = {
        "train": 0,
        "validation": 1,
        "test": 2
    }

    prepared.sort(
        key=lambda item: (
            split_order[norm(item["row"].get("split"))],
            item["group"],
            date_key(item["email"].get("date")),
            str(item["row"].get("filename", ""))
        )
    )

    sender_histories = defaultdict(dict)
    style_profiles = defaultdict(dict)
    known_ids = defaultdict(set)

    output_rows = []

    for item in prepared:

        row = item["row"]
        email = item["email"]
        group = item["group"]

        split = norm(row["split"])
        label = norm(row["label"])

        sender = norm(email.get("sender_email"))

        history = sender_histories[split].get(sender)

        known_domains = {
            domain
            for h in sender_histories[split].values()
            for domain in h.get("domains", [])
        }

        trusted_domains = {
            domain
            for h in sender_histories[split].values()
            if h.get("message_count", 0) >= 3
            for domain in h.get("domains", [])
        }

        style_profile = style_profiles[split].get(group)

        features = build_feature_vector(
            email=email,
            history=history,
            known_domains=known_domains,
            trusted_domains=trusted_domains,
            known_message_ids=known_ids[split],
            style_profile=style_profile,
            domain_info=None
        )

        metadata = {
            "filename": row.get("filename", ""),
            "label": label,
            "split": split,
            "source": row.get("source", ""),
            "scenario": row.get("scenario", ""),
            "contact_group": group,
            "sender_email": sender,
            "message_id": str(
                email.get("message_id")
                or row.get("message_id")
                or ""
            )
        }

        output_rows.append({
            **metadata,
            **features
        })

        # Only legitimate messages update histories.

        if label == "legitimate":

            sender_histories[split][sender] = (
                add_legitimate_to_history(
                    history,
                    email
                )
            )

            body = str(email.get("body") or "")

            current_profile = (
                style_profiles[split].get(group)
                or new_profile()
            )

            style_profiles[split][group] = update_profile(
                current_profile,
                body
            )

            mid = norm(email.get("message_id"))

            if mid:
                known_ids[split].add(mid)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    columns = META_COLUMNS + [
        key
        for key in output_rows[0].keys()
        if key not in META_COLUMNS
    ]

    with open(
        output_path,
        "w",
        encoding="utf-8",
        newline=""
    ) as fh:

        writer = csv.DictWriter(
            fh,
            fieldnames=columns
        )

        writer.writeheader()
        writer.writerows(output_rows)

    summary = defaultdict(Counter)

    for item in output_rows:
        summary[item["split"]][item["label"]] += 1

    return {
        "rows": len(output_rows),
        "counts": {
            key: dict(value)
            for key, value in summary.items()
        },
        "features": len(columns) - len(META_COLUMNS),
        "output": str(output_path)
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--manifest",
        default=str(DEFAULT_MANIFEST)
    )

    parser.add_argument(
        "--enron",
        default=str(DEFAULT_ENRON)
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT)
    )

    args = parser.parse_args()

    result = build_features(
        args.manifest,
        args.enron,
        args.output
    )

    print("\nTRUSTGAP F1-F7 FEATURE DATASET")
    print("Rows:", result["rows"])
    print("Numeric features:", result["features"])

    for split in ("train", "validation", "test"):
        print(
            f"{split}: "
            f"{result['counts'].get(split, {})}"
        )

    print("Saved:", result["output"])
    print("Raw email bodies were not saved.")


if __name__ == "__main__":
    main()
