
"""
TrustGap Engine
===============
Integrated email analysis engine.

Features:
F1 - Email parsing
F2 - Authentication analysis
F3 - Contact baseline
F4 - Lookalike detection
F5 - Domain intelligence
F6 - Behaviour analysis
F7 - Writing style analysis
F7 - Optional local Llama 3.2 intent analysis

F8 risk scoring will be added separately.

Privacy:
Raw email bodies are never included in saved results.
"""

import json
import sys
from pathlib import Path


# --------------------------------------------------
# PROJECT PATH
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# --------------------------------------------------
# EXISTING MODULE IMPORTS
# --------------------------------------------------

from src.parser.email_parser import (
    extract_email_data_from_bytes
)

from src.authentication.auth_checker import (
    extract_authentication_results
)

from src.contact_baseline.contact_analyzer import (
    get_email_domain
)

from src.lookalike.lookalike_detector import (
    detect_lookalikes,
    load_trusted_domains
)

from src.domain_intelligence.domain_intelligence import (
    analyze_domain,
    load_cache,
    save_cache
)

from src.behaviour.behaviour_analyzer import (
    analyze_behaviour
)


# --------------------------------------------------
# NEW F7 IMPORTS
# --------------------------------------------------

from src.writing_style.style_store import (
    get_style_profile
)

from src.writing_style.writing_style_analyzer import (
    analyze_writing_style
)

from src.ai.llama_intent import (
    analyze_intent
)


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BASELINE_FILE = (
    PROJECT_ROOT
    / "dataset"
    / "processed"
    / "contact_baseline.json"
)


# --------------------------------------------------
# LOAD BASELINE
# --------------------------------------------------

def load_baseline(path=BASELINE_FILE):

    path = Path(path)

    if not path.exists():
        return {}

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as fh:

        return json.load(fh)


# --------------------------------------------------
# KNOWN MESSAGE IDS
# --------------------------------------------------

def get_baseline_message_ids(baseline):

    known_ids = set()

    for entry in baseline.values():

        for message_id in entry.get(
            "message_ids", []
        ):

            if message_id:

                known_ids.add(
                    str(message_id).strip().lower()
                )

    return known_ids


def get_store_message_ids(store):

    if hasattr(store, "known_message_ids"):

        return {
            str(mid).strip().lower()
            for mid in store.known_message_ids()
            if mid
        }

    # Fallback for the existing SQLite Store.
    try:

        rows = store.conn.execute(
            """
            SELECT message_id
            FROM messages
            WHERE message_id IS NOT NULL
            """
        ).fetchall()

        return {
            str(row[0]).strip().lower()
            for row in rows
            if row[0]
        }

    except Exception:

        return None


# --------------------------------------------------
# F7 + LLAMA INTELLIGENCE
# --------------------------------------------------

def apply_intelligence_features(
    result,
    email,
    style_profile=None,
    enable_llama=False
):

    body = email.get("body", "")

    subject = email.get("subject", "")

    # ----------------------------------------------
    # F7: WRITING STYLE
    # ----------------------------------------------

    writing_style = analyze_writing_style(
        body,
        style_profile
    )

    result["writing_style"] = writing_style

    # Only add a positive anomaly signal when
    # the analysis actually found an anomaly.

    if (
        writing_style.get("status") == "analyzed"
        and writing_style.get("anomaly") is True
    ):

        result["signals"].extend(
            writing_style.get("signals", [])
        )

    # ----------------------------------------------
    # OPTIONAL LOCAL LLAMA / RULE FALLBACK
    # ----------------------------------------------

    llama_result = analyze_intent(
        subject,
        body,
        enabled=enable_llama
    )

    result["llama_intent"] = llama_result

    intent = llama_result.get("intent", {})

    intent_signal_map = {

        "payment_redirection":
            "Email contains a possible payment-redirection intent",

        "credential_request":
            "Email contains a possible credential-request intent",

        "urgency":
            "Email contains urgency-related intent",

        "impersonation":
            "Email contains possible impersonation-related intent"
    }

    for key, description in intent_signal_map.items():

        if intent.get(key) is True:

            result["signals"].append(description)

    return result


