
"""F7: Privacy-conscious writing style analysis.

Only numerical style statistics are retained.
Raw email bodies are never stored in the style profile.
"""

import re
import math

WORD_RE = re.compile(r"\b[A-Za-z]+(?:'[A-Za-z]+)?\b")

FIRST_PERSON = {
    "i", "me", "my", "mine",
    "we", "us", "our", "ours"
}

FEATURE_FLOORS = {
    "avg_sentence_words": 2.0,
    "avg_word_length": 0.5,
    "lexical_diversity": 0.08,
    "punctuation_per_100_words": 1.5,
    "uppercase_ratio": 0.05,
    "first_person_per_100_words": 1.5,
}

MIN_HISTORY_WORDS = 500
MIN_HISTORY_MESSAGES = 2
MIN_CURRENT_WORDS = 20
Z_THRESHOLD = 2.5


def clean_email_body(text):
    """Remove quoted replies and forwarded-message sections."""

    if not text:
        return ""

    kept = []

    stop_markers = (
        "-----original message-----",
        "begin forwarded message",
        "forwarded message",
    )

    for line in text.splitlines():

        stripped = line.strip()
        lower = stripped.lower()

        if any(marker in lower for marker in stop_markers):
            break

        if stripped.startswith(">"):
            continue

        if lower.startswith("on ") and lower.endswith(" wrote:"):
            break

        kept.append(line)

    return "\n".join(kept).strip()


def extract_style_features(text):
    """Extract numerical features from one email body."""

    text = clean_email_body(text)

    words = [
        word.lower()
        for word in WORD_RE.findall(text)
    ]

    word_count = len(words)

    if word_count == 0:
        return {
            "word_count": 0,
            "features": {}
        }

    sentences = [
        sentence.strip()
        for sentence in re.split(r"[.!?]+", text)
        if sentence.strip()
    ]

    sentence_lengths = [
        len(WORD_RE.findall(sentence))
        for sentence in sentences
    ]

    avg_sentence_words = (
        sum(sentence_lengths) / len(sentence_lengths)
        if sentence_lengths else float(word_count)
    )

    avg_word_length = (
        sum(len(word) for word in words) / word_count
    )

    lexical_diversity = (
        len(set(words)) / word_count
    )

    punctuation_count = sum(
        text.count(char)
        for char in ",;:!?"
    )

    punctuation_rate = (
        punctuation_count / word_count * 100
    )

    letters = [
        char for char in text
        if char.isalpha()
    ]

    uppercase_ratio = (
        sum(char.isupper() for char in letters) / len(letters)
        if letters else 0.0
    )

    first_person_count = sum(
        word in FIRST_PERSON
        for word in words
    )

    first_person_rate = (
        first_person_count / word_count * 100
    )

    return {
        "word_count": word_count,
        "features": {
            "avg_sentence_words": avg_sentence_words,
            "avg_word_length": avg_word_length,
            "lexical_diversity": lexical_diversity,
            "punctuation_per_100_words": punctuation_rate,
            "uppercase_ratio": uppercase_ratio,
            "first_person_per_100_words": first_person_rate,
        }
    }


def new_profile():
    return {
        "total_words": 0,
        "message_count": 0,
        "feature_stats": {}
    }


def update_profile(profile, text):
    """Incrementally update a profile using Welford statistics."""

    if profile is None:
        profile = new_profile()

    extracted = extract_style_features(text)

    if extracted["word_count"] == 0:
        return profile

    profile["total_words"] += extracted["word_count"]
    profile["message_count"] += 1

    for name, value in extracted["features"].items():

        stats = profile["feature_stats"].setdefault(
            name,
            {
                "n": 0,
                "mean": 0.0,
                "m2": 0.0
            }
        )

        stats["n"] += 1

        delta = value - stats["mean"]

        stats["mean"] += delta / stats["n"]

        delta2 = value - stats["mean"]

        stats["m2"] += delta * delta2

    return profile


def analyze_writing_style(
    current_text,
    profile,
    min_history_words=MIN_HISTORY_WORDS
):
    """Compare a new email with its sender's historical profile."""

    if not profile:

        return {
            "status": "no_profile",
            "anomaly": None,
            "signals": [
                "No historical writing-style profile available"
            ]
        }

    history_words = profile.get("total_words", 0)
    history_messages = profile.get("message_count", 0)

    if (
        history_words < min_history_words
        or history_messages < MIN_HISTORY_MESSAGES
    ):

        return {
            "status": "insufficient_history",
            "anomaly": None,
            "history_words": history_words,
            "history_messages": history_messages,
            "signals": [
                "Writing-style analysis requires at least "
                f"{min_history_words} historical words across "
                f"{MIN_HISTORY_MESSAGES} messages"
            ]
        }

    current = extract_style_features(current_text)

    if current["word_count"] < MIN_CURRENT_WORDS:

        return {
            "status": "message_too_short",
            "anomaly": None,
            "history_words": history_words,
            "current_words": current["word_count"],
            "signals": [
                "Current email is too short for reliable style comparison"
            ]
        }

    flagged = []
    comparisons = {}

    for name, value in current["features"].items():

        stats = profile["feature_stats"].get(name)

        if not stats or stats["n"] < 2:
            continue

        mean = stats["mean"]

        variance = (
            stats["m2"] / (stats["n"] - 1)
        )

        std_dev = math.sqrt(max(variance, 0.0))

        denominator = max(
            std_dev,
            FEATURE_FLOORS[name]
        )

        z_score = abs(value - mean) / denominator

        comparisons[name] = {
            "current": round(value, 4),
            "baseline_mean": round(mean, 4),
            "z_score": round(z_score, 3)
        }

        if z_score >= Z_THRESHOLD:

            flagged.append({
                "feature": name,
                **comparisons[name]
            })

    anomaly = len(flagged) >= 2

    if anomaly:

        signals = [
            "Writing style differs from the sender's "
            "historical profile"
        ]

    elif flagged:

        signals = [
            "One writing-style feature differs from the "
            "sender's historical profile"
        ]

    else:

        signals = [
            "Writing style broadly matches the historical profile"
        ]

    return {
        "status": "analyzed",
        "anomaly": anomaly,
        "history_words": history_words,
        "history_messages": history_messages,
        "current_words": current["word_count"],
        "flagged_features": flagged,
        "comparisons": comparisons,
        "confidence": (
            "medium" if len(flagged) >= 3 else "low"
        ),
        "signals": signals,
        "warning": (
            "Writing-style differences are weak indicators, "
            "not proof of impersonation."
        )
    }
