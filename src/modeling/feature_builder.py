
"""TrustGap F1-F7 numerical feature extraction."""

import re
from email.utils import parseaddr
from urllib.parse import urlparse

from src.authentication.auth_checker import extract_authentication_results
from src.behaviour.behaviour_analyzer import analyze_behaviour
from src.contact_baseline.contact_analyzer import get_email_domain
from src.lookalike.lookalike_detector import detect_lookalikes
from src.writing_style.writing_style_analyzer import analyze_writing_style

WORD_RE = re.compile(r"\b[A-Za-z]+(?:'[A-Za-z]+)?\b")


def _number(value, default=0.0):
    try:
        return float(default if value is None else value)
    except (TypeError, ValueError):
        return float(default)


def _flag(value):
    return 1.0 if value is True else 0.0


def _address(value):
    return (parseaddr(str(value or ""))[1] or "").strip().lower()


def _auth_status(value):
    value = str(value or "").strip().lower()

    if value == "pass":
        return 1.0, 0.0, 0.0

    if value in {"fail", "permerror", "temperror", "softfail", "policy"}:
        return 0.0, 1.0, 0.0

    return 0.0, 0.0, 1.0


def _history_sets(history):
    history = history or {}

    return {
        "domains": {
            str(x).lower()
            for x in history.get("domains", []) if x
        },
        "display_names": {
            str(x).strip().lower()
            for x in history.get("display_names", []) if x
        },
        "reply_to_addresses": {
            str(x).strip().lower()
            for x in history.get("reply_to_addresses", []) if x
        },
        "recipients": {
            str(x).strip().lower()
            for x in history.get("recipients", []) if x
        },
    }


