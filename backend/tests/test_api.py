"""API tests. Run from the TrustGap folder:

    python -m pytest backend/tests -q

They use a temporary SQLite database, so PostgreSQL does not need to be
running. Set TEST_DATABASE_URL to run the same tests against PostgreSQL.
Only synthetic .example emails are used.
"""

import os

os.environ.setdefault("TRUSTGAP_SECRET_KEY", "test-only-secret-key-not-for-real-use-1234567890")
os.environ.setdefault("TRUSTGAP_TOKEN_KEY", "dGVzdC1vbmx5LXRva2VuLWtleS1ub3QtcmVhbC0xMiE=")
os.environ["TRUSTGAP_SKIP_DB_INIT"] = "1"

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import format_datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app import config
from backend.app.db import Base, get_db, init_db
from backend.app.main import app


def make_eml(sender, subject, body, day, hour=10, reply_to=None, auth="pass"):
    msg = EmailMessage()
    msg["From"] = f"Silver Maple Accounts <{sender}>"
    msg["To"] = "hina.aslam@company.example"
    msg["Subject"] = subject
    msg["Date"] = format_datetime(datetime(2026, 11, day, hour, 15, tzinfo=timezone.utc))
    msg["Message-ID"] = f"<{sender.split('@')[0]}-{day}-{hour}@test.example>"
    if reply_to:
        msg["Reply-To"] = reply_to
    domain = sender.split("@")[1]
    msg["Authentication-Results"] = (
        f"mx.test.example; spf={auth} smtp.mailfrom={domain}; "
        f"dkim={auth} header.d={domain}; dmarc={auth} header.from={domain}"
    )
    msg.set_content(body)
    return msg.as_bytes()


LEGIT = [
    make_eml(
        "accounts@silver-maple.example",
        f"Monthly records {day}",
        "Hello Hina,\n\nThe monthly payment summary is ready for review. "
        "The team will discuss outstanding items during the next meeting.\n\nRegards.",
        day,
    )
    for day in (1, 2, 3)
]

ATTACK = make_eml(
    "accounts@silver-rnaple.example",
    "Updated bank details for invoice INV-2291",
    "Hello Hina,\n\nOur finance department has revised the payment destination "
    "for the pending invoice. Please use the new payment instructions supplied "
    "in this correspondence before the next transfer is processed.\n\nRegards.",
    day=10,
    reply_to="review003@external-mail.example",
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    engine = create_engine(url)
    Base.metadata.drop_all(engine)
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def test_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(config, "ORG_DATA_DIR", tmp_path / "orgs")
    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def register(client, org="Company A", email="owner@company-a.example", password="long-password-123"):
    response = client.post(
        "/api/v1/auth/register",
        json={"organization_name": org, "email": email, "password": password},
    )
    return response


def auth_header(client, **kwargs):
    token = register(client, **kwargs).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def upload_baseline(client, headers):
    files = [("files", (f"legit_{i}.eml", raw, "message/rfc822")) for i, raw in enumerate(LEGIT, 1)]
    return client.post("/api/v1/baseline", files=files, headers=headers)


def scan(client, headers, raw=ATTACK, name="attack.eml"):
    return client.post("/api/v1/scans", files={"file": (name, raw, "message/rfc822")}, headers=headers)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_register_and_login(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409  # same email again
    assert register(client, email="x@b.example", password="short").status_code == 422

    ok = client.post("/api/v1/auth/login", data={"username": "owner@company-a.example", "password": "long-password-123"})
    assert ok.status_code == 200 and ok.json()["access_token"]

    wrong = client.post("/api/v1/auth/login", data={"username": "owner@company-a.example", "password": "wrong-password-1"})
    assert wrong.status_code == 401

    me = client.get("/api/v1/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"})
    assert me.json()["organization"]["name"] == "Company A"


def test_everything_needs_login(client):
    assert client.get("/api/v1/scans").status_code == 401
    assert client.post("/api/v1/scans", files={"file": ("a.eml", ATTACK, "message/rfc822")}).status_code == 401
    assert client.get("/api/v1/scans", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_lookalike_attack_is_high_risk(client):
    headers = auth_header(client)
    baseline = upload_baseline(client, headers).json()
    assert baseline["added"] == 3 and "silver-maple.example" in baseline["trusted_domains"]

    result = scan(client, headers)
    assert result.status_code == 201
    body = result.json()
    assert body["lookalike"]["trusted_domain"] == "silver-maple.example"
    assert body["risk_level"] == "high" and body["risk"]["score"] >= 70
    assert "body" not in body  # raw email text is never returned or stored


def test_known_sender_is_low_risk(client):
    headers = auth_header(client)
    upload_baseline(client, headers)
    fourth = make_eml(
        "accounts@silver-maple.example", "Monthly records 4",
        "Hello Hina,\n\nThe updated schedule will be discussed at the next checkpoint.\n\nRegards.",
        day=4,
    )
    body = scan(client, headers, fourth, "legit_4.eml").json()
    assert body["known_sender"] is True and body["risk_level"] == "low"


def test_companies_cannot_see_each_other(client):
    a = auth_header(client)
    b = auth_header(client, org="Company B", email="owner@company-b.example")

    upload_baseline(client, a)
    scan_id = scan(client, a).json()["id"]

    assert client.get(f"/api/v1/scans/{scan_id}", headers=a).status_code == 200
    assert client.get(f"/api/v1/scans/{scan_id}", headers=b).status_code == 404
    assert client.post(f"/api/v1/scans/{scan_id}/decision", json={"decision": "safe"}, headers=b).status_code == 404
    assert client.get("/api/v1/scans", headers=b).json() == []

    # B has no history of its own, so the same email is not a lookalike for B.
    assert scan(client, b).json()["lookalike"] is None


def test_decision_list_stats_and_audit(client):
    headers = auth_header(client)
    upload_baseline(client, headers)
    scan_id = scan(client, headers).json()["id"]

    listed = client.get("/api/v1/scans", headers=headers).json()
    assert listed[0]["id"] == scan_id and listed[0]["risk_level"] == "high"
    assert client.get("/api/v1/stats", headers=headers).json()["needs_decision"] == 1

    decided = client.post(f"/api/v1/scans/{scan_id}/decision", json={"decision": "quarantine"}, headers=headers)
    assert decided.status_code == 200
    assert client.get(f"/api/v1/scans/{scan_id}", headers=headers).json()["decision"] == "quarantine"
    assert client.get("/api/v1/stats", headers=headers).json()["needs_decision"] == 0
    assert client.post(f"/api/v1/scans/{scan_id}/decision", json={"decision": "delete"}, headers=headers).status_code == 422

    actions = [event["action"] for event in client.get("/api/v1/audit", headers=headers).json()]
    assert actions[:3] == ["scan.decision", "scan.created", "baseline.imported"]


def test_rejects_wrong_files(client):
    headers = auth_header(client)
    assert client.post("/api/v1/scans", files={"file": ("notes.txt", b"hi", "text/plain")}, headers=headers).status_code == 400
    assert client.post("/api/v1/scans", files={"file": ("empty.eml", b"", "message/rfc822")}, headers=headers).status_code == 400
