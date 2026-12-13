
"""TrustGap Store (SQLite) - patched with F6 thread-history lookup."""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = PROJECT_ROOT / "dataset" / "processed" / "trustgap.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    sender_email TEXT PRIMARY KEY, sender_name TEXT,
    message_count INTEGER NOT NULL DEFAULT 0, first_seen TEXT, last_seen TEXT);
CREATE TABLE IF NOT EXISTS contact_domains (
    sender_email TEXT, domain TEXT, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sender_email, domain));
CREATE TABLE IF NOT EXISTS contact_names (
    sender_email TEXT, display_name TEXT, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sender_email, display_name));
CREATE TABLE IF NOT EXISTS contact_reply_to (
    sender_email TEXT, reply_to TEXT, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sender_email, reply_to));
CREATE TABLE IF NOT EXISTS contact_hours (
    sender_email TEXT, hour INTEGER, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sender_email, hour));
CREATE TABLE IF NOT EXISTS contact_recipients (
    sender_email TEXT, recipient TEXT, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sender_email, recipient));
CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY, sender_email TEXT, sent_at TEXT);
CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages (sender_email);
CREATE TABLE IF NOT EXISTS domain_cache (
    domain TEXT PRIMARY KEY, entry_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT, message_id TEXT, filename TEXT,
    sender_email TEXT, result_json TEXT NOT NULL, created_at TEXT NOT NULL,
    analyst_verdict TEXT);
