
"""Convert SHAP contributions into readable TrustGap explanations."""

FEATURE_LABELS = {
    "auth_spf_pass": "SPF authentication passed",
    "auth_spf_fail": "SPF authentication failed",
    "auth_spf_unknown": "SPF authentication result unavailable",

    "auth_dkim_pass": "DKIM authentication passed",
    "auth_dkim_fail": "DKIM authentication failed",
    "auth_dkim_unknown": "DKIM authentication result unavailable",

    "auth_dmarc_pass": "DMARC authentication passed",
    "auth_dmarc_fail": "DMARC authentication failed",
    "auth_dmarc_unknown": "DMARC authentication result unavailable",

    "auth_all_pass": "All three authentication checks passed",
    "auth_any_fail": "At least one authentication check failed",

    "known_sender": "Sender has previous contact history",
    "first_time_sender": "Sender has no previous contact history",
    "sender_prior_message_count": "Previous sender message count",
    "sender_domain_seen_before": "Sender domain has been seen before",
    "sender_domain_trusted": "Sender domain is trusted",
    "sender_display_name_seen_before": "Display name has appeared before",

    "lookalike_flag": "Lookalike domain detected",
    "lookalike_similarity": "Similarity to a trusted domain",

    "reply_to_mismatch": "Reply-To address differs from sender",
    "reply_to_new_for_sender": "New Reply-To address for this sender",
    "reply_to_present": "Reply-To header is present",

    "unusual_sending_hour": "Unusual sending time",
    "new_recipient": "New recipient detected",
    "fake_thread_suspected": "Suspicious email thread reference",

    "payment_language": "Payment-related language detected",
    "urgency_language": "Urgency-related language detected",
    "credential_language": "Credential-related language detected",

    "style_anomaly": "Writing style differs from sender history",
    "style_insufficient_history": "Insufficient writing-style history",
    "style_no_profile": "No writing-style profile available",
    "style_message_too_short": "Email is too short for style comparison",

    "external_link_count": "External links detected",
    "attachment_count": "Attachments detected",
    "link_count": "Number of links",
    "recipient_count": "Number of recipients",
    "cc_count": "Number of copied recipients",
    "body_word_count": "Email body word count",
    "subject_length": "Email subject length",
}


def describe_feature(feature):
    """Return a readable name for a model feature."""

    if feature in FEATURE_LABELS:
        return FEATURE_LABELS[feature]

    if feature.startswith("missingindicator_"):
        original = feature.replace(
            "missingindicator_", "", 1
        )
        return (
            f"Data unavailable for "
            f"{FEATURE_LABELS.get(original, original)}"
        )

    return feature.replace("_", " ").capitalize()


def build_human_explanation(shap_result, top_n=6):
    """Create a human-readable explanation from SHAP output."""

    probability = float(
        shap_result["prediction_probability"]
    )

    contributions = shap_result.get(
        "feature_contributions", []
    )

    positive = [
        item for item in contributions
        if item["value"] > 0
    ]

    negative = [
        item for item in contributions
        if item["value"] < 0
    ]

    positive.sort(
        key=lambda item: item["value"],
        reverse=True
    )

    negative.sort(
        key=lambda item: abs(item["value"]),
        reverse=True
    )

    risk_factors = [
        {
            "feature": item["feature"],
            "name": describe_feature(item["feature"]),
            "impact": round(item["value"], 6),
            "explanation": (
                describe_feature(item["feature"])
                + " increased the model's attack score."
            )
        }
        for item in positive[:top_n]
    ]

    reassuring_factors = [
        {
            "feature": item["feature"],
            "name": describe_feature(item["feature"]),
            "impact": round(item["value"], 6),
            "explanation": (
                describe_feature(item["feature"])
                + " reduced the model's attack score."
            )
        }
        for item in negative[:top_n]
    ]

    if risk_factors:
        summary = (
            "The model identified signals that increase "
            "the likelihood of an attack."
        )
    elif reassuring_factors:
        summary = (
            "The model identified signals that reduce "
            "the likelihood of an attack."
        )
    else:
        summary = (
            "No meaningful feature contributions were available."
        )

    return {
        "model_name": shap_result.get("model_name"),
        "prediction": shap_result.get("prediction_label"),
        "prediction_probability": round(probability, 6),
        "prediction_threshold": shap_result.get("threshold"),
        "summary": summary,
        "risk_factors": risk_factors,
        "reassuring_factors": reassuring_factors,
        "explanation_method": "SHAP",
        "output_scale": shap_result.get("output_scale"),
        "calibration_status": "not_calibrated",
        "warning": (
            "SHAP explains the model's prediction. "
            "It does not prove that an email is malicious. "
            "The model probability has not yet been calibrated."
        )
    }
