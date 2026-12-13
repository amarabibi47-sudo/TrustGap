
"""F7 SQLite persistence. No raw email body is stored."""

import hashlib
import json
from datetime import datetime, timezone

from src.writing_style.writing_style_analyzer import (
    new_profile,
    update_profile
)


def ensure_style_schema(conn):

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS writing_style_profiles (
        sender_email TEXT PRIMARY KEY,
        profile_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS writing_style_messages (
        message_key TEXT PRIMARY KEY,
        sender_email TEXT NOT NULL,
        word_count INTEGER NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_style_sender
    ON writing_style_messages(sender_email);
    """)

    conn.commit()


def _message_key(email):

    message_id = (
        email.get("message_id") or ""
    ).strip()

    if message_id:

        source = message_id

    else:

        source = "|".join([
            email.get("sender_email", ""),
            email.get("date", ""),
            email.get("subject", ""),
            email.get("body", "")
        ])

    return hashlib.sha256(
        source.encode("utf-8", errors="replace")
    ).hexdigest()


def update_style_profile(conn, email):

    sender = (
        email.get("sender_email") or ""
    ).strip().lower()

    if not sender:
        return False

    body = email.get("body") or ""

    if not body.strip():
        return False

    from src.writing_style.writing_style_analyzer import (
        extract_style_features
    )

    extracted = extract_style_features(body)

    if extracted["word_count"] == 0:
        return False

    key = _message_key(email)

    cur = conn.execute(
        """
        INSERT OR IGNORE INTO writing_style_messages
        (message_key, sender_email, word_count)
        VALUES (?, ?, ?)
        """,
        (key, sender, extracted["word_count"])
    )

    # Same message must never increase the profile twice.
    if cur.rowcount == 0:
        return False

    row = conn.execute(
        """
        SELECT profile_json
        FROM writing_style_profiles
        WHERE sender_email = ?
        """,
        (sender,)
    ).fetchone()

    if row:

        profile = json.loads(row[0])

    else:

        profile = new_profile()

    profile = update_profile(profile, body)

    conn.execute(
        """
        INSERT INTO writing_style_profiles
        (sender_email, profile_json, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(sender_email) DO UPDATE SET
            profile_json = excluded.profile_json,
            updated_at = excluded.updated_at
        """,
        (
            sender,
            json.dumps(profile),
            datetime.now(timezone.utc).isoformat()
        )
    )

    return True


def get_style_profile(conn, sender_email):

    ensure_style_schema(conn)

    sender = (
        sender_email or ""
    ).strip().lower()

    row = conn.execute(
        """
        SELECT profile_json
        FROM writing_style_profiles
        WHERE sender_email = ?
        """,
        (sender,)
    ).fetchone()

    if not row:
        return None

    return json.loads(row[0])
