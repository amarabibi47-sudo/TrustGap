
"""F9: SHAP-based explanations for TrustGap.

Uses the trained model pipeline and training-only background data.
Raw email bodies are never loaded or stored by this module.
"""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MODEL = ROOT / "models" / "best_model.joblib"
DEFAULT_DATA = ROOT / "dataset" / "processed" / "model_features.csv"


def _numeric_frame(data, columns):
    """Keep only model features and convert them to numeric values."""
    return (
        data.reindex(columns=columns)
        .apply(pd.to_numeric, errors="coerce")
    )


def _positive_class_values(values):
    """Handle SHAP output from binary classifiers across SHAP versions."""

    if isinstance(values, list):
        values = values[1] if len(values) > 1 else values[0]

    values = np.asarray(values)

    if values.ndim == 3:
        if values.shape[-1] > 1:
            values = values[:, :, 1]
        elif values.shape[0] > 1:
            values = values[1]

    if values.ndim == 2:
        values = values[0]

    return np.asarray(values, dtype=float).reshape(-1)


def _positive_base_value(values):
    """Extract the base value for the attack class."""

    if isinstance(values, list):
        values = values[1] if len(values) > 1 else values[0]

    values = np.asarray(values)

    if values.ndim == 0:
        return float(values)

    if values.shape[-1] > 1:
        return float(values.reshape(-1, values.shape[-1])[0, 1])

    return float(values.reshape(-1)[0])


def _run_explainer(explainer, data):
    """Support both modern and older SHAP explainer interfaces."""

    try:
        return explainer(data)
    except (AttributeError, TypeError):
        return explainer.shap_values(data)


def explain_row(
    row,
    model_path=DEFAULT_MODEL,
    data_path=DEFAULT_DATA,
    background_size=80,
    top_n=12
):
    """Explain one feature row using the saved TrustGap model."""

    try:
        import shap
    except ImportError as error:
        raise RuntimeError(
            "SHAP is not installed. Run: python -m pip install shap"
        ) from error

    model_path = Path(model_path)
    data_path = Path(data_path)

    if not model_path.exists():
        raise FileNotFoundError(model_path)

    if not data_path.exists():
        raise FileNotFoundError(data_path)

    bundle = joblib.load(model_path)

    pipeline = bundle["model"]
    feature_columns = bundle["feature_columns"]

    model_name = bundle.get("model_name", "unknown")
    threshold = float(bundle.get("threshold", 0.5))

    dataset = pd.read_csv(data_path)

    # Background data MUST come from training only.
    background = dataset[
        dataset["split"].astype(str) == "train"
    ].copy()

    if background.empty:
        raise ValueError("No training background rows available.")

    background = background.sample(
        n=min(background_size, len(background)),
        random_state=42
    )

    background_raw = _numeric_frame(
        background,
        feature_columns
    )

    row_df = _numeric_frame(
        pd.DataFrame([row]),
        feature_columns
    )

    # Obtain the fitted preprocessing pipeline.
    steps = pipeline.named_steps

    imputer = steps.get("imputer")
    scaler = steps.get("scale")
    estimator = steps.get("model")

    if estimator is None:
        raise ValueError("Classifier not found in model pipeline.")

    if imputer is not None:
        background_transformed = imputer.transform(
            background_raw
        )
        row_transformed = imputer.transform(row_df)

        try:
            feature_names = list(
                imputer.get_feature_names_out(feature_columns)
            )
        except Exception:
            feature_names = list(feature_columns)

    else:
        background_transformed = background_raw.to_numpy()
        row_transformed = row_df.to_numpy()
        feature_names = list(feature_columns)

    background_transformed = np.asarray(
        background_transformed
    )

    row_transformed = np.asarray(
        row_transformed
    )

    # Predict using the complete original pipeline.
    probability = float(
        pipeline.predict_proba(row_df)[0, 1]
    )

    if scaler is not None:

        # Logistic Regression: explain log-odds contributions.
        background_model = scaler.transform(
            background_transformed
        )

        row_model = scaler.transform(
            row_transformed
        )

        explainer = shap.LinearExplainer(
            estimator,
            background_model
        )

        explanation = _run_explainer(
            explainer,
            row_model
        )

        output_scale = "log_odds"

    elif hasattr(estimator, "feature_importances_"):

        # Random Forest / supported tree models:
        # explain contributions to attack probability.
        explainer = shap.TreeExplainer(
            estimator,
            data=background_transformed,
            feature_perturbation="interventional",
            model_output="probability"
        )

        explanation = _run_explainer(
            explainer,
            row_transformed
        )

        output_scale = "probability"

    else:

        # Generic fallback for supported classifiers.
        masker = shap.maskers.Independent(
            background_raw,
            max_samples=min(background_size, len(background_raw))
        )

        def predict_attack_probability(values):
            frame = pd.DataFrame(
                values,
                columns=feature_columns
            )
            return pipeline.predict_proba(frame)[:, 1]

        explainer = shap.Explainer(
            predict_attack_probability,
            masker,
            algorithm="permutation"
        )

        explanation = explainer(
            row_df,
            max_evals=2 * len(feature_columns) + 1
        )

        output_scale = "probability"

    shap_values = _positive_class_values(
        explanation.values
    )

    base_value = _positive_base_value(
        explanation.base_values
    )

    if len(shap_values) != len(feature_names):
        raise ValueError(
            "SHAP feature count does not match transformed model features."
        )

    contributions = []

    for name, value in zip(feature_names, shap_values):

        contributions.append({
            "feature": str(name),
            "value": float(value),
            "direction": (
                "increases_attack_score"
                if value > 0
                else "reduces_attack_score"
                if value < 0
                else "neutral"
            )
        })

    contributions.sort(
        key=lambda item: abs(item["value"]),
        reverse=True
    )

    return {
        "model_name": model_name,
        "prediction_probability": probability,
        "prediction_label": (
            "attack"
            if probability >= threshold
            else "legitimate"
        ),
        "threshold": threshold,
        "output_scale": output_scale,
        "base_value": base_value,
        "feature_contributions": contributions[:top_n],
        "background_source": "train",
        "background_rows": len(background),
        "calibration_status": "not_calibrated",
        "explanation_method": "SHAP"
    }


def main():

    parser = argparse.ArgumentParser(
        description="Explain a TrustGap model prediction using SHAP."
    )

    parser.add_argument(
        "--split",
        choices=["train", "validation"],
        default="validation"
    )

    parser.add_argument(
        "--label",
        choices=["attack", "legitimate"],
        default="attack"
    )

    parser.add_argument(
        "--index",
        type=int,
        default=0
    )

    args = parser.parse_args()

    dataset = pd.read_csv(DEFAULT_DATA)

    selected = dataset[
        (dataset["split"] == args.split)
        & (dataset["label"] == args.label)
    ]

    if args.index < 0 or args.index >= len(selected):
        raise ValueError(
            f"Index out of range. Available rows: {len(selected)}"
        )

    row = selected.iloc[args.index]

    result = explain_row(row)

    from src.explainability.explanation_templates import (
        build_human_explanation
    )

    human_result = build_human_explanation(result)

    print("\nTRUSTGAP SHAP EXPLANATION")
    print("-" * 45)

    print(
        json.dumps(
            human_result,
            indent=2,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
