
"""Build F7 profiles using ONLY Enron training-split messages."""

import argparse
import csv
import json
from pathlib import Path

from src.store.db import Store
from src.writing_style.style_store import (
    ensure_style_schema,
    update_style_profile
)

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_INPUT = (
    ROOT / "dataset" / "processed"
    / "enron_parsed_sample.json"
)

DEFAULT_MANIFEST = (
    ROOT / "dataset" / "processed"
    / "dataset_manifest.csv"
)


def load_train_message_ids(manifest_path):

    allowed = set()

    with open(
        manifest_path,
        "r",
        encoding="utf-8",
        newline=""
    ) as fh:

        reader = csv.DictReader(fh)

        for row in reader:

            if (
                row.get("source") == "enron"
                and row.get("split") == "train"
                and row.get("message_id")
            ):

                allowed.add(
                    row["message_id"].strip()
                )

    if not allowed:

        raise ValueError(
            "No Enron training message IDs found in manifest."
        )

    return allowed


def build_profiles(
    input_path,
    manifest_path,
    db_path=None
):

    input_path = Path(input_path)
    manifest_path = Path(manifest_path)

    if not input_path.exists():
        raise FileNotFoundError(input_path)

    if not manifest_path.exists():
        raise FileNotFoundError(manifest_path)

    allowed_ids = load_train_message_ids(
        manifest_path
    )

    store = (
        Store(db_path)
        if db_path else Store()
    )

    try:

        ensure_style_schema(store.conn)

        with open(
            input_path,
            "r",
            encoding="utf-8"
        ) as fh:

            emails = json.load(fh)

        if not isinstance(emails, list):

            raise ValueError(
                "Expected parsed email JSON list."
            )

        added = 0
        skipped = 0
        outside_train = 0

        for index, email in enumerate(
            emails,
            start=1
        ):

            message_id = (
                email.get("message_id") or ""
            ).strip()

            # Never use validation or test emails here.
            if message_id not in allowed_ids:

                outside_train += 1
                continue

            if update_style_profile(
                store.conn,
                email
            ):

                added += 1

            else:

                skipped += 1

            if index % 1000 == 0:

                store.conn.commit()

                print(
                    f"Scanned {index}/{len(emails)} "
                    f"| Added: {added} "
                    f"| Skipped: {skipped}"
                )

        store.conn.commit()

        profile_rows = store.conn.execute(
            "SELECT profile_json FROM writing_style_profiles"
        ).fetchall()

        eligible = sum(
            json.loads(row[0]).get("total_words", 0) >= 500
            for row in profile_rows
        )

        return {
            "input_emails": len(emails),
            "train_message_ids": len(allowed_ids),
            "profiles_added": added,
            "duplicates_or_empty": skipped,
            "outside_train_split": outside_train,
            "total_profiles": len(profile_rows),
            "eligible_500_word_profiles": eligible
        }

    finally:

        store.close()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT)
    )

    parser.add_argument(
        "--manifest",
        default=str(DEFAULT_MANIFEST)
    )

    parser.add_argument(
        "--db",
        default=None
    )

    args = parser.parse_args()

    result = build_profiles(
        args.input,
        args.manifest,
        args.db
    )

    print("\nTRUSTGAP F7 PROFILE BUILD")
    print("-" * 40)

    for key, value in result.items():

        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