def build_feature_vector(
    email,
    history=None,
    known_domains=None,
    trusted_domains=None,
    known_message_ids=None,
    style_profile=None,
    domain_info=None,
):
    """Extract numerical F1-F7 features without retaining raw text."""

    email = email or {}

    sender = _address(email.get("sender_email"))
    sender_domain = get_email_domain(sender)

    sender_name = str(email.get("sender_name") or "").strip()
    subject = str(email.get("subject") or "")
    body = str(email.get("body") or "")
    html_body = str(email.get("html_body") or "")

    reply_to = _address(email.get("reply_to"))
    return_path = _address(email.get("return_path"))

    known_domains = {
        str(x).lower() for x in (known_domains or set())
    }

    trusted_domains = {
        str(x).lower() for x in (trusted_domains or set())
    }

    known_message_ids = {
        str(x).strip().lower()
        for x in (known_message_ids or set())
    }

    history_sets = _history_sets(history)

    # F1: Message structure.

    links = email.get("links") or []
    link_domains = []

    for item in links:

        if isinstance(item, dict):
            domain = str(item.get("domain") or "").lower()

            if not domain and item.get("url"):
                domain = (
                    urlparse(str(item["url"])).hostname or ""
                ).lower()

        else:
            domain = (
                urlparse(str(item)).hostname or ""
            ).lower()

        if domain:
            link_domains.append(domain)

    cc = email.get("cc_recipients") or []

    recipients = []

    if email.get("receiver_email"):
        recipients.append(
            str(email["receiver_email"]).lower()
        )

    for item in cc:

        if isinstance(item, dict) and item.get("email"):
            recipients.append(str(item["email"]).lower())

        elif isinstance(item, (list, tuple)) and len(item) > 1:
            recipients.append(str(item[1]).lower())

    words = WORD_RE.findall(body)

    # F2: Authentication.

    try:
        auth = extract_authentication_results(email) or {}
    except Exception:
        auth = {}

    auth_features = {}

    for key in ("spf", "dkim", "dmarc"):

        passed, failed, unknown = _auth_status(
            auth.get(key)
        )

        auth_features[f"auth_{key}_pass"] = passed
        auth_features[f"auth_{key}_fail"] = failed
        auth_features[f"auth_{key}_unknown"] = unknown

    # F4: Lookalike domains.

    lookalikes = []

    if sender_domain and trusted_domains:

        try:
            lookalikes = detect_lookalikes(
                {sender_domain: {sender}},
                trusted_domains
            ) or []

        except Exception:
            lookalikes = []

    best_lookalike = (
        lookalikes[0] if lookalikes else None
    )

    similarity = 0.0

    if isinstance(best_lookalike, dict):

        for key in ("similarity", "similarity_score", "score"):

            if best_lookalike.get(key) is not None:
                similarity = _number(best_lookalike[key])
                break

    # F6: Behaviour.

    try:
        behaviour = analyze_behaviour(
            email,
            history,
            known_message_ids=known_message_ids
        ) or {}

    except Exception:
        behaviour = {}

    # F7: Writing style.

    try:
        style = analyze_writing_style(
            body,
            style_profile
        ) or {}

    except Exception:
        style = {
            "status": "unavailable",
            "anomaly": None
        }

    style_status = str(
        style.get("status") or "unavailable"
    )

    comparisons = style.get("comparisons") or {}

    z_values = [
        _number(value.get("z_score"))
        for value in comparisons.values()
        if isinstance(value, dict)
        and value.get("z_score") is not None
    ]

    domain_age = None

    if isinstance(domain_info, dict):
        domain_age = domain_info.get("domain_age_days")

    return_domain = get_email_domain(return_path)
    reply_domain = get_email_domain(reply_to)

    features = {

        # F1: Parser and message structure.

        "sender_present": _flag(bool(sender)),
        "sender_name_present": _flag(bool(sender_name)),
        "sender_local_length": (
            float(len(sender.split("@", 1)[0]))
            if "@" in sender else 0.0
        ),
        "sender_domain_length": float(len(sender_domain)),
        "subject_length": float(len(subject)),
        "body_word_count": float(len(words)),
        "html_body_present": _flag(bool(html_body)),
        "recipient_count": float(len(set(recipients))),
        "cc_count": float(len(cc)),
        "link_count": float(len(link_domains)),

        "external_link_count": float(sum(
            1 for domain in link_domains
            if sender_domain
            and domain != sender_domain
            and not domain.endswith("." + sender_domain)
        )),

        "attachment_count": float(
            len(email.get("attachments") or [])
        ),

        "reply_to_present": _flag(bool(reply_to)),

        "reply_to_domain_differs": _flag(
            bool(
                reply_domain
                and sender_domain
                and reply_domain != sender_domain
            )
        ),

        "return_path_present": _flag(bool(return_path)),

        "return_path_domain_differs": _flag(
            bool(
                return_domain
                and sender_domain
                and return_domain != sender_domain
            )
        ),

        "in_reply_to_present": _flag(
            bool(email.get("in_reply_to"))
        ),

        "references_count": float(
            len(email.get("references") or [])
        ),

        # F2: Authentication.

        **auth_features,

        "auth_any_fail": _flag(
            any(
                auth_features[f"auth_{k}_fail"]
                for k in ("spf", "dkim", "dmarc")
            )
        ),

        "auth_all_pass": _flag(
            all(
                auth_features[f"auth_{k}_pass"]
                for k in ("spf", "dkim", "dmarc")
            )
        ),

        # F3: Contact baseline.

        "known_sender": _flag(history is not None),

        "sender_prior_message_count": _number(
            (history or {}).get("message_count")
        ),

        "sender_domain_seen_before": _flag(
            sender_domain in known_domains
        ),

        "sender_domain_trusted": _flag(
            sender_domain in trusted_domains
        ),

        "sender_prior_domain_count": float(
            len(history_sets["domains"])
        ),

        "sender_display_name_seen_before": _flag(
            sender_name.lower()
            in history_sets["display_names"]
        ),

        "reply_to_seen_before": _flag(
            reply_to in history_sets["reply_to_addresses"]
        ),

        "recipient_seen_before": _flag(
            any(
                r in history_sets["recipients"]
                for r in recipients
            )
        ),

        # F4: Lookalike.

        "lookalike_flag": _flag(bool(best_lookalike)),
        "lookalike_similarity": similarity,

        # F5: Domain intelligence.
        # -1 means no cached observation.

        "domain_age_known": _flag(domain_age is not None),
        "domain_age_days": _number(
            domain_age,
            default=-1.0
        ),

        # F6: Behaviour.

        "first_time_sender": _flag(
            behaviour.get("first_time_sender")
        ),

        "reply_to_mismatch": _flag(
            behaviour.get("reply_to_mismatch")
        ),

        "reply_to_mismatch_available": _flag(
            behaviour.get("reply_to_mismatch") is not None
        ),

        "reply_to_new_for_sender": _flag(
            behaviour.get("reply_to_new_for_sender")
        ),

        "reply_to_new_available": _flag(
            behaviour.get("reply_to_new_for_sender") is not None
        ),

        "unusual_sending_hour": _flag(
            behaviour.get("unusual_sending_hour")
        ),

        "sending_hour_available": _flag(
            behaviour.get("unusual_sending_hour") is not None
        ),

        "sending_hour": _number(
            behaviour.get("sending_hour"),
            default=-1.0
        ),

        "new_recipient": _flag(
            behaviour.get("new_recipient")
        ),

        "new_recipient_available": _flag(
            behaviour.get("new_recipient") is not None
        ),

        "new_recipients_count": float(
            len(behaviour.get("new_recipients") or [])
        ),

        "fake_thread_suspected": _flag(
            behaviour.get("fake_thread_suspected")
        ),

        "fake_thread_available": _flag(
            behaviour.get("fake_thread_suspected") is not None
        ),

        "thread_reference_count": _number(
            behaviour.get("thread_reference_count")
        ),

        "payment_language": _flag(
            behaviour.get("payment_language")
        ),

        "urgency_language": _flag(
            behaviour.get("urgency_language")
        ),

        "credential_language": _flag(
            behaviour.get("credential_language")
        ),

        # F7: Writing style.

        "style_analyzed": _flag(
            style_status == "analyzed"
        ),

        "style_insufficient_history": _flag(
            style_status == "insufficient_history"
        ),

        "style_no_profile": _flag(
            style_status == "no_profile"
        ),

        "style_message_too_short": _flag(
            style_status == "message_too_short"
        ),

        "style_anomaly": _flag(
            style.get("anomaly")
        ),

        "style_history_words": _number(
            style.get("history_words")
        ),

        "style_history_messages": _number(
            style.get("history_messages")
        ),

        "style_current_words": _number(
            style.get("current_words", len(words))
        ),

        "style_flagged_feature_count": float(
            len(style.get("flagged_features") or [])
        ),

        "style_max_z_score": max(z_values, default=0.0),

        "style_confidence_medium": _flag(
            style.get("confidence") == "medium"
        ),
    }

    return {
        key: (
            value
            if value == value and abs(value) != float("inf")
            else 0.0
        )
        for key, value in features.items()
    }
