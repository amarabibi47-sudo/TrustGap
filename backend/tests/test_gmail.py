"""Gmail connection tests. Google is simulated, so no internet or account is needed.

    python -m pytest backend/tests -q
"""

import time
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from backend.app import config, gmail
from backend.app.db import get_db
from backend.app.main import app
from backend.app.models import MailboxMessage
from backend.tests.test_api import ATTACK, LEGIT, auth_header, client, make_eml  # noqa: F401

LEGIT_4 = make_eml(
    "accounts@silver-maple.example", "Monthly records 4",
    "Hello Hina,\n\nThe updated schedule will be discussed at the next checkpoint.\n\nRegards.",
    day=4,
)


class FakeGoogle:
    """Stands in for Google sign-in and the Gmail API."""

    def __init__(self):
        self.messages = {"m1": LEGIT[0], "m2": LEGIT[1], "m3": LEGIT[2], "m4": LEGIT_4, "m5": ATTACK}
        self.older = ["m3", "m2", "m1"]  # 7 to 60 days old, newest first like Gmail
        self.inbox = []  # the last 7 days
        self.broken = set()
        self.queries = []
        self.scope = config.GMAIL_SCOPES[0]
        self.expired = False
        self.revoked = []
        self.verifier = None

    def exchange_code(self, code, verifier):
        self.verifier = verifier
        return {"access_token": "fake-access", "refresh_token": "fake-refresh-token", "scope": self.scope}

    def refresh_access_token(self, refresh_token):
        assert refresh_token == "fake-refresh-token"
        if self.expired:
            raise gmail.ReconnectNeeded("Gmail access expired or was removed. Connect Gmail again.")
        return "fake-access"

    def get_profile(self, token):
        return {"emailAddress": "Hina.Aslam@company.example"}

    def list_message_ids(self, token, query, limit):
        assert query.startswith("in:inbox newer_than:")
        self.queries.append(query)
        return (self.older if "older_than:7d" in query else self.inbox)[:limit]

    def get_raw_message(self, token, message_id):
        if message_id in self.broken:
            raise gmail.GmailError("Gmail returned an error (500).")
        return self.messages[message_id]

    def revoke(self, token):
        self.revoked.append(token)


@pytest.fixture()
def google(monkeypatch):
    fake = FakeGoogle()
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_SECRET", "test-secret")
    for name in ("exchange_code", "refresh_access_token", "get_profile", "list_message_ids", "get_raw_message", "revoke"):
        monkeypatch.setattr(gmail, name, getattr(fake, name))
    return fake


def connect(client, headers, tamper=False, cookies=True):
    started = client.get("/api/v1/integrations/gmail/connect", headers=headers)
    assert started.status_code == 200
    query = parse_qs(urlparse(started.json()["url"]).query)
    assert query["client_id"] == ["test-client.apps.googleusercontent.com"]
    assert query["code_challenge_method"] == ["S256"] and query["access_type"] == ["offline"]
    state = query["state"][0] + ("x" if tamper else "")
    if not cookies:
        client.cookies.clear()
    return client.get(
        "/api/v1/integrations/gmail/callback", params={"code": "one-time-code", "state": state},
        follow_redirects=False,
    )


