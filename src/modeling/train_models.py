
"""Compare TrustGap ML models using train and validation only."""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression

from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[2]

DEFAULT_DATA = (
    ROOT / "dataset" / "processed" / "model_features.csv"
)

DEFAULT_MODEL_DIR = ROOT / "models"

META_COLUMNS = {
    "filename",
    "label",
    "split",
    "source",
    "scenario",
    "contact_group",
    "sender_email",
    "message_id",
}


def calculate_metrics(y_true, probabilities, threshold=0.5):

    y_true = np.asarray(y_true, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)

    predictions = (
        probabilities >= threshold
    ).astype(int)

    result = {
        "threshold": float(threshold),

        "precision": float(
            precision_score(
                y_true,
                predictions,
                zero_division=0
            )
        ),

        "recall": float(
            recall_score(
                y_true,
                predictions,
                zero_division=0
            )
        ),

        "f1": float(
            f1_score(
                y_true,
                predictions,
                zero_division=0
            )
        ),

        "accuracy": float(
            accuracy_score(
                y_true,
                predictions
            )
        ),

        "confusion_matrix": confusion_matrix(
            y_true,
            predictions,
            labels=[0, 1]
        ).tolist()
    }

    if len(np.unique(y_true)) == 2:

        result["roc_auc"] = float(
            roc_auc_score(
                y_true,
                probabilities
            )
        )

        result["pr_auc"] = float(
            average_precision_score(
                y_true,
                probabilities
            )
        )

    else:

        result["roc_auc"] = None
        result["pr_auc"] = None

    return result


def create_models(negative_count, positive_count):

    imbalance = max(
        1.0,
        negative_count / max(positive_count, 1)
    )

    models = {

        "logistic_regression": Pipeline([

            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    add_indicator=True
                )
            ),

            ("scale", StandardScaler()),

            (
                "model",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    solver="liblinear",
                    random_state=42
                )
            )
        ]),

        "random_forest": Pipeline([

            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    add_indicator=True
                )
            ),

            (
                "model",
                RandomForestClassifier(
                    n_estimators=300,
                    min_samples_leaf=2,
                    class_weight="balanced_subsample",
                    random_state=42,
                    n_jobs=-1
                )
            )
        ])
    }

    # XGBoost is optional.

    try:

        from xgboost import XGBClassifier

        models["xgboost"] = Pipeline([

            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    add_indicator=True
                )
            ),

            (
                "model",
                XGBClassifier(
                    n_estimators=350,
                    max_depth=4,
                    learning_rate=0.04,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    reg_lambda=2.0,
                    scale_pos_weight=imbalance,
                    eval_metric="logloss",
                    random_state=42,
                    n_jobs=-1
                )
            )
        ])

    except Exception as error:
        print("XGBoost unavailable:", error)

    # LightGBM is optional.

    try:

        from lightgbm import LGBMClassifier

        models["lightgbm"] = Pipeline([

            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    add_indicator=True
                )
            ),

            (
                "model",
                LGBMClassifier(
                    n_estimators=350,
                    learning_rate=0.04,
                    num_leaves=15,
                    class_weight="balanced",
                    verbosity=-1,
                    random_state=42,
                    n_jobs=-1
                )
            )
        ])

    except Exception as error:
        print("LightGBM unavailable:", error)

    return models


