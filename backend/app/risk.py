"""Rule-based risk score (rules_v1).

The ML model stays switched off until its validation problems are fixed,
so the API scores each email from the engine's own findings. Every point
is listed with a plain-language reason, so the score can be explained.
"""

HIGH_AT = 70
MEDIUM_AT = 40


def _is_failed(value):
    return str(value or "").lower() in {
        "fail", "softfail", "permerror", "temperror", "policy"
    }


def score_result(result):
    """Return {score, level, method, contributions} for one engine result."""

    contributions = []

    def add(points, label):
        contributions.append({"label": label, "points": points})

    behaviour = result.get("behaviour") or {}
    lookalike = result.get("lookalike")
    first_time = bool(behaviour.get("first_time_sender"))

    if lookalike:
        add(55, f"Lookalike of trusted domain {lookalike.get('trusted_domain', '')}")

    age = result.get("domain_age_days")
    if isinstance(age, (int, float)) and age <= 30:
        add(15, f"Domain registered {int(age)} day(s) ago")

    if behaviour.get("reply_to_mismatch"):
        add(10, "Replies go to a different domain")

    intent = (result.get("llama_intent") or {}).get("intent") or {}
    asks_for_money_or_login = (
        intent.get("payment_redirection")
        or intent.get("credential_request")
        or behaviour.get("payment_language")
        or behaviour.get("credential_language")
    )
    if asks_for_money_or_login and (first_time or lookalike):
        add(10, "Asks for a payment change or login details")

    if behaviour.get("fake_thread_suspected"):
        add(10, "Replies to a conversation that never happened here")

    if first_time:
        add(5, "First message from this address")

    auth = result.get("authentication") or {}
    if any(_is_failed(auth.get(key)) for key in ("spf", "dkim", "dmarc")):
        add(5, "SPF, DKIM or DMARC failed")

    style = result.get("writing_style") or {}
    if style.get("status") == "analyzed" and style.get("anomaly") is True:
        add(10, "Writing style differs from this sender's history")

    if behaviour.get("unusual_sending_hour"):
        add(5, "Sent at an unusual hour for this sender")

    score = min(100, sum(item["points"] for item in contributions))

    if score >= HIGH_AT:
        level = "high"
    elif score >= MEDIUM_AT:
        level = "medium"
    else:
        level = "low"

    contributions.sort(key=lambda item: item["points"], reverse=True)

    return {
        "score": score,
        "level": level,
        "method": "rules_v1",
        "contributions": contributions,
    }