# --------------------------------------------------
# CORE ENGINE: F1 - F6
# --------------------------------------------------

def _build_result(
    email,
    history,
    known_domains,
    trusted_domains,
    domain_info_fn,
    known_message_ids=None
):

    sender_email = (
        email.get("sender_email") or ""
    ).lower()

    sender_domain = get_email_domain(
        sender_email
    )

    # ----------------------------------------------
    # F2: AUTHENTICATION
    # ----------------------------------------------

    auth = extract_authentication_results(
        email
    )

    all_pass = all(
        auth[k] == "pass"
        for k in ("spf", "dkim", "dmarc")
    )

    # ----------------------------------------------
    # F4: LOOKALIKE DETECTION
    # ----------------------------------------------

    lookalikes = []

    if sender_domain:

        lookalikes = detect_lookalikes(
            {
                sender_domain: {
                    sender_email
                }
            },
            trusted_domains
        )

    best_lookalike = (
        lookalikes[0]
        if lookalikes
        else None
    )

    # ----------------------------------------------
    # F5: DOMAIN INTELLIGENCE
    # ----------------------------------------------

    domain_info = (
        domain_info_fn(sender_domain)
        if sender_domain
        else None
    )

    # ----------------------------------------------
    # F6: BEHAVIOUR ANALYSIS
    # ----------------------------------------------

    behaviour = analyze_behaviour(
        email,
        history,
        known_message_ids=known_message_ids
    )

    # ----------------------------------------------
    # SIGNAL GENERATION
    # ----------------------------------------------

    signals = []

    if all_pass:

        signals.append(
            "SPF, DKIM and DMARC all passed"
        )

    else:

        signals.append(
            f"Authentication not fully passed "
            f"(spf={auth['spf']}, "
            f"dkim={auth['dkim']}, "
            f"dmarc={auth['dmarc']})"
        )

    if history is None:

        signals.append(
            "Sender has never been seen before"
        )

    else:

        signals.append(
            f"Known sender "
            f"({history['message_count']} earlier message(s))"
        )

    if best_lookalike:

        signals.append(
            best_lookalike["reason"]
        )

    if (
        domain_info
        and domain_info.get("domain_age_days") is not None
    ):

        signals.append(
            f"Sender domain is "
            f"{domain_info['domain_age_days']} day(s) old"
        )

    # Add F6 signals without duplicating
    # the first-time sender explanation.

    signals.extend(
        item
        for item in behaviour.get("signals", [])
        if item != "Sender has no prior contact history"
    )

    # ----------------------------------------------
    # RESULT
    # ----------------------------------------------

    return {

        "filename": email.get("filename", ""),

        "message_id": email.get("message_id", ""),

        "sender_name": email.get("sender_name", ""),

        "sender_email": sender_email,

        "sender_domain": sender_domain,

        "subject": email.get("subject", ""),

        "authentication": auth,

        "auth_all_pass": all_pass,

        "known_sender": history is not None,

        "sender_message_count": (
            history["message_count"]
            if history else 0
        ),

        "domain_is_trusted": (
            sender_domain in trusted_domains
        ),

        "domain_seen_in_baseline": (
            sender_domain in known_domains
        ),

        "lookalike": best_lookalike,

        "domain_age_days": (
            domain_info.get("domain_age_days")
            if domain_info else None
        ),

        "rdap_status": (
            (domain_info or {})
            .get("rdap", {})
            .get("status")
        ),

        "behaviour": behaviour,

        "signals": signals
    }


# --------------------------------------------------
# ANALYZE EMAIL USING JSON BASELINE
# --------------------------------------------------

