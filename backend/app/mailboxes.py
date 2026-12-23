"""Step 4: connect Gmail, learn the baseline from it and scan new mail.

Security notes
- The sign-in "state" is signed and tied to the user and organization, and a
  short-lived cookie ties it to the browser that started it, so nobody can
  connect their own mailbox into someone else's organization.
- PKCE protects the one-time Google code.
- Refresh tokens are encrypted before saving and are never returned.
"""

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.app import config, crypto, gmail, service
from backend.app.audit import audit
from backend.app.db import get_db
from backend.app.models import Mailbox, MailboxMessage, Scan, User, utcnow
from backend.app.security import get_current_user

router = APIRouter()

FLOW_COOKIE = "tg_gmail_flow"
FLOW_COOKIE_PATH = "/api/v1/integrations/gmail"
SCAN_LIMIT = 50
# The newest week is what "Check new mail" checks, so learning leaves it out.
# Otherwise a lookalike email from last week would be learned as normal mail.
RECENT_DAYS = 7


# ---------- helpers ----------

def _state_token(user, nonce):
    payload = {
        "sub": str(user.id),
        "org": str(user.org_id),
        "purpose": "gmail_connect",
        "nonce": nonce,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm="HS256")


def _org_mailbox(db, user, mailbox_id):
    mailbox = db.scalar(
        select(Mailbox).where(Mailbox.id == mailbox_id, Mailbox.org_id == user.org_id)
    )
    if mailbox is None:
        raise HTTPException(404, "Mailbox not found.")
    return mailbox


def _seen_ids(db, mailbox_id, kinds=None):
    query = select(MailboxMessage.provider_message_id).where(MailboxMessage.mailbox_id == mailbox_id)
    if kinds:
        query = query.where(MailboxMessage.kind.in_(kinds))
    return set(db.scalars(query))


def _mark_reconnect(db, mailbox, message):
    db.rollback()
    mailbox = db.get(Mailbox, mailbox.id)
    mailbox.status = "reconnect_needed"
    mailbox.last_error = message[:300]
    db.commit()
    raise HTTPException(409, message)


def _mailbox_view(db, mailbox):
    def count(kind):
        return db.scalar(
            select(func.count()).select_from(MailboxMessage)
            .where(MailboxMessage.mailbox_id == mailbox.id, MailboxMessage.kind == kind)
        )

    return {
        "id": mailbox.id,
        "provider": mailbox.provider,
        "email_address": mailbox.email_address,
        "status": mailbox.status,
        "last_error": mailbox.last_error,
        "connected_at": mailbox.connected_at,
        "last_sync_at": mailbox.last_sync_at,
        "baseline_messages": count("baseline"),
        "scanned_messages": count("scan"),
    }


# ---------- connect ----------

@router.get("/api/v1/integrations/gmail/connect")
def gmail_connect(user: User = Depends(get_current_user)):
    """Start Google sign-in. The dashboard opens the returned URL."""
    if not gmail.configured():
        raise HTTPException(
            503,
            "Gmail is not set up on this server yet. Add TRUSTGAP_GOOGLE_CLIENT_ID and "
            "TRUSTGAP_GOOGLE_CLIENT_SECRET to backend/.env, then restart the server.",
        )
    nonce = secrets.token_urlsafe(24)
    verifier, challenge = gmail.new_pkce_pair()
    response = JSONResponse({"url": gmail.build_auth_url(_state_token(user, nonce), challenge)})
    response.set_cookie(
        FLOW_COOKIE,
        f"{nonce}.{verifier}",
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=config.GOOGLE_REDIRECT_URI.startswith("https://"),
        path=FLOW_COOKIE_PATH,
    )
    return response


