"""Connects the API to the existing TrustGap engine in src/.

Nothing in src/ is changed: the desktop app and this API call the same
engine functions, so both give the same results for the same email.
"""

import sqlite3

from src.engine.engine import analyze_email_store
from src.parser.email_parser import extract_email_data_from_bytes
from src.store.db import Store
from src.writing_style.style_store import ensure_style_schema, update_style_profile

from backend.app import config
from backend.app.risk import score_result

DECISIONS = ("quarantine", "safe", "escalate")


def org_store_path(org_id):
    """Each organization gets its own engine memory file."""
    return config.ORG_DATA_DIR / f"{org_id}.db"


def open_store(path):
    """Open an engine store and make sure every table exists."""
    store = Store(path)  # creates the folder and tables
    # FastAPI may open and use the store on different threads within one
    # request, so reopen the connection without SQLite's thread check.
    store.conn.close()
    store.conn = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
    store.conn.row_factory = sqlite3.Row
    # update_style_profile() expects these tables, so create them up front.
    ensure_style_schema(store.conn)
    return store


def import_baseline(store, files):
    """Add known-good emails to the contact history.

    files: list of (filename, raw_bytes). Returns counts per outcome.
    """
    added = duplicates = 0
    failed = []

    for filename, raw in files:
        try:
            email = extract_email_data_from_bytes(raw, source_name=filename)
            if store.add_message(email, commit=False):
                update_style_profile(store.conn, email)
                added += 1
            else:
                duplicates += 1
        except Exception as exc:  # one bad file must not stop the rest
            failed.append({"filename": filename, "error": str(exc)[:200]})

    store.commit()

    return {
        "received": len(files),
        "added": added,
        "duplicates": duplicates,
        "failed": failed,
        "contacts": store.count_contacts(),
        "trusted_domains": sorted(
            store.trusted_domains(config.TRUSTED_MIN_MESSAGES)
        ),
    }


def scan_email(store, filename, raw):
    """Run the engine on one email and add the risk score."""
    result = analyze_email_store(
        raw_bytes=raw,
        store=store,
        trusted_domains=store.trusted_domains(config.TRUSTED_MIN_MESSAGES),
        check_domain=config.CHECK_DOMAIN,
        source_name=filename,
        enable_llama=config.ENABLE_LLAMA,
        save=False,
    )
    result["risk"] = score_result(result)
    return result


def scan_summary(scan):
    """Short form used in lists: what the queue needs, nothing more."""
    return {
        "id": scan.id,
        "created_at": scan.created_at,
        "sender_email": scan.sender_email,
        "subject": scan.subject,
        "risk_score": scan.risk_score,
        "risk_level": scan.risk_level,
        "decision": scan.decision,
    }


def scan_detail(scan):
    return {
        **scan_summary(scan),
        "decided_at": scan.decided_at,
        **scan.result,
    }