def test_connect_needs_google_settings(client, monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
    headers = auth_header(client)
    response = client.get("/api/v1/integrations/gmail/connect", headers=headers)
    assert response.status_code == 503 and "TRUSTGAP_GOOGLE_CLIENT_ID" in response.json()["detail"]


def test_full_gmail_flow(client, google):
    headers = auth_header(client)
    finished = connect(client, headers)
    assert finished.status_code == 303 and finished.headers["location"] == "/app/?mailbox=connected"
    assert google.verifier  # PKCE verifier came back from the browser cookie

    boxes = client.get("/api/v1/mailboxes", headers=headers)
    assert boxes.json()[0]["email_address"] == "hina.aslam@company.example"
    assert "fake-refresh-token" not in boxes.text and "refresh_token" not in boxes.text
    box_id = boxes.json()[0]["id"]

    # Learning goes in batches; the newest week is left for checking.
    first = client.post(f"/api/v1/mailboxes/{box_id}/baseline?batch=2", headers=headers).json()
    assert first["processed"] == 2 and first["remaining"] == 1 and first["added"] == 2
    second = client.post(f"/api/v1/mailboxes/{box_id}/baseline?batch=2", headers=headers).json()
    assert second["processed"] == 1 and second["remaining"] == 0 and second["added"] == 1
    assert "silver-maple.example" in second["trusted_domains"]
    assert google.queries[0] == "in:inbox newer_than:60d older_than:7d"

    google.inbox = ["m5", "m4"]
    scanned = client.post(f"/api/v1/mailboxes/{box_id}/scan", headers=headers).json()
    assert scanned["scanned"] == 2 and scanned["already_seen"] == 0
    assert scanned["high"] == 1 and scanned["low"] == 1
    assert google.queries[-1] == "in:inbox newer_than:7d"

    again = client.post(f"/api/v1/mailboxes/{box_id}/scan", headers=headers).json()
    assert again["scanned"] == 0 and again["already_seen"] == 2

    scans = client.get("/api/v1/scans", headers=headers).json()
    attack = next(scan for scan in scans if scan["risk_level"] == "high")
    detail = client.get(f"/api/v1/scans/{attack['id']}", headers=headers).json()
    assert detail["source"] == {"provider": "gmail", "mailbox": "hina.aslam@company.example"}
    assert detail["lookalike"]["trusted_domain"] == "silver-maple.example"

    view = client.get("/api/v1/mailboxes", headers=headers).json()[0]
    assert view["baseline_messages"] == 3 and view["scanned_messages"] == 2

    actions = [event["action"] for event in client.get("/api/v1/audit", headers=headers).json()]
    assert {"mailbox.connected", "mailbox.baseline", "mailbox.scanned"} <= set(actions)


def test_tampered_state_is_refused(client, google):
    headers = auth_header(client)
    finished = connect(client, headers, tamper=True)
    assert "mailbox=error" in finished.headers["location"]
    assert client.get("/api/v1/mailboxes", headers=headers).json() == []


def test_sign_in_from_another_browser_is_refused(client, google):
    headers = auth_header(client)
    finished = connect(client, headers, cookies=False)
    assert "mailbox=error" in finished.headers["location"]
    assert client.get("/api/v1/mailboxes", headers=headers).json() == []


def test_missing_gmail_permission(client, google):
    google.scope = "openid"
    headers = auth_header(client)
    finished = connect(client, headers)
    assert "mailbox=error" in finished.headers["location"]


def test_other_company_cannot_use_mailbox(client, google):
    a = auth_header(client)
    connect(client, a)
    box_id = client.get("/api/v1/mailboxes", headers=a).json()[0]["id"]
    b = auth_header(client, org="Company B", email="owner@company-b.example")
    assert client.get("/api/v1/mailboxes", headers=b).json() == []
    assert client.post(f"/api/v1/mailboxes/{box_id}/scan", headers=b).status_code == 404
    assert client.delete(f"/api/v1/mailboxes/{box_id}", headers=b).status_code == 404


def test_expired_access_asks_to_reconnect(client, google):
    headers = auth_header(client)
    connect(client, headers)
    box_id = client.get("/api/v1/mailboxes", headers=headers).json()[0]["id"]
    google.expired = True
    response = client.post(f"/api/v1/mailboxes/{box_id}/scan", headers=headers)
    assert response.status_code == 409
    assert client.get("/api/v1/mailboxes", headers=headers).json()[0]["status"] == "reconnect_needed"


def test_disconnect_gives_access_back(client, google):
    headers = auth_header(client)
    connect(client, headers)
    box_id = client.get("/api/v1/mailboxes", headers=headers).json()[0]["id"]
    assert client.delete(f"/api/v1/mailboxes/{box_id}", headers=headers).json()["removed"] is True
    assert google.revoked == ["fake-refresh-token"]
    assert client.get("/api/v1/mailboxes", headers=headers).json() == []


def mailbox_id(client, headers):
    return client.get("/api/v1/mailboxes", headers=headers).json()[0]["id"]


def test_unreadable_email_does_not_stop_learning(client, google):
    google.broken = {"m2"}
    headers = auth_header(client)
    connect(client, headers)
    box_id = mailbox_id(client, headers)
    first = client.post(f"/api/v1/mailboxes/{box_id}/baseline", headers=headers).json()
    assert first["processed"] == 3 and first["remaining"] == 0 and first["added"] == 2
    assert [item["message"] for item in first["failed"]] == ["m2"]
    again = client.post(f"/api/v1/mailboxes/{box_id}/baseline", headers=headers).json()
    assert again["processed"] == 0 and again["remaining"] == 0
    assert client.get("/api/v1/mailboxes", headers=headers).json()[0]["baseline_messages"] == 2


def test_recent_mail_learned_before_is_still_checked(client, google):
    """Step 4 learned the newest week too; Step 4.1 still checks those emails."""
    headers = auth_header(client)
    connect(client, headers)
    box_id = mailbox_id(client, headers)
    client.post(f"/api/v1/mailboxes/{box_id}/baseline", headers=headers)

    sessions = app.dependency_overrides[get_db]()
    db = next(sessions)
    db.add(MailboxMessage(mailbox_id=box_id, provider_message_id="m5", kind="baseline"))
    db.commit()
    sessions.close()

    google.inbox = ["m5"]
    scanned = client.post(f"/api/v1/mailboxes/{box_id}/scan", headers=headers).json()
    assert scanned["scanned"] == 1 and scanned["high"] == 1
    view = client.get("/api/v1/mailboxes", headers=headers).json()[0]
    assert view["scanned_messages"] == 1 and view["baseline_messages"] == 3


# ---------- Gmail client: retries and parallel downloads ----------

class FakeResponse:
    def __init__(self, status, body=None, text=""):
        self.status_code, self.body, self.text = status, body or {}, text

    def json(self):
        return self.body


class FakeSession:
    def __init__(self, steps):
        self.steps, self.calls = list(steps), 0

    def get(self, *args, **kwargs):
        self.calls += 1
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def test_retries_after_network_error_and_rate_limit(monkeypatch):
    monkeypatch.setattr(gmail, "RETRY_WAIT", 0)
    session = FakeSession([requests.ConnectionError("down"), FakeResponse(429),
                           FakeResponse(200, {"emailAddress": "x@company.example"})])
    monkeypatch.setattr(gmail, "_session", lambda: session)
    assert gmail.get_profile("token") == {"emailAddress": "x@company.example"}
    assert session.calls == 3


def test_gives_up_with_a_clear_message(monkeypatch):
    monkeypatch.setattr(gmail, "RETRY_WAIT", 0)
    session = FakeSession([requests.ConnectionError("down")] * 3)
    monkeypatch.setattr(gmail, "_session", lambda: session)
    with pytest.raises(gmail.GmailError, match="Could not reach Gmail"):
        gmail.get_profile("token")


def test_parallel_download_keeps_order_and_reports_failures(monkeypatch):
    def fake_raw(token, message_id):
        if message_id == "bad":
            raise gmail.GmailError("Gmail returned an error (500).")
        time.sleep(0.02 * (5 - int(message_id[1])))  # later emails finish first
        return message_id.encode()

    monkeypatch.setattr(gmail, "get_raw_message", fake_raw)
    out = gmail.fetch_raw_messages("token", ["m1", "m2", "bad", "m3"])
    assert [message_id for message_id, _ in out] == ["m1", "m2", "bad", "m3"]
    assert out[0][1] == b"m1" and isinstance(out[2][1], gmail.GmailError)


def test_parallel_download_stops_when_access_is_gone(monkeypatch):
    def fake_raw(token, message_id):
        raise gmail.ReconnectNeeded("Gmail refused the saved access. Connect Gmail again.")

    monkeypatch.setattr(gmail, "get_raw_message", fake_raw)
    with pytest.raises(gmail.ReconnectNeeded):
        gmail.fetch_raw_messages("token", ["m1", "m2", "m3"])


def test_wrong_client_secret_is_named(monkeypatch):
    monkeypatch.setattr(gmail.requests, "post", lambda *args, **kwargs: FakeResponse(401))
    with pytest.raises(gmail.GmailError, match="client secret"):
        gmail.exchange_code("code", "verifier")
