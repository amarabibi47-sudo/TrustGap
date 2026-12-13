
"""TrustGap F10: Independent final test evaluation.

Never fits or modifies any model.
Uses the untouched test split only.
"""

import json
import joblib
import numpy as np
import pandas as pd

from pathlib import Path

from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    accuracy_score,
    average_precision_score,
    roc_auc_score,
    brier_score_loss,
    log_loss,
    confusion_matrix
)

from src.modeling.risk_levels import assign_risk_level


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "dataset/processed/model_features.csv"

ORIGINAL = ROOT / "models/best_model.joblib"

CALIBRATED = ROOT / "models/calibrated_model.joblib"

REPORT = ROOT / "models/final_test_report.json"

PREDICTIONS = ROOT / "models/final_test_predictions.csv"

THRESHOLD = 0.50


def evaluate(y, probabilities):

    probabilities = np.clip(
        probabilities, 1e-15, 1 - 1e-15
    )

    predictions = (
        probabilities >= THRESHOLD
    ).astype(int)

    return {
        "precision": float(
            precision_score(y, predictions, zero_division=0)
        ),
        "recall": float(
            recall_score(y, predictions, zero_division=0)
        ),
        "f1": float(
            f1_score(y, predictions, zero_division=0)
        ),
        "accuracy": float(
            accuracy_score(y, predictions)
        ),
        "pr_auc": float(
            average_precision_score(y, probabilities)
        ),
        "roc_auc": float(
            roc_auc_score(y, probabilities)
        ) if len(set(y)) == 2 else None,
        "brier_score": float(
            brier_score_loss(y, probabilities)
        ),
        "log_loss": float(
            log_loss(y, probabilities, labels=[0, 1])
        ),
        "confusion_matrix": confusion_matrix(
            y, predictions, labels=[0, 1]
        ).tolist()
    }


def main():

    print("\nTRUSTGAP F10 FINAL TEST")
    print("=" * 45)

    data = pd.read_csv(DATA)

    test = data[data["split"] == "test"].copy()

    if test.empty:
        raise ValueError("Test dataset is empty.")

    y = test["label"].eq("attack").astype(int)

    original = joblib.load(ORIGINAL)
    calibrated = joblib.load(CALIBRATED)

    features = original["feature_columns"]

    if features != calibrated["feature_columns"]:
        raise ValueError("Model feature columns do not match.")

    X = (
        test[features]
        .apply(pd.to_numeric, errors="coerce")
    )

    if X.isna().any().any():
        raise ValueError("Missing feature values in test data.")

    original_prob = original["model"].predict_proba(X)[:, 1]

    calibrated_prob = (
        calibrated["model"].predict_proba(X)[:, 1]
    )

    report = {
        "evaluation": "independent_test",
        "test_rows": len(test),
        "test_labels": {
            "legitimate": int((y == 0).sum()),
            "attack": int((y == 1).sum())
        },
        "threshold": THRESHOLD,
        "test_used_for_training": False,
        "original_model": evaluate(y, original_prob),
        "calibrated_model": evaluate(y, calibrated_prob),
        "source_breakdown": {}
    }

    # Source is used for diagnostic reporting only,
    # never as a model feature.
    if "source" in test.columns:

        for source, group in test.groupby("source"):

            indices = group.index
            positions = test.index.get_indexer(indices)

            report["source_breakdown"][str(source)] = {
                "rows": len(group),
                "labels": group["label"].value_counts().to_dict(),
                "original_model": evaluate(
                    y.iloc[positions],
                    original_prob[positions]
                ),
                "calibrated_model": evaluate(
                    y.iloc[positions],
                    calibrated_prob[positions]
                )
            }

    predictions = test[
        ["filename", "label", "source"]
    ].copy() if "source" in test.columns else test[
        ["filename", "label"]
    ].copy()

    predictions["original_probability"] = original_prob
    predictions["calibrated_probability"] = calibrated_prob

    predictions["risk_level"] = [
        assign_risk_level(p)
        for p in calibrated_prob
    ]

    REPORT.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    predictions.to_csv(PREDICTIONS, index=False)

    print("\nORIGINAL MODEL")
    print(json.dumps(report["original_model"], indent=2))

    print("\nCALIBRATED MODEL")
    print(json.dumps(report["calibrated_model"], indent=2))

    print("\nSOURCE BREAKDOWN")
    print(json.dumps(report["source_breakdown"], indent=2))

    print("\nSaved:", REPORT)
    print("Saved:", PREDICTIONS)

    print("\nF10 TEST EVALUATION COMPLETED.")


if __name__ == "__main__":
    main()