def train_and_compare(
    data_path=DEFAULT_DATA,
    model_dir=DEFAULT_MODEL_DIR
):

    data_path = Path(data_path)
    model_dir = Path(model_dir)

    if not data_path.exists():
        raise FileNotFoundError(data_path)

    df = pd.read_csv(data_path)

    train = df[df["split"] == "train"].copy()

    validation = df[
        df["split"] == "validation"
    ].copy()

    if train.empty or validation.empty:
        raise ValueError(
            "Train and validation data are both required."
        )

    y_train = (
        train["label"].astype(str).str.lower() == "attack"
    ).astype(int)

    y_val = (
        validation["label"].astype(str).str.lower() == "attack"
    ).astype(int)

    if y_train.nunique() < 2:
        raise ValueError(
            "Training data needs both classes."
        )

    if y_val.nunique() < 2:
        raise ValueError(
            "Validation data needs both classes."
        )

    feature_columns = [
        column
        for column in df.columns
        if column not in META_COLUMNS
    ]

    if not feature_columns:
        raise ValueError("No feature columns found.")

    X_train = train[feature_columns].apply(
        pd.to_numeric,
        errors="coerce"
    )

    X_val = validation[feature_columns].apply(
        pd.to_numeric,
        errors="coerce"
    )

    positive_count = int(y_train.sum())

    negative_count = int(
        len(y_train) - positive_count
    )

    models = create_models(
        negative_count,
        positive_count
    )

    results = {}
    fitted = {}

    for name, model in models.items():

        print(f"\nTraining {name} ...")

        try:

            model.fit(X_train, y_train)

            probabilities = model.predict_proba(
                X_val
            )[:, 1]

            overall = calculate_metrics(
                y_val,
                probabilities
            )

            # Separate synthetic validation evaluation.

            synthetic_mask = (
                validation["source"].astype(str)
                == "synthetic_train_val"
            )

            synthetic_metrics = None

            if synthetic_mask.any():

                synthetic_y = y_val.loc[
                    synthetic_mask
                ]

                if synthetic_y.nunique() == 2:

                    synthetic_probabilities = (
                        probabilities[
                            synthetic_mask.to_numpy()
                        ]
                    )

                    synthetic_metrics = calculate_metrics(
                        synthetic_y,
                        synthetic_probabilities
                    )

            results[name] = {

                "validation_overall": overall,

                "validation_synthetic_only": (
                    synthetic_metrics
                )
            }

            fitted[name] = model

            print(
                f"PR-AUC: {overall['pr_auc']:.4f}"
            )

            print(
                f"F1: {overall['f1']:.4f}"
            )

            print(
                f"Recall: {overall['recall']:.4f}"
            )

        except Exception as error:

            print(
                f"{name} failed and was skipped:",
                error
            )

    if not results:
        raise RuntimeError(
            "All model candidates failed."
        )

    # Select model using validation PR-AUC only.

    ranking = sorted(
        results,

        key=lambda name: (
            results[name]["validation_overall"]["pr_auc"]
            if results[name]["validation_overall"]["pr_auc"]
            is not None else -1.0,

            results[name]["validation_overall"]["f1"]
        ),

        reverse=True
    )

    best_name = ranking[0]

    model_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    model_path = model_dir / "best_model.joblib"

    joblib.dump({

        "model_name": best_name,

        "model": fitted[best_name],

        "feature_columns": feature_columns,

        "threshold": 0.5,

        "label_mapping": {
            "legitimate": 0,
            "attack": 1
        },

        "selection_metric": "validation PR-AUC"

    }, model_path)

    report = {

        "training_rows": int(len(train)),

        "training_attack_rows": positive_count,

        "training_legitimate_rows": negative_count,

        "validation_rows": int(len(validation)),

        "validation_attack_rows": int(y_val.sum()),

        "validation_legitimate_rows": int(
            len(y_val) - y_val.sum()
        ),

        "feature_count": len(feature_columns),

        "models": results,

        "ranking": ranking,

        "selected_model": best_name,

        "saved_model": str(model_path),

        "test_policy": (
            "Test split was not used for training or model selection."
        ),

        "calibration_status": (
            "Not calibrated yet. Calibration is the next F8 sub-step."
        )
    }

    report_path = (
        model_dir / "model_comparison.json"
    )

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    (model_dir / "feature_columns.json").write_text(
        json.dumps(feature_columns, indent=2),
        encoding="utf-8"
    )

    return report


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--data",
        default=str(DEFAULT_DATA)
    )

    parser.add_argument(
        "--model-dir",
        default=str(DEFAULT_MODEL_DIR)
    )

    args = parser.parse_args()

    report = train_and_compare(
        args.data,
        args.model_dir
    )

    print("\nTRUSTGAP MODEL COMPARISON")

    print("Selected model:", report["selected_model"])

    print(
        "Report:",
        Path(args.model_dir) / "model_comparison.json"
    )

    print("Model:", report["saved_model"])

    print(
        "\nIMPORTANT: Test dataset has not been evaluated."
    )


if __name__ == "__main__":
    main()
