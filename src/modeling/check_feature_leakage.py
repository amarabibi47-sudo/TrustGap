
"""TrustGap F11.1: Feature shortcut investigation.

Only training and validation data are inspected.
The final test set is not used.
"""

import joblib
import pandas as pd

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "dataset/processed/model_features.csv"
MODEL = ROOT / "models/best_model.joblib"


def main():

    df = pd.read_csv(DATA)

    bundle = joblib.load(MODEL)

    features = bundle["feature_columns"]

    print("\nTRUSTGAP FEATURE LEAKAGE AUDIT")
    print("=" * 55)

    # 1. Dataset distribution
    print("\nTRAIN / VALIDATION DISTRIBUTION")

    for split in ["train", "validation"]:

        subset = df[df["split"] == split]

        print(f"\n{split.upper()}")

        print(
            subset.groupby(
                ["source", "label"]
            ).size().to_string()
        )

    # 2. Reproduce feature grouping from F11
    groups = {
        "authentication": [],
        "domain_intelligence": [],
        "contact_history": [],
        "behaviour": [],
        "writing_style": []
    }

    behaviour_names = {
        "reply_to_mismatch",
        "reply_to_mismatch_available",
        "reply_to_new_for_sender",
        "reply_to_new_available",
        "unusual_sending_hour",
        "sending_hour",
        "sending_hour_available",
        "new_recipient",
        "new_recipient_available",
        "new_recipients_count",
        "fake_thread_suspected",
        "fake_thread_available",
        "thread_reference_count",
        "payment_language",
        "urgency_language",
        "credential_language"
    }

    history_names = {
        "known_sender",
        "first_time_sender",
        "sender_display_name_seen_before",
        "reply_to_seen_before",
        "recipient_seen_before"
    }

    for col in features:

        if col.startswith("auth_"):
            groups["authentication"].append(col)

        elif (
            col.startswith("lookalike_")
            or col.startswith("domain_age_")
            or col.startswith("sender_domain_")
        ):
            groups["domain_intelligence"].append(col)

        elif (
            col in history_names
            or col.startswith("sender_prior_")
        ):
            groups["contact_history"].append(col)

        elif col.startswith("style_"):
            groups["writing_style"].append(col)

        elif col in behaviour_names:
            groups["behaviour"].append(col)

    signal_features = set()

    for columns in groups.values():
        signal_features.update(columns)

    basic_features = [
        col for col in features
        if col not in signal_features
    ]

    print("\nBASIC METADATA FEATURES")
    print("Count:", len(basic_features))

    for feature in basic_features:
        print("-", feature)

    # 3. Synthetic validation only
    synthetic = df[
        (df["split"] == "validation")
        & (df["source"] == "synthetic_train_val")
    ].copy()

    print("\nSYNTHETIC VALIDATION")
    print("Rows:", len(synthetic))

    print(
        synthetic["label"].value_counts().to_dict()
    )

    if synthetic.empty:
        print("No synthetic validation data found.")
        return

    # 4. Inspect feature distributions
    print("\nFEATURE DISTRIBUTIONS BY LABEL")
    print("-" * 55)

    available = [
        col for col in basic_features
        if col in synthetic.columns
    ]

    numeric = synthetic[available].apply(
        pd.to_numeric, errors="coerce"
    )

    distribution = pd.concat(
        [
            numeric.groupby(
                synthetic["label"]
            ).agg(["min", "max", "mean"])
        ],
        axis=1
    )

    print(distribution.T.to_string())

    # 5. Find individual features with completely
    # separated ranges between the two classes.
    print("\nPOTENTIAL SINGLE-FEATURE SHORTCUTS")
    print("-" * 55)

    legitimate = synthetic[
        synthetic["label"] == "legitimate"
    ]

    attacks = synthetic[
        synthetic["label"] == "attack"
    ]

    found = 0

    for feature in available:

        legit_values = pd.to_numeric(
            legitimate[feature],
            errors="coerce"
        ).dropna()

        attack_values = pd.to_numeric(
            attacks[feature],
            errors="coerce"
        ).dropna()

        if (
            legit_values.empty
            or attack_values.empty
        ):
            continue

        legit_min = legit_values.min()
        legit_max = legit_values.max()

        attack_min = attack_values.min()
        attack_max = attack_values.max()

        separated = (
            legit_max < attack_min
            or attack_max < legit_min
        )

        if separated:

            found += 1

            print(
                f"\n{feature}"
                f"\n  Legitimate range: "
                f"{legit_min} to {legit_max}"
                f"\n  Attack range: "
                f"{attack_min} to {attack_max}"
            )

    if found == 0:
        print("No completely separated individual features found.")

    print("\nTOTAL POTENTIAL SHORTCUT FEATURES:", found)

    print("\nAUDIT COMPLETED.")


if __name__ == "__main__":
    main()
