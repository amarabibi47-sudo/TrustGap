
"""F6 behavioural signals for TrustGap.

This module is deliberately rule-based and dependency-free. Signals are clues,
not verdicts: in particular, a new sender, a new recipient, a Reply-To address,
or an unverified thread reference can be legitimate.
"""

import re
from email.utils import getaddresses, parsedate_to_datetime

PAYMENT_TERMS = (
    "payment details", "updated bank details", "bank account", "bank details",
    "wire transfer", "transfer funds", "payment instruction", "payment instructions",
    "change of bank", "new beneficiary", "beneficiary", "remittance", "routing number",
    "account number", "invoice payment", "invoice", "overdue payment",
)

URGENCY_TERMS = (
    "urgent", "urgently","immediately", "asap", "right away", "without delay", "action required",
    "final notice", "within 24 hours", "today only", "before close of business",
    "time sensitive", "time-sensitive", "urgent action",
)

CREDENTIAL_TERMS = (
    "password", "verify your account", "account verification", "sign in", "log in",
    "login", "credentials", "multi-factor", "mfa code", "one-time code", "otp",
)


def _normalise_address(value):
    return (value or "").strip().lower()


def _addresses(value):
    if not value:
        return []

    if isinstance(value, (list, tuple)):
        raw = [str(v) for v in value]
    else:
        raw = [str(value)]

    return sorted({
        _normalise_address(addr)
        for _, addr in getaddresses(raw)
        if addr
    })


def _message_ids(values):
    if not values:
        return []

    if isinstance(values, str):
        values = [values]

    found = []

    for value in values:
        found.extend(re.findall(r"<[^<>\s]+>", str(value)))

        if not re.search(r"<[^<>\s]+>", str(value)):
            found.extend(
                token for token in str(value).split()
                if "@" in token
            )

    return sorted({
        item.strip().lower()
        for item in found
        if item.strip()
    })


def _parse_date(value):
    if not value:
        return None

    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def _match_terms(text, terms):
    text = (text or "").lower()
    matches = []

    for term in terms:
        escaped = re.escape(term.lower()).replace(r"\ ", r"\s+")

        if re.search(r"(?<!\w)" + escaped + r"(?!\w)", text):
            matches.append(term)

    return matches


def _hour_profile(history):
    """Return total observations and hour counts for JSON or SQLite baselines."""

    if not history:
        return 0, {}

    counts = history.get("hour_counts")

    if isinstance(counts, dict) and counts:
        normalised = {
            int(k): int(v)
            for k, v in counts.items()
        }
        return sum(normalised.values()), normalised

    hours = history.get("sending_hours") or []
    normalised = {}

    for hour in hours:
        try:
            key = int(hour)
            normalised[key] = normalised.get(key, 0) + 1
        except (TypeError, ValueError):
            continue

    return len(hours), normalised


def analyze_behaviour(
    email,
    history=None,
    known_message_ids=None,
    min_hour_samples=5,
    rare_hour_ratio=0.05
):
    """Return F6 behavioural features for one parsed email.

    Args:
        email: Parsed email dictionary from email_parser.py.
        history: Sender's existing contact baseline, or None.
        known_message_ids: IDs already present in the baseline/store.
            None means thread history cannot be checked.
            An empty set means history was checked but no messages exist.
    """

    sender = _normalise_address(email.get("sender_email"))

    reply_to = _addresses(email.get("reply_to", ""))

    recipients = set()

    primary = _normalise_address(email.get("receiver_email"))

    if primary:
        recipients.add(primary)

    for item in email.get("cc_recipients", []) or []:
        if isinstance(item, dict):
            address = _normalise_address(item.get("email"))
        else:
            address = _normalise_address(item)

        if address:
            recipients.add(address)

    prior_reply_to = (
        set(_addresses(history.get("reply_to_addresses", [])))
        if history else set()
    )

    prior_recipients = {
        _normalise_address(item)
        for item in (history.get("recipients", []) if history else [])
        if item
    }

    # A different Reply-To is a clue, not proof of fraud.
    reply_to_mismatch = bool(
        reply_to and sender
        and any(addr != sender for addr in reply_to)
    )

    reply_to_new_for_sender = (
        bool(
            reply_to and prior_reply_to
            and any(addr not in prior_reply_to for addr in reply_to)
        )
        if history else None
    )

    new_recipients = (
        sorted(recipients - prior_recipients)
        if history else []
    )

    new_recipient = (
        bool(new_recipients)
        if history else None
    )

    dt = _parse_date(email.get("date", ""))
    sending_hour = dt.hour if dt else None

    total_hours, hour_counts = _hour_profile(history)

    unusual_hour = None

    if (
        sending_hour is not None
        and history
        and total_hours >= min_hour_samples
    ):
        observed = hour_counts.get(sending_hour, 0)
        unusual_hour = (
            observed / total_hours
        ) <= rare_hour_ratio

    refs = _message_ids(email.get("in_reply_to", ""))

    refs.extend(
        _message_ids(email.get("references", []))
    )

    refs = sorted(set(refs))

    fake_thread_suspected = None

    if refs and known_message_ids is not None:
        known = {
            str(item).strip().lower()
            for item in known_message_ids
            if item
        }

        fake_thread_suspected = not any(
            ref in known for ref in refs
        )

    text = "\n".join((
        email.get("subject") or "",
        email.get("body") or "",
        email.get("html_body") or ""
    ))

    payment_matches = _match_terms(text, PAYMENT_TERMS)
    urgency_matches = _match_terms(text, URGENCY_TERMS)
    credential_matches = _match_terms(text, CREDENTIAL_TERMS)

    result = {
        "first_time_sender": history is None,
        "reply_to_mismatch": reply_to_mismatch,
        "reply_to_new_for_sender": reply_to_new_for_sender,
        "unusual_sending_hour": unusual_hour,
        "sending_hour": sending_hour,
        "new_recipient": new_recipient,
        "new_recipients": new_recipients,
        "fake_thread_suspected": fake_thread_suspected,
        "thread_reference_count": len(refs),
        "payment_language": bool(payment_matches),
        "urgency_language": bool(urgency_matches),
        "credential_language": bool(credential_matches),
        "matched_terms": {
            "payment": payment_matches,
            "urgency": urgency_matches,
            "credential": credential_matches,
        },
    }

    reasons = []

    if result["first_time_sender"]:
        reasons.append("Sender has no prior contact history")

    if reply_to_mismatch:
        reasons.append(
            "Reply-To address differs from the visible sender"
        )

    if reply_to_new_for_sender:
        reasons.append(
            "Reply-To address is new for this sender"
        )

    if unusual_hour is True:
        reasons.append(
            f"Message arrived at an unusual hour ({sending_hour:02d}:00)"
        )

    if new_recipient is True:
        reasons.append(
            "Sender is contacting a recipient not seen in their baseline"
        )

    if fake_thread_suspected is True:
        reasons.append(
            "Thread reference could not be matched to the known message history"
        )

    if payment_matches:
        reasons.append("Payment-related language detected")

    if urgency_matches:
        reasons.append("Urgency-related language detected")

    if credential_matches:
        reasons.append(
            "Credential or account-verification language detected"
        )

    result["signals"] = reasons

    return result
