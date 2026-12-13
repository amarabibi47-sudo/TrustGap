
"""Inspect actual synthetic emails against extracted features."""

import re
import pandas as pd

from pathlib import Path
from src.parser.email_parser import extract_email_data_from_bytes

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "dataset/processed/model_features.csv"
EMAIL_DIR = ROOT / "dataset/generated_train_val"


def main():

    df = pd.read_csv(DATA)

    samples = df[
        (df["split"] == "validation")
        & (df["source"] == "synthetic_train_val")
    ]

    print("\nSYNTHETIC EMAIL RAW-DATA AUDIT")
    print("=" * 60)

    file_index = {
        path.name: path
        for path in EMAIL_DIR.rglob("*.eml")
    }

    for _, row in samples.iterrows():

        filename = row["filename"]
        path = file_index.get(Path(filename).name)

        print("\nFilename:", filename)
        print("Label:", row["label"])
        print("Scenario:", row["scenario"])
        print("Feature subject length:", row["subject_length"])
        print("Feature body words:", row["body_word_count"])

        if path is None:
            print("RAW EMAIL: FILE NOT FOUND")
            continue

        email = extract_email_data_from_bytes(
            path.read_bytes(),
            source_name=path.name
        )

        body = email.get("body", "")
        subject = email.get("subject", "")

        raw_words = len(
            re.findall(r"\b[\w']+\b", body)
        )

        print("Actual subject:", subject)
        print("Actual subject length:", len(subject))
        print("Actual body words:", raw_words)

    print("\nRAW-DATA AUDIT COMPLETED.")


if __name__ == "__main__":
    main()
