"""Step 5 tests: dashboard insights and the assistant. Synthetic .example emails only."""

import io
import json

from backend.app import assistant, config
from backend.tests.test_api import (  # noqa: F401
    ATTACK, LEGIT, auth_header, client, make_eml, scan, upload_baseline,
)

KNOWN = make_eml(
    "accounts@silver-maple.example", "Monthly records 5",
    "Hello Hina,\n\nThe updated schedule will be discussed at the next checkpoint.\n\nRegards.",
    day=5,
)


def setup_org(client):
    headers = auth_header(client)
    upload_baseline(client, headers)
    attack = scan(client, headers).json()
    known = scan(client, headers, raw=KNOWN, name="known.eml").json()
    return headers, attack, known


def test_insights_for_a_new_organization(client):
    headers = auth_header(client)
    data = client.get("/api/v1/insights", headers=headers).json()
    assert data["threat"] == {"level": "clear", "score": 0, "open_high": 0, "open_medium": 0, "focus": None}
    assert data["totals"]["scanned"] == 0 and data["lookalikes"] == []
    assert len(data["timeline"]) == 14


def test_insights_show_the_open_threat_and_every_feature(client):
    headers, attack, known = setup_org(client)
    data = client.get("/api/v1/insights", headers=headers).json()

    threat = data["threat"]
    assert threat["level"] == "high" and threat["score"] == attack["risk"]["score"]
    assert threat["open_high"] == 1 and threat["focus"]["id"] == attack["id"]

    assert data["totals"]["scanned"] == 2 and data["totals"]["high"] == 1 and data["totals"]["low"] == 1
    look = data["lookalikes"][0]
    assert look["observed_domain"] == "silver-rnaple.example" and look["trusted_domain"] == "silver-maple.example"
    assert look["emails"] == 1 and look["homoglyph"] is True

    # Both emails pass SPF, DKIM and DMARC; the attack is still high risk: the trust gap.
    assert data["authentication"]["spf"]["pass"] == 2
    assert data["authentication"]["all_pass"] == 2 and data["authentication"]["all_pass_but_risky"] == 1
    assert data["intent"]["payment_redirection"] >= 1
    assert data["behaviour"]["reply_to_mismatch"] == 1
    assert data["baseline"]["trusted_domains"] == ["silver-maple.example"]
    assert data["baseline"]["contacts"] >= 1
    assert sum(day["high"] for day in data["timeline"]) == 1


def test_gauge_goes_to_low_after_the_decision(client):
    headers, attack, _ = setup_org(client)
    client.post(f"/api/v1/scans/{attack['id']}/decision", json={"decision": "quarantine"}, headers=headers)
    data = client.get("/api/v1/insights", headers=headers).json()
    assert data["threat"]["level"] == "low" and data["threat"]["score"] == 0
    assert data["totals"]["quarantined"] == 1 and data["totals"]["needs_decision"] == 0


def test_insights_stay_inside_the_organization(client):
    setup_org(client)
    other = auth_header(client, org="Company B", email="owner@company-b.example")
    data = client.get("/api/v1/insights", headers=other).json()
    assert data["totals"]["scanned"] == 0 and data["baseline"]["contacts"] == 0


def ask(client, headers, question, scan_id=None):
    return client.post("/api/v1/assistant", json={"question": question, "scan_id": scan_id}, headers=headers)


def test_assistant_explains_an_alert(client):
    headers, attack, _ = setup_org(client)
    why = ask(client, headers, "Why is this high risk?", attack["id"]).json()
    assert why["source"] == "rules" and why["scan_id"] == attack["id"]
    assert f"{attack['risk']['score']}/100" in why["answer"] and "Lookalike" in why["answer"]

    action = ask(client, headers, "What should I do?", attack["id"]).json()["answer"]
    assert action.startswith("Quarantine it.")

    gap = ask(client, headers, "It passed SPF. Why is it still risky?", attack["id"]).json()["answer"]
    assert "trust gap" in gap and "silver-maple.example" in gap

    look = ask(client, headers, "Explain the lookalike domain", attack["id"]).json()["answer"]
    assert "silver-rnaple.example looks like silver-maple.example" in look


def test_assistant_summarizes_the_organization(client):
    headers, _, _ = setup_org(client)
    answer = ask(client, headers, "Summarize today's threats").json()["answer"]
    assert "checked 2 emails: 1 high" in answer and "silver-maple.example" in answer


def test_assistant_cannot_read_another_company_alert(client):
    _, attack, _ = setup_org(client)
    other = auth_header(client, org="Company B", email="owner@company-b.example")
    assert ask(client, other, "Why?", attack["id"]).status_code == 404
    assert ask(client, other, "x" * 501).status_code == 422


def test_assistant_uses_local_llama_when_it_is_on(client, monkeypatch):
    headers, attack, _ = setup_org(client)
    monkeypatch.setattr(config, "ENABLE_LLAMA", True)
    sent = {}

    def fake_urlopen(request, timeout):
        sent["url"], sent["body"] = request.full_url, json.loads(request.data)
        return io.BytesIO(json.dumps({"response": "Local model answer."}).encode())

    monkeypatch.setattr(assistant.urllib.request, "urlopen", fake_urlopen)
    reply = ask(client, headers, "Why is this high risk?", attack["id"]).json()
    assert reply["source"] == "llama" and reply["answer"] == "Local model answer."
    assert sent["url"].startswith("http://127.0.0.1:11434/")  # local only
    assert "Hello Hina" not in sent["body"]["prompt"]  # the email body is never sent


def test_assistant_falls_back_when_llama_is_not_running(client, monkeypatch):
    headers, attack, _ = setup_org(client)
    monkeypatch.setattr(config, "ENABLE_LLAMA", True)

    def refused(request, timeout):
        raise assistant.urllib.error.URLError("connection refused")

    monkeypatch.setattr(assistant.urllib.request, "urlopen", refused)
    reply = ask(client, headers, "What should I do?", attack["id"]).json()
    assert reply["source"] == "rules" and reply["answer"].startswith("Quarantine it.")
