
"""TrustGap F11: Feature-group ablation study.

Uses training data for fitting and validation for comparison.
Does not access the final test split.
Does not overwrite the selected production model.
"""

import json
import joblib
import pandas as pd

from pathlib import Path
from sklearn.base import clone
from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    accuracy_score,
    average_precision_score,
    roc_auc_score,
    confusion_matrix
)

ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "dataset/processed/model_features.csv"
MODEL_PATH = ROOT / "models/best_model.joblib"

OUTPUT_PATH = ROOT / "models/ablation_validation_report.json"

THRESHOLD = 0.50


def get_feature_groups(columns):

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

    for col in columns:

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

    return groups


def calculate_metrics(y_true, probabilities):

    predictions = (
        probabilities >= THRESHOLD
    ).astype(int)

    return {
        "precision": float(
            precision_score(
                y_true, predictions, zero_division=0
            )
        ),
        "recall": float(
            recall_score(
                y_true, predictions, zero_division=0
            )
        ),
        "f1": float(
            f1_score(
                y_true, predictions, zero_division=0
            )
        ),
        "accuracy": float(
            accuracy_score(y_true, predictions)
        ),
        "pr_auc": float(
            average_precision_score(
                y_true, probabilities
            )
        ),
        "roc_auc": float(
            roc_auc_score(
                y_true, probabilities
            )
        ),
        "confusion_matrix": confusion_matrix(
            y_true,
            predictions,
            labels=[0, 1]
        ).tolist()
    }


def main():

    print("\nTRUSTGAP F11 ABLATION STUDY")
    print("=" * 50)

    bundle = joblib.load(MODEL_PATH)

    data = pd.read_csv(DATA_PATH)

    features = bundle["feature_columns"]

    train = data[data["split"] == "train"].copy()

    validation = data[
        data["split"] == "validation"
    ].copy()

    if train.empty or validation.empty:
        raise ValueError("Train or validation split is empty.")

    y_train = train["label"].eq("attack").astype(int)
    y_validation = (
        validation["label"].eq("attack").astype(int)
    )

    if y_train.nunique() != 2 or y_validation.nunique() != 2:
        raise ValueError("Both splits must contain both classes.")

    X_train = train[features].apply(
        pd.to_numeric, errors="coerce"
    )

    X_validation = validation[features].apply(
        pd.to_numeric, errors="coerce"
    )

    groups = get_feature_groups(features)

    print("Selected model:", bundle.get("model_name"))
    print("Training rows:", len(train))
    print("Validation rows:", len(validation))

    print("\nFEATURE GROUP SIZES")

    for name, cols in groups.items():
        print(f"{name}: {len(cols)}")

    experiments = {
        "full_model": list(features)
    }

    for group_name, removed in groups.items():

        remaining = [
            col for col in features
            if col not in removed
        ]

        if remaining:
            experiments[
                f"without_{group_name}"
            ] = remaining

    # Basic metadata excludes all five signal groups.
    signal_features = set()

    for cols in groups.values():
        signal_features.update(cols)

    basic_features = [
        col for col in features
        if col not in signal_features
    ]

    if basic_features:
        experiments["basic_metadata_only"] = basic_features

    report = {
        "study": "F11 feature-group ablation",
        "model_name": bundle.get("model_name"),
        "training_split_only": True,
        "evaluation_split": "validation",
        "test_dataset_used": False,
        "threshold": THRESHOLD,
        "feature_groups": groups,
        "experiments": {}
    }

    for experiment_name, selected_features in experiments.items():

        print(f"\nTraining: {experiment_name}")
        print("Features:", len(selected_features))

        model = clone(bundle["model"])

        model.fit(
            X_train[selected_features],
            y_train
        )

        probabilities = model.predict_proba(
            X_validation[selected_features]
        )[:, 1]

        metrics = calculate_metrics(
            y_validation,
            probabilities
        )

        report["experiments"][experiment_name] = {
            "feature_count": len(selected_features),
            "metrics": metrics
        }

        print(
            "Precision:", round(metrics["precision"], 4),
            "| Recall:", round(metrics["recall"], 4),
            "| F1:", round(metrics["f1"], 4),
            "| PR-AUC:", round(metrics["pr_auc"], 4)
        )

    OUTPUT_PATH.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\n" + "=" * 50)
    print("TRUSTGAP F11 ABLATION COMPLETED")
    print("Report:", OUTPUT_PATH)
    print("Original model was NOT modified.")


if __name__ == "__main__":
    main()
