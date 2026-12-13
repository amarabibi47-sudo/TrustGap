# TrustGap — Sublime Competitor Lab
**Purpose:** Establish Sublime Security as a real baseline (B1) to compare against.  
Per build plan: *"Self-hosted Sublime (Docker) running its lookalike and sender-profile rules — gives a real tool to beat or match, which makes the evaluation credible."*

---

## What is Sublime Security?

Sublime Security is an open-source email security platform that uses a rule-based detection engine called MQL (Message Query Language). It is self-hosted, free for research use, and its rules are MIT-licensed. It is the most credible open baseline for TrustGap because it already implements lookalike-domain detection and sender-profile rules — exactly what TrustGap targets.

**GitHub:** https://github.com/sublime-security/sublime-platform  
**Docs:** https://docs.sublime.security/  
**Rule library:** https://github.com/sublime-security/sublime-rules  
**License:** MIT (rules), proprietary (platform — free tier available)

---

## Why Sublime as a Baseline

The build plan identifies three baselines:

| ID | Baseline | What it does |
|----|----------|-------------|
| B0 | Domain-match-only rule | Simple exact-match against known domains |
| **B1** | **Sublime lookalike + sender-profile rules** | **The real comparison target** |
| B2 | Text-only classifier (ignores contact context) | Ablation: does contact history add value? |

Sublime catches many of the same signals TrustGap uses. If TrustGap matches or beats Sublime while also adding explainability and a contact-aware style layer, that is the research contribution.

---

## Setup Instructions (Docker)

### Prerequisites
- Docker Desktop installed (Windows/Mac/Linux)
- 4 GB RAM free
- Port 3000 available

### Step 1 — Clone and start

```bash
git clone https://github.com/sublime-security/sublime-platform.git
cd sublime-platform
docker compose up -d
```

This starts the Sublime API, database, and web UI. First run downloads ~2 GB.

### Step 2 — Verify it is running

Open http://localhost:3000 in a browser. You should see the Sublime dashboard.

### Step 3 — Import the official rule library

```bash
# From inside the sublime-platform folder
docker compose exec sublime-api sublime rule import \
  --source https://github.com/sublime-security/sublime-rules
```

Or download the rules manually:
```bash
git clone https://github.com/sublime-security/sublime-rules.git
```

Key rules to enable (search in the UI or rules folder):
- `bec_lookalike_domain.yml` — lookalike domain detection
- `bec_new_sender.yml` — first-time sender
- `bec_reply_to_mismatch.yml` — Reply-To on external domain
- `bec_payment_language.yml` — payment/urgency keywords
- `bec_sender_profile.yml` — sender history-based rules

### Step 4 — Feed TrustGap test emails to Sublime

Sublime accepts raw .eml via its API:

```bash
# Single email
curl -X POST http://localhost:3000/api/v1/messages/analyze \
  -H "Content-Type: message/rfc822" \
  --data-binary @dataset/original/test_emails/03_lookalike_one_letter.eml

# All test emails (PowerShell)
Get-ChildItem dataset\original\test_emails\*.eml | ForEach-Object {
    $result = Invoke-RestMethod -Uri "http://localhost:3000/api/v1/messages/analyze" `
        -Method Post `
        -ContentType "message/rfc822" `
        -InFile $_.FullName
    Write-Host "$($_.Name): $($result.verdict)"
}
```

---

## What to Record

For each test email, record Sublime's verdict and compare with TrustGap's output:

| Email | Scenario | Sublime verdict | TrustGap verdict | Match? |
|-------|----------|-----------------|-----------------|--------|
| 01_normal_known_vendor | Legitimate | | | |
| 02_normal_internal | Legitimate | | | |
| 03_lookalike_one_letter | High attack | | | |
| 04_lookalike_hyphen | Medium attack | | | |
| 05_zero_payload | High attack | | | |
| 06_payment_urgent | High attack | | | |
| 07_replyto_mismatch | Medium attack | | | |
| 08_credential_request | High attack | | | |
| 09_new_legit_sender | Legitimate (hard neg) | | | |
| 10_auth_fail_spoof | High attack | | | |

Fill this table in and save it as `docs/sublime_results.md`.

---

## Relevant Sublime Rules for TrustGap Comparison

These are the specific Sublime rules that overlap with TrustGap's features:

### Lookalike domain (overlaps F4)
```yaml
# bec_lookalike_domain.yml
# Uses edit distance + homoglyph checks against sender history
# TrustGap equivalent: src/lookalike/lookalike_detector.py
```

### New sender (overlaps F3 + F6)
```yaml
# bec_new_sender.yml
# Flags first-time senders not seen in contact history
# TrustGap equivalent: contact baseline first_seen check in F6
```

### Reply-To mismatch (overlaps F6)
```yaml
# bec_reply_to_mismatch.yml
# Flags when Reply-To domain differs from From domain
# TrustGap equivalent: reply_to anomaly in F6 (December)
```

### Payment language (overlaps F6)
```yaml
# bec_payment_language.yml
# Keyword detection: "bank details", "wire transfer", "urgent"
# TrustGap equivalent: keyword rules in F6 (December)
```

---

## Key Differences Between Sublime and TrustGap

| Feature | Sublime | TrustGap |
|---------|---------|----------|
| Lookalike domain | ✅ MQL rules | ✅ RapidFuzz + homoglyphs |
| Sender history | ✅ Rule-based | ✅ Full per-contact baseline |
| Writing style | ❌ Not supported | ✅ F7 (char n-gram, gated) |
| Explainability | ⚠️ Rule name only | ✅ SHAP + plain language |
| Local/offline | ✅ Docker | ✅ Python only |
| Pakistan context | ❌ No .pk TLD rules | ✅ Planned |
| Contact-aware style | ❌ | ✅ |

**Research claim:** TrustGap's contribution is the combination of all signals with a contact-aware style layer and plain-language explanations — not any single component. Sublime is used as B1 to validate that TrustGap adds value beyond what a mature open tool already does.

---

## Notes on License

Sublime rules are MIT-licensed. The platform itself has a free tier for research. Per build plan decision D5, TrustGap's open release is compatible with MIT-licensed dependencies.

**Do not ship Sublime rules inside the TrustGap repository.** Reference them by URL in the evaluation documentation.
