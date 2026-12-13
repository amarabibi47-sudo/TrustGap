"""Connect TrustGap desktop UI with the actual analysis engine."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import joblib
import pandas as pd

from src.engine.engine import analyze_email_store
from src.explainability.shap_explainer import explain_row
from src.modeling.feature_builder import build_feature_vector
from src.modeling.risk_levels import assign_risk_level
from src.parser.email_parser import extract_email_data_from_bytes
from src.store.db import Store, build_from_json

from src.writing_style.style_store import (
    get_style_profile,
    update_style_profile
)


MODEL_PATH = ROOT / "models" / "best_model.joblib"

FEATURE_DATA_PATH = (
    ROOT / "dataset" / "processed" / "model_features.csv"
)

ENRON_HISTORY_PATH = (
    ROOT / "dataset" / "processed" / "enron_parsed_sample.json"
)


def seed_history(store):

    """Build local sender and writing-style history."""

    if store.count_messages() > 0:
        return 0

    if not ENRON_HISTORY_PATH.exists():
        return 0

    with open(
        ENRON_HISTORY_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        emails = json.load(file)

    _, added = build_from_json(
        ENRON_HISTORY_PATH,
        store=store
    )

    # Only numerical writing-style statistics are stored.
    # Raw email bodies are not retained in style profiles.

    for email in emails:

        try:
            update_style_profile(
                store.conn,
                email
            )

        except Exception:
            continue

    store.conn.commit()

    return added


def get_attack_probability(pipeline, frame):

    probabilities = pipeline.predict_proba(frame)[0]

    classes = list(
        getattr(pipeline, "classes_", [0, 1])
    )

    if 1 in classes:
        index = classes.index(1)
    else:
        index = len(probabilities) - 1

    return float(probabilities[index])


def analyze_email_file(
    file_path,
    enable_domain=True
):

    """Run TrustGap F1-F9 and ML analysis."""

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Email file not found: {file_path}"
        )

    if file_path.suffix.lower() != ".eml":
        raise ValueError(
            "Please select an .eml email file."
        )

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Trained model not found: {MODEL_PATH}"
        )

    raw_bytes = file_path.read_bytes()

    store = Store()

    try:

        seeded_rows = seed_history(store)

        # F1-F7: Actual existing TrustGap engine.

        result = analyze_email_store(
            raw_bytes=raw_bytes,
            store=store,
            check_domain=bool(enable_domain),
            source_name=file_path.name,
            save=False
        )

        # Parse email for numerical ML features.

        email = extract_email_data_from_bytes(
            raw_bytes,
            source_name=file_path.name
        )

        sender = (
            email.get("sender_email") or ""
        ).strip().lower()

        history = (
            store.get_contact(sender)
            if sender else None
        )

        style_profile = (
            get_style_profile(store.conn, sender)
            if sender else None
        )

        domain_info = None

        if result.get("domain_age_days") is not None:

            domain_info = {
                "domain_age_days": result["domain_age_days"]
            }

        # F1-F7 numerical feature extraction.

        features = build_feature_vector(
            email=email,
            history=history,
            known_domains=store.known_domains(),
            trusted_domains=store.trusted_domains(
                min_messages=3
            ),
            known_message_ids=store.known_message_ids(),
            style_profile=style_profile,
            domain_info=domain_info
        )

        # F8: Load original best model.

        bundle = joblib.load(MODEL_PATH)

        pipeline = bundle["model"]

        feature_columns = bundle["feature_columns"]

        model_frame = pd.DataFrame(
            [features]
        ).reindex(
            columns=feature_columns
        )

        score = get_attack_probability(
            pipeline,
            model_frame
        )

        threshold = float(
            bundle.get("threshold", 0.5)
        )

        prediction = (
            "attack"
            if score >= threshold
            else "legitimate"
        )

        risk = assign_risk_level(score)

        result["ml"] = {

            "model_name": bundle.get(
                "model_name",
                "TrustGap classifier"
            ),

            "prediction": prediction,

            "prediction_probability": round(
                score, 6
            ),

            "prediction_threshold": threshold,

            "risk_level": risk,

            "calibration_status": "not_calibrated",

            "note": (
                "Uncalibrated model score. "
                "This is a decision-support signal, "
                "not proof of malicious activity."
            )
        }

        # F9: SHAP explanation.

        result["shap"] = None

        result["shap_unavailable_reason"] = None

        if FEATURE_DATA_PATH.exists():

            try:

                result["shap"] = explain_row(
                    features,
                    model_path=MODEL_PATH,
                    data_path=FEATURE_DATA_PATH,
                    background_size=60,
                    top_n=8
                )

            except Exception as exc:

                result["shap_unavailable_reason"] = str(
                    exc
                )[:240]

        else:

            result["shap_unavailable_reason"] = (
                "model_features.csv is missing."
            )

        result["analysis_filename"] = file_path.name

        result["history_seeded_rows"] = seeded_rows

        result["feature_count"] = len(features)

        # Save result, not raw email body.

        result["result_id"] = store.save_result(
            result,
            email.get("message_id")
        )

        return result

    finally:

        store.close()