"""


def parse_date(value):

    if not value:
        return None

    try:
        dt = parsedate_to_datetime(value)

    except (TypeError, ValueError, IndexError):
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt


def get_domain(address):

    return (
        address.split("@")[-1].lower()
        if "@" in address else ""
    )


class Store:

    def __init__(self, path=DEFAULT_DB):

        if str(path) != ":memory:":
            Path(path).parent.mkdir(
                parents=True,
                exist_ok=True
            )

        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row

        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self):
        self.conn.close()

    def _bump(self, table, col, sender, value):

        self.conn.execute(
            f"INSERT INTO {table} (sender_email, {col}, n) VALUES (?, ?, 1) "
            f"ON CONFLICT(sender_email, {col}) DO UPDATE SET n = n + 1",
            (sender, value),
        )

    def add_message(self, email, commit=True):

        sender = (
            email.get("sender_email") or ""
        ).lower().strip()

        if not sender:
            return False

        dt = parse_date(
            email.get("date", "")
        )

        sent_at = (
            dt.astimezone(timezone.utc).isoformat()
            if dt else None
        )

        message_id = email.get("message_id") or hashlib.sha1(
            f"{sender}|{email.get('date','')}|{email.get('subject','')}".encode()
        ).hexdigest()

        cur = self.conn.execute(
            "INSERT OR IGNORE INTO messages "
            "(message_id, sender_email, sent_at) VALUES (?, ?, ?)",
            (message_id, sender, sent_at)
        )

        if cur.rowcount == 0:
            return False

        self.conn.execute(
            "INSERT INTO contacts "
            "(sender_email, sender_name, message_count, first_seen, last_seen) "
            "VALUES (?, ?, 1, ?, ?) "
            "ON CONFLICT(sender_email) DO UPDATE SET "
            "sender_name = CASE WHEN excluded.sender_name != '' "
            "THEN excluded.sender_name ELSE sender_name END, "
            "message_count = message_count + 1, "
            "first_seen = CASE WHEN excluded.first_seen IS NOT NULL "
            "AND (first_seen IS NULL OR excluded.first_seen < first_seen) "
            "THEN excluded.first_seen ELSE first_seen END, "
            "last_seen = CASE WHEN excluded.last_seen IS NOT NULL "
            "AND (last_seen IS NULL OR excluded.last_seen > last_seen) "
            "THEN excluded.last_seen ELSE last_seen END",
            (
                sender,
                email.get("sender_name", "") or "",
                sent_at,
                sent_at
            )
        )

        domain = get_domain(sender)

        if domain:
            self._bump(
                "contact_domains",
                "domain",
                sender,
                domain
            )

        if email.get("sender_name"):
            self._bump(
                "contact_names",
                "display_name",
                sender,
                email["sender_name"]
            )

        if email.get("reply_to"):
            self._bump(
                "contact_reply_to",
                "reply_to",
                sender,
                email["reply_to"]
            )

        # Store primary recipient and CC recipients.
        recipient_values = []

        primary_recipient = (
            email.get("receiver_email") or ""
        ).strip().lower()

        if primary_recipient:
            recipient_values.append(primary_recipient)

        for item in email.get("cc_recipients", []) or []:

            if isinstance(item, dict):
                address = (
                    item.get("email") or ""
                ).strip().lower()

            else:
                address = str(item).strip().lower()

            if address:
                recipient_values.append(address)

        for recipient in set(recipient_values):

            self._bump(
                "contact_recipients",
                "recipient",
                sender,
                recipient
            )

        if dt:
            self._bump(
                "contact_hours",
                "hour",
                sender,
                dt.hour
            )

        if commit:
            self.conn.commit()

        return True

    def commit(self):
        self.conn.commit()

    def get_contact(self, sender_email):

        sender = sender_email.lower().strip()

        row = self.conn.execute(
            "SELECT * FROM contacts WHERE sender_email = ?",
            (sender,)
        ).fetchone()

        if row is None:
            return None

        def values(table, col):

            return [
                r[0]
                for r in self.conn.execute(
                    f"SELECT {col} FROM {table} "
                    "WHERE sender_email = ? ORDER BY n DESC",
                    (sender,)
                )
            ]

        return {
            "sender_email": row["sender_email"],
            "sender_name": row["sender_name"],
            "message_count": row["message_count"],
            "first_seen": row["first_seen"],
            "last_seen": row["last_seen"],
            "domains": values("contact_domains", "domain"),
            "display_names": values("contact_names", "display_name"),
            "reply_to_addresses": values("contact_reply_to", "reply_to"),
            "recipients": values("contact_recipients", "recipient"),
            "hour_counts": {
                r["hour"]: r["n"]
                for r in self.conn.execute(
                    "SELECT hour, n FROM contact_hours "
                    "WHERE sender_email = ?",
                    (sender,)
                )
            },
        }

    def known_message_ids(self):

        """IDs already present in the baseline."""

        return {
            str(r[0]).strip().lower()
            for r in self.conn.execute(
                "SELECT message_id FROM messages "
                "WHERE message_id IS NOT NULL"
            )
        }

    def known_domains(self):

        return {
            r[0]
            for r in self.conn.execute(
                "SELECT DISTINCT domain FROM contact_domains"
            )
        }

    def trusted_domains(self, min_messages=3):

        return {
            r[0]
            for r in self.conn.execute(
                "SELECT domain FROM contact_domains "
                "GROUP BY domain HAVING SUM(n) >= ?",
                (min_messages,)
            )
        }

    def count_contacts(self):

        return self.conn.execute(
            "SELECT COUNT(*) FROM contacts"
        ).fetchone()[0]

    def count_messages(self):

        return self.conn.execute(
            "SELECT COUNT(*) FROM messages"
        ).fetchone()[0]

    def load_domain_cache(self):

        return {
            r["domain"]: json.loads(r["entry_json"])
            for r in self.conn.execute(
                "SELECT domain, entry_json FROM domain_cache"
            )
        }

    def save_domain_cache(self, cache):

        self.conn.executemany(
            "INSERT INTO domain_cache (domain, entry_json) VALUES (?, ?) "
            "ON CONFLICT(domain) DO UPDATE SET "
            "entry_json = excluded.entry_json",
            [
                (domain, json.dumps(value))
                for domain, value in cache.items()
            ]
        )

        self.conn.commit()

    def save_result(self, result, message_id=None):

        cur = self.conn.execute(
            "INSERT INTO results "
            "(message_id, filename, sender_email, result_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                message_id,
                result.get("filename", ""),
                result.get("sender_email", ""),
                json.dumps(result, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat()
            )
        )

        self.conn.commit()

        return cur.lastrowid

    def list_results(self, limit=100):

        rows = self.conn.execute(
            "SELECT id, created_at, analyst_verdict, result_json "
            "FROM results ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()

        return [
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "analyst_verdict": r["analyst_verdict"],
                **json.loads(r["result_json"])
            }
            for r in rows
        ]

    def set_verdict(self, result_id, verdict):

        self.conn.execute(
            "UPDATE results SET analyst_verdict = ? WHERE id = ?",
            (verdict, result_id)
        )

        self.conn.commit()


def build_from_json(json_path, store=None, limit=None):

    store = store or Store()

    with open(json_path, "r", encoding="utf-8") as fh:
        emails = json.load(fh)

    added = 0

    for i, email in enumerate(emails):

        if limit and i >= limit:
            break

        if store.add_message(email, commit=False):
            added += 1

    store.commit()

    return store, added


if __name__ == "__main__":

    import sys
    import time

    src = (
        sys.argv[1]
        if len(sys.argv) > 1
        else str(
            PROJECT_ROOT / "dataset" / "processed"
            / "enron_parsed_sample.json"
        )
    )

    start = time.time()

    st, n = build_from_json(src)

    print(f"Added {n} messages from {src}")

    print(
        f"Contacts: {st.count_contacts()}   "
        f"Messages: {st.count_messages()}"
    )

    print(
        f"Database: {DEFAULT_DB}   "
        f"({time.time() - start:.1f} s)"
    )
