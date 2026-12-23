"""Gmail connection: Google sign-in (OAuth 2.0) and read-only Gmail API calls.

Only the gmail.readonly permission is used: TrustGap can read mail but never
send, move or delete it.
"""

import base64
import hashlib
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

import requests

from backend.app import config

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
TIMEOUT = 20

# Emails are downloaded a few at a time. Gmail allows about 50 message
# downloads per second per user, so 6 at once stays well inside that.
FETCH_WORKERS = 6
RETRIES = 2
RETRY_WAIT = 1.0  # seconds; doubles on each retry
_local = threading.local()


class GmailError(Exception):
    """Gmail or Google sign-in returned an error."""


class ReconnectNeeded(GmailError):
    """The saved permission no longer works; the mailbox must be connected again."""


def configured() -> bool:
    return bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)


def new_pkce_pair():
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def build_auth_url(state: str, code_challenge: str) -> str:
    params = {
        "client_id": config.GOOGLE_CLIENT_ID,
        "redirect_uri": config.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(config.GMAIL_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def _post_token(data: dict):
    try:
        return requests.post(TOKEN_URL, data=data, timeout=TIMEOUT)
    except requests.RequestException:
        raise GmailError("Could not reach Google. Check the internet connection.")


def exchange_code(code: str, code_verifier: str) -> dict:
    response = _post_token({
        "code": code,
        "client_id": config.GOOGLE_CLIENT_ID,
        "client_secret": config.GOOGLE_CLIENT_SECRET,
        "redirect_uri": config.GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    })
    if response.status_code == 401:
        raise GmailError("Google did not accept the client secret in backend/.env (401).")
    if response.status_code != 200:
        raise GmailError(f"Google sign-in failed ({response.status_code}).")
    return response.json()


def refresh_access_token(refresh_token: str) -> str:
    response = _post_token({
        "client_id": config.GOOGLE_CLIENT_ID,
        "client_secret": config.GOOGLE_CLIENT_SECRET,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    })
    if response.status_code == 400 and "invalid_grant" in response.text:
        raise ReconnectNeeded("Gmail access expired or was removed. Connect Gmail again.")
    if response.status_code != 200:
        raise GmailError(f"Could not renew Gmail access ({response.status_code}).")
    return response.json()["access_token"]


def _session() -> requests.Session:
    """One connection per thread, kept open between requests."""
    session = getattr(_local, "session", None)
    if session is None:
        session = _local.session = requests.Session()
    return session


def _should_retry(response) -> bool:
    if response.status_code in (429, 500, 502, 503, 504):
        return True
    # Gmail sometimes reports its per-user rate limit as 403.
    return response.status_code == 403 and "ratelimitexceeded" in response.text.lower()


def _get(access_token: str, path: str, params=None) -> dict:
    for attempt in range(RETRIES + 1):
        wait = RETRY_WAIT * (2 ** attempt)
        try:
            response = _session().get(
                f"{API}{path}",
                headers={"Authorization": f"Bearer {access_token}"},
                params=params,
                timeout=TIMEOUT,
            )
        except requests.RequestException:
            if attempt == RETRIES:
                raise GmailError("Could not reach Gmail. Check the internet connection.")
            time.sleep(wait)
            continue
        if _should_retry(response) and attempt < RETRIES:
            time.sleep(wait)
            continue
        break
    if response.status_code == 401:
        raise ReconnectNeeded("Gmail refused the saved access. Connect Gmail again.")
    if response.status_code != 200:
        raise GmailError(f"Gmail returned an error ({response.status_code}).")
    return response.json()


def get_profile(access_token: str) -> dict:
    return _get(access_token, "/profile")


def list_message_ids(access_token: str, query: str, limit: int) -> list[str]:
    """Newest first, at most `limit` ids."""
    ids, page_token = [], None
    while len(ids) < limit:
        params = {"q": query, "maxResults": min(100, limit - len(ids))}
        if page_token:
            params["pageToken"] = page_token
        body = _get(access_token, "/messages", params)
        ids.extend(item["id"] for item in body.get("messages", []))
        page_token = body.get("nextPageToken")
        if not page_token:
            break
    return ids[:limit]


def get_raw_message(access_token: str, message_id: str) -> bytes:
    body = _get(access_token, f"/messages/{message_id}", {"format": "raw"})
    raw = body.get("raw", "")
    return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))


def _raw_or_error(access_token, message_id):
    try:
        return get_raw_message(access_token, message_id)
    except ReconnectNeeded:
        raise
    except GmailError as exc:
        return exc


def fetch_raw_messages(access_token: str, message_ids: list[str]) -> list[tuple]:
    """Download several emails at once.

    Returns (message_id, raw_bytes_or_GmailError) in the same order as
    message_ids. ReconnectNeeded is raised, because no email can be read then.
    """
    if not message_ids:
        return []
    workers = min(FETCH_WORKERS, len(message_ids))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_raw_or_error, access_token, mid) for mid in message_ids]
        try:
            return [(mid, future.result()) for mid, future in zip(message_ids, futures)]
        except ReconnectNeeded:
            for future in futures:
                future.cancel()
            raise


def revoke(token: str) -> None:
    try:
        requests.post(REVOKE_URL, params={"token": token}, timeout=TIMEOUT)
    except requests.RequestException:
        pass  # Removing the mailbox locally still goes ahead.