@router.get("/api/v1/integrations/gmail/callback", include_in_schema=False)
def gmail_callback(
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
    db: Session = Depends(get_db),
):
    """Google sends the browser back here after sign-in."""

    def finish(result, reason=""):
        target = f"/app/?mailbox={result}" + (f"&reason={quote(reason)}" if reason else "")
        response = RedirectResponse(target, status_code=303)
        response.delete_cookie(FLOW_COOKIE, path=FLOW_COOKIE_PATH)
        return response

    if error:
        return finish("error", "Google sign-in was cancelled." if error == "access_denied" else f"Google returned: {error}")

    try:
        payload = jwt.decode(state, config.SECRET_KEY, algorithms=["HS256"])
        if payload.get("purpose") != "gmail_connect":
            raise ValueError("wrong purpose")
        nonce, _, verifier = request.cookies.get(FLOW_COOKIE, "").partition(".")
        if not nonce or not verifier or not secrets.compare_digest(nonce, payload["nonce"]):
            raise ValueError("browser mismatch")
        user = db.get(User, uuid.UUID(payload["sub"]))
        if user is None or str(user.org_id) != payload["org"]:
            raise ValueError("unknown user")
    except (jwt.PyJWTError, ValueError, KeyError):
        return finish("error", "This sign-in expired or was started in another browser. Click Connect Gmail again.")

    try:
        tokens = gmail.exchange_code(code, verifier)
        granted = set((tokens.get("scope") or "").split())
        if not set(config.GMAIL_SCOPES) <= granted:
            return finish("error", "Gmail permission was not given. On Google's screen, tick the box to view your email.")
        refresh_token = tokens.get("refresh_token")
        if not refresh_token:
            return finish("error", "Google did not give lasting access. Remove TrustGap under Google Account > Security > Third-party access, then connect again.")
        email = gmail.get_profile(tokens["access_token"])["emailAddress"].strip().lower()
    except gmail.GmailError as exc:
        return finish("error", str(exc))

    mailbox = db.scalar(select(Mailbox).where(
        Mailbox.org_id == user.org_id, Mailbox.provider == "gmail", Mailbox.email_address == email,
    ))
    if mailbox is None:
        mailbox = Mailbox(org_id=user.org_id, provider="gmail", email_address=email,
                          refresh_token_encrypted="")
        db.add(mailbox)
    mailbox.refresh_token_encrypted = crypto.encrypt(refresh_token)
    mailbox.status = "connected"
    mailbox.last_error = None
    mailbox.connected_by = user.id
    mailbox.connected_at = utcnow()
    db.flush()
    audit(db, user, "mailbox.connected", str(mailbox.id), {"provider": "gmail", "email": email})
    db.commit()
    return finish("connected")


# ---------- use ----------

@router.get("/api/v1/mailboxes")
def list_mailboxes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    boxes = db.scalars(select(Mailbox).where(Mailbox.org_id == user.org_id).order_by(Mailbox.id))
    return [_mailbox_view(db, box) for box in boxes]


def _download(token, message_ids, failed):
    """Download emails several at a time; skip ones that fail or are too large."""
    emails = []
    for message_id, raw in gmail.fetch_raw_messages(token, message_ids):
        if isinstance(raw, Exception):
            failed.append({"message": message_id, "error": str(raw)})
        elif len(raw) > config.MAX_UPLOAD_BYTES:
            failed.append({"message": message_id, "error": "Too large to check"})
        else:
            emails.append((message_id, raw))
    return emails


