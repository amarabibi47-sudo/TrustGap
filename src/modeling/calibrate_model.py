
"""F8: Calibrate TrustGap model probabilities.

Calibration uses training data only through five-fold CV.
Validation is used for evaluation, never for fitting calibration.
The final test split is not evaluated or used here.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score
)

from src.modeling.risk_levels import assign_risk_level


ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = ROOT / "models" / "best_model.joblib"

DATA_PATH = (
    ROOT / "dataset" / "processed"
    / "model_features.csv"
)

OUTPUT_MODEL = (
    ROOT / "models" / "calibrated_model.joblib"
)

OUTPUT_REPORT = (
    ROOT / "models" / "calibration_report.json"
)

OUTPUT_PREDICTIONS = (
    ROOT / "models" / "validation_risk_predictions.csv"
)

RANDOM_STATE = 42
CV_FOLDS = 5
DECISION_THRESHOLD = 0.50


def load_data():

    bundle = joblib.load(MODEL_PATH)

    if "model" not in bundle:
        raise KeyError("Saved model bundle has no 'model' entry.")

    if "feature_columns" not in bundle:
        raise KeyError(
            "Saved model bundle has no 'feature_columns' entry."
        )

    dataset = pd.read_csv(DATA_PATH)

    feature_columns = bundle["feature_columns"]

    missing = [
        column for column in feature_columns
        if column not in dataset.columns
    ]

    if missing:
        raise ValueError(
            f"Missing model features: {missing}"
        )

    train = dataset[
        dataset["split"] == "train"
    ].copy()

    validation = dataset[
        dataset["split"] == "validation"
    ].copy()

    if train.empty or validation.empty:
        raise ValueError(
            "Training or validation split is empty."
        )

    def prepare(frame):

        X = (
            frame[feature_columns]
            .apply(pd.to_numeric, errors="coerce")
        )

        y = (
            frame["label"]
            .eq("attack")
            .astype(int)
        )

        return X, y

    X_train, y_train = prepare(train)
    X_validation, y_validation = prepare(validation)

    if y_train.value_counts().min() < CV_FOLDS:
        raise ValueError(
            "Not enough examples of each class for 5-fold calibration."
        )

    if y_validation.nunique() != 2:
        raise ValueError(
            "Validation must contain both legitimate and attack emails."
        )

    return (
        bundle,
        train,
        validation,
        X_train,
        y_train,
        X_validation,
        y_validation
    )


def calculate_metrics(y_true, probabilities):

    probabilities = np.clip(
        np.asarray(probabilities),
        1e-15,
        1 - 1e-15
    )

    predictions = (
        probabilities >= DECISION_THRESHOLD
    ).astype(int)

    return {
        "threshold": DECISION_THRESHOLD,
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
        "brier_score": float(
            brier_score_loss(y_true, probabilities)
        ),
        "log_loss": float(
            log_loss(y_true, probabilities, labels=[0, 1])
        ),
        "pr_auc": float(
            average_precision_score(y_true, probabilities)
        ),
        "roc_auc": float(
            roc_auc_score(y_true, probabilities)
        ),
        "confusion_matrix": confusion_matrix(
            y_true,
            predictions,
            labels=[0, 1]
        ).tolist()
    }


def main():

    print("\nTRUSTGAP F8 MODEL CALIBRATION")
    print("=" * 45)

    (
        bundle,
        train,
        validation,
        X_train,
        y_train,
        X_validation,
        y_validation
    ) = load_data()

    base_model = bundle["model"]

    print("Selected model:", bundle.get("model_name"))
    print("Training rows:", len(train))
    print("Validation rows:", len(validation))

    print(
        "Training labels:",
        y_train.value_counts().to_dict()
    )

    cv = StratifiedKFold(
        n_splits=CV_FOLDS,
        shuffle=True,
        random_state=RANDOM_STATE
    )

    # Original model is cloned and refitted within CV.
    # Calibration is learned from out-of-fold training predictions.
    calibrated_model = CalibratedClassifierCV(
        estimator=base_model,
        method="sigmoid",
        cv=cv,
        ensemble=False
    )

    print("\nFitting sigmoid calibration...")

    calibrated_model.fit(
        X_train,
        y_train
    )

    # Evaluate original and calibrated models on validation.
    original_probabilities = (
        base_model.predict_proba(X_validation)[:, 1]
    )

    calibrated_probabilities = (
        calibrated_model.predict_proba(X_validation)[:, 1]
    )

    original_metrics = calculate_metrics(
        y_validation,
        original_probabilities
    )

    calibrated_metrics = calculate_metrics(
        y_validation,
        calibrated_probabilities
    )

    report = {
        "model_name": bundle.get("model_name"),
        "calibration_method": "sigmoid",
        "calibration_folds": CV_FOLDS,
        "calibration_source": "training_split_only",
        "evaluation_source": "validation_split",
        "test_dataset_used": False,
        "risk_bands": {
            "low": "probability < 0.30",
            "medium": "0.30 <= probability < 0.70",
            "high": "probability >= 0.70",
            "status": "provisional"
        },
        "original_validation": original_metrics,
        "calibrated_validation": calibrated_metrics,
        "calibration_improved_brier": (
            calibrated_metrics["brier_score"]
            < original_metrics["brier_score"]
        ),
        "calibration_improved_log_loss": (
            calibrated_metrics["log_loss"]
            < original_metrics["log_loss"]
        )
    }

    # Save separately. Never overwrite best_model.joblib.
    calibrated_bundle = {
        "model": calibrated_model,
        "base_model": base_model,
        "feature_columns": bundle["feature_columns"],
        "model_name": bundle.get("model_name"),
        "threshold": DECISION_THRESHOLD,
        "calibration_method": "sigmoid",
        "calibration_source": "training_split_only",
        "calibration_folds": CV_FOLDS,
        "risk_bands": {
            "medium_threshold": 0.30,
            "high_threshold": 0.70,
            "status": "provisional"
        }
    }

    OUTPUT_MODEL.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    joblib.dump(
        calibrated_bundle,
        OUTPUT_MODEL
    )

    OUTPUT_REPORT.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    # Save metadata and probabilities only, never email bodies.
    predictions = validation[
        ["filename", "label"]
    ].copy()

    predictions["original_probability"] = (
        original_probabilities
    )

    predictions["calibrated_probability"] = (
        calibrated_probabilities
    )

    predictions["risk_level"] = [
        assign_risk_level(p)
        for p in calibrated_probabilities
    ]

    predictions.to_csv(
        OUTPUT_PREDICTIONS,
        index=False
    )

    print("\nORIGINAL VALIDATION METRICS")
    print(json.dumps(original_metrics, indent=2))

    print("\nCALIBRATED VALIDATION METRICS")
    print(json.dumps(calibrated_metrics, indent=2))

    print("\nCALIBRATION CHECK")
    print(
        "Brier improved:",
        report["calibration_improved_brier"]
    )
    print(
        "Log loss improved:",
        report["calibration_improved_log_loss"]
    )

    print("\nSaved calibrated model:", OUTPUT_MODEL)
    print("Saved report:", OUTPUT_REPORT)
    print("Saved risk predictions:", OUTPUT_PREDICTIONS)

    print("\nOriginal best_model.joblib was NOT modified.")


if __name__ == "__main__":
    main()
