
"""TrustGap risk-level classification.

Initial display bands only. Final thresholds must be
validated against false-positive and recall requirements.
"""

def assign_risk_level(
    probability,
    medium_threshold=0.30,
    high_threshold=0.70
):
    probability = float(probability)

    if not 0.0 <= probability <= 1.0:
        raise ValueError("Probability must be between 0 and 1.")

    if not 0.0 < medium_threshold < high_threshold < 1.0:
        raise ValueError("Invalid risk thresholds.")

    if probability < medium_threshold:
        return "Low"

    if probability < high_threshold:
        return "Medium"

    return "High"


def get_risk_details(probability):
    level = assign_risk_level(probability)

    descriptions = {
        "Low": "Few model indicators suggest an attack.",
        "Medium": "Some suspicious indicators require review.",
        "High": "Strong model indicators suggest a possible attack."
    }

    return {
        "probability": round(float(probability), 6),
        "risk_level": level,
        "description": descriptions[level]
    }