def analyze_email(
    raw_bytes: bytes,
    baseline: dict,
    trusted_domains: set,
    domain_cache: dict | None = None,
    check_domain: bool = True,
    source_name: str = "",
    style_profile: dict | None = None,
    enable_llama: bool = False
):

    email = extract_email_data_from_bytes(
        raw_bytes,
        source_name=source_name
    )

    sender_email = (
        email.get("sender_email") or ""
    ).lower()

    history = baseline.get(sender_email)

    known_domains = set()

    for entry in baseline.values():

        known_domains.update(
            d.lower()
            for d in entry.get("domains", [])
        )

    known_message_ids = (
        get_baseline_message_ids(baseline)
    )

    use_file_cache = domain_cache is None

    cache = (
        load_cache()
        if use_file_cache
        else domain_cache
    ) if check_domain else None

    def domain_info_fn(domain):

        return (
            analyze_domain(domain, cache)
            if check_domain
            else None
        )

    result = _build_result(
        email,
        history,
        known_domains,
        trusted_domains,
        domain_info_fn,
        known_message_ids=known_message_ids
    )

    # F7 + optional Llama

    result = apply_intelligence_features(
        result,
        email,
        style_profile=style_profile,
        enable_llama=enable_llama
    )

    if check_domain and use_file_cache:

        save_cache(cache)

    return result


# --------------------------------------------------
# ANALYZE EMAIL USING SQLITE STORE
# --------------------------------------------------

def analyze_email_store(
    raw_bytes: bytes,
    store,
    trusted_domains: set | None = None,
    check_domain: bool = True,
    source_name: str = "",
    min_messages: int = 3,
    enable_llama: bool = False,
    save: bool = False
):

    # ----------------------------------------------
    # F1: PARSE EMAIL
    # ----------------------------------------------

    email = extract_email_data_from_bytes(
        raw_bytes,
        source_name=source_name
    )

    sender_email = (
        email.get("sender_email") or ""
    ).lower()

    # ----------------------------------------------
    # F3: CONTACT HISTORY
    # ----------------------------------------------

    history = store.get_contact(
        sender_email
    )

    known_domains = store.known_domains()

    if trusted_domains is None:

        trusted_domains = store.trusted_domains(
            min_messages
        )

    # ----------------------------------------------
    # F5: DOMAIN CACHE
    # ----------------------------------------------

    cache = (
        store.load_domain_cache()
        if check_domain
        else None
    )

    def domain_info_fn(domain):

        return (
            analyze_domain(domain, cache)
            if check_domain
            else None
        )

    # ----------------------------------------------
    # F6: KNOWN THREADS
    # ----------------------------------------------

    known_ids = get_store_message_ids(
        store
    )

    # ----------------------------------------------
    # CORE ENGINE
    # ----------------------------------------------

    result = _build_result(
        email,
        history,
        known_domains,
        trusted_domains,
        domain_info_fn,
        known_message_ids=known_ids
    )

    # ----------------------------------------------
    # F7: HISTORICAL WRITING STYLE
    # ----------------------------------------------

    style_profile = get_style_profile(
        store.conn,
        sender_email
    )

    # ----------------------------------------------
    # F7: LLAMA / RULE FALLBACK
    # ----------------------------------------------

    result = apply_intelligence_features(
        result,
        email,
        style_profile=style_profile,
        enable_llama=enable_llama
    )

    # ----------------------------------------------
    # SAVE DOMAIN CACHE
    # ----------------------------------------------

    if check_domain:

        store.save_domain_cache(cache)

    # ----------------------------------------------
    # SAVE RESULT
    # ----------------------------------------------

    if save:

        result["result_id"] = store.save_result(
            result,
            email.get("message_id")
        )

    return result


# --------------------------------------------------
# COMMAND LINE DEMO
# --------------------------------------------------

if __name__ == "__main__":

    if len(sys.argv) < 2:

        print(
            "Usage: python src/engine/engine.py <file.eml>"
        )

        sys.exit(1)

    input_file = Path(sys.argv[1])

    with open(input_file, "rb") as fh:

        raw_bytes = fh.read()

    output = analyze_email(
        raw_bytes,
        load_baseline(),
        load_trusted_domains(),
        source_name=input_file.name
    )

    print(
        json.dumps(
            output,
            indent=2,
            ensure_ascii=False
        )
    )