@router.post("/api/v1/mailboxes/{mailbox_id}/baseline")
def mailbox_baseline(
    mailbox_id: int,
    days: int = Query(60, ge=RECENT_DAYS + 1, le=365),
    batch: int = Query(40, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Learn contacts from inbox mail that is between 7 and `days` days old.

    Each call reads at most `batch` new emails and says how many are
    `remaining`, so the dashboard calls again and shows progress.
    """
    mailbox = _org_mailbox(db, user, mailbox_id)
    failed = []
    query = f"in:inbox newer_than:{days}d older_than:{RECENT_DAYS}d"
    try:
        token = gmail.refresh_access_token(crypto.decrypt(mailbox.refresh_token_encrypted))
        ids = gmail.list_message_ids(token, query, config.GMAIL_MAX_MESSAGES)
        seen = _seen_ids(db, mailbox.id)
        new_ids = [message_id for message_id in ids if message_id not in seen]
        todo = new_ids[:batch]
        emails = _download(token, todo, failed)
    except gmail.ReconnectNeeded as exc:
        _mark_reconnect(db, mailbox, str(exc))
    except gmail.GmailError as exc:
        raise HTTPException(502, str(exc))

    store = service.open_store(service.org_store_path(user.org_id))
    try:
        outcome = service.import_baseline(store, [(f"gmail-{mid}.eml", raw) for mid, raw in emails])
    finally:
        store.close()

    learned = {message_id for message_id, _ in emails}
    for message_id in todo:
        # An email that could not be read is marked "skipped", so the next call moves on.
        kind = "baseline" if message_id in learned else "skipped"
        db.add(MailboxMessage(mailbox_id=mailbox.id, provider_message_id=message_id, kind=kind))
    mailbox.last_sync_at = utcnow()
    mailbox.status, mailbox.last_error = "connected", None
    if todo:
        audit(db, user, "mailbox.baseline", str(mailbox.id), {"added": outcome["added"], "days": days})
    db.commit()
    return {
        "messages_found": len(ids),
        "already_used": len(ids) - len(new_ids),
        "processed": len(todo),
        "remaining": len(new_ids) - len(todo),
        **outcome,
        "failed": outcome["failed"] + failed,
    }


@router.post("/api/v1/mailboxes/{mailbox_id}/scan")
def mailbox_scan(
    mailbox_id: int,
    days: int = Query(RECENT_DAYS, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Check inbox mail of the last `days` days that TrustGap has not checked yet."""
    mailbox = _org_mailbox(db, user, mailbox_id)
    counts = {"high": 0, "medium": 0, "low": 0}
    failed = []
    store = service.open_store(service.org_store_path(user.org_id))
    try:
        found, already_seen = _scan_new_mail(db, user, mailbox, store, days, counts, failed)
    except gmail.ReconnectNeeded as exc:
        _mark_reconnect(db, mailbox, str(exc))
    except gmail.GmailError as exc:
        raise HTTPException(502, str(exc))
    finally:
        store.close()

    mailbox.last_sync_at = utcnow()
    mailbox.status, mailbox.last_error = "connected", None
    scanned = sum(counts.values())
    audit(db, user, "mailbox.scanned", str(mailbox.id), {"scanned": scanned, **counts})
    db.commit()
    return {
        "messages_found": found,
        "already_seen": already_seen,
        "scanned": scanned,
        **counts,
        "failed": failed,
    }


def _scan_new_mail(db, user, mailbox, store, days, counts, failed):
    """Scan inbox mail not checked yet. Fills counts and failed; returns (found, already_seen)."""
    token = gmail.refresh_access_token(crypto.decrypt(mailbox.refresh_token_encrypted))
    ids = gmail.list_message_ids(token, f"in:inbox newer_than:{days}d", SCAN_LIMIT)
    checked = _seen_ids(db, mailbox.id, kinds=("scan",))
    new_ids = [message_id for message_id in ids if message_id not in checked]
    new_ids.reverse()  # oldest first, so history builds in order

    # Before Step 4.1, learning also read the newest week. Those emails are
    # checked now as well; their existing row is updated instead of added.
    earlier = {}
    if new_ids:
        earlier = {
            row.provider_message_id: row
            for row in db.scalars(select(MailboxMessage).where(
                MailboxMessage.mailbox_id == mailbox.id,
                MailboxMessage.provider_message_id.in_(new_ids),
            ))
        }

    for message_id, raw in _download(token, new_ids, failed):
        result = service.scan_email(store, f"gmail-{message_id}.eml", raw)
        result["source"] = {"provider": "gmail", "mailbox": mailbox.email_address}
        level = result["risk"]["level"]
        scan = Scan(
            org_id=user.org_id,
            filename=f"Gmail {message_id}"[:255],
            message_id=(result.get("message_id") or "")[:512] or None,
            sender_email=(result.get("sender_email") or "")[:320],
            subject=(result.get("subject") or "")[:1000],
            risk_score=result["risk"]["score"],
            risk_level=level,
            result=result,
        )
        db.add(scan)
        db.flush()
        row = earlier.get(message_id)
        if row is None:
            db.add(MailboxMessage(mailbox_id=mailbox.id, provider_message_id=message_id,
                                  kind="scan", scan_id=scan.id))
        else:
            row.kind, row.scan_id = "scan", scan.id
        if level == "low":
            # Normal mail becomes part of the history, like in a real inbox.
            service.import_baseline(store, [(f"gmail-{message_id}.eml", raw)])
        counts[level] += 1

    return len(ids), len(ids) - len(new_ids)


@router.delete("/api/v1/mailboxes/{mailbox_id}")
def mailbox_disconnect(
    mailbox_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove the mailbox and give its Google access back. Past scans stay."""
    mailbox = _org_mailbox(db, user, mailbox_id)
    try:
        gmail.revoke(crypto.decrypt(mailbox.refresh_token_encrypted))
    except ValueError:
        pass
    db.execute(delete(MailboxMessage).where(MailboxMessage.mailbox_id == mailbox.id))
    email = mailbox.email_address
    db.delete(mailbox)
    audit(db, user, "mailbox.removed", str(mailbox_id), {"email": email})
    db.commit()
    return {"id": mailbox_id, "removed": True}
