# TrustGap

**Detecting Authentication-Passing Business Email Compromise via Contact Baseline and Lookalike Domain Analysis**

An explainable email security prototype for detecting lookalike-domain fraud.

Final Year Project, BS Computer Science, Namal University, Mianwali (Session 2023–2027)

> **Status: October milestone complete.** F1–F5 are implemented and the end-to-end pipeline runs. See [Current build status](#current-build-status) below.

---

## The Problem: The Trust Gap

SPF, DKIM and DMARC verify that an email was sent from a server authorised to send for a given domain. They do **not** verify that the domain is one you actually trust.

An attacker can register `northwlnd-traders.com`, configure it correctly, and pass all three authentication checks. The email looks clean to every spam filter — but the domain is fake. This is the Trust Gap.

---

## Our Solution

TrustGap asks the next question: *is this domain and sender really who we know?*

It reads saved emails, builds a behavioural history per contact, and checks each new email against that history. It outputs **Low / Medium / High** risk with a plain-language reason:

> *"The sender domain differs from your known supplier by one letter and was registered 6 days ago, and the email requests a bank-account change."*

---

## Current Build Status

| ID  | Function                | Status        | Owner   |
|-----|-------------------------|---------------|---------|
| F1  | Email parsing           | ✅ Complete   | Amara   |
| F2  | Authentication extraction | ✅ Complete | Amara   |
| F3  | Contact baseline store  | ✅ Complete   | Amara   |
| F4  | Lookalike-domain scoring | ✅ Complete  | Amara   |
| F5  | Domain intelligence (DNS/RDAP) | ✅ Complete | Amara |
| F6  | Behaviour & request signals | 🔜 December | Amara  |
| F7  | Writing-style comparison | 🔜 December  | Sumaira |
| F8  | Risk model              | 🔜 December   | Sumaira |
| F9  | Explanation (SHAP)      | 🔜 January    | Sumaira |
| F10 | Evaluation harness      | 🔜 December   | Both    |
| F11 | Review dashboard        | 🔜 January    | Sumaira |
| F12 | Live Gmail connector    | 🔜 Stretch    | Both    |

---

## Running the Pipeline

**Requirements:** Python 3.11+, `dnspython`, `requests`

```bash
# Install dependencies
pip install dnspython requests

# Run the full pipeline on the test email set
python src/pipeline/pipeline.py

# Run on a custom folder of .eml files
python src/pipeline/pipeline.py --input path/to/emails

# Force re-query of all domains (ignore cache)
python src/pipeline/pipeline.py --reset-cache
```

The pipeline runs five stages and writes all output to `dataset/processed/`:

```
Email files (.eml)
  → [F1] Parse            → parsed_emails.json
  → [F2] Authenticate     → authenticated_emails.json
  → [F3] Contact baseline → contact_baseline.json
  → [F4] Lookalike check  → lookalike_results.json
  → [F5] Domain intel     → domain_intelligence_results.json
```

**Running individual modules:**

```bash
python src/parser/email_parser.py
python src/authentication/auth_checker.py
python src/contact_baseline/contact_analyzer.py
python src/lookalike/lookalike_detector.py
python src/domain_intelligence/domain_intelligence.py
python src/dataset_generator/synthetic_email_generator.py
```

---

## How Each Check Works

| Check | What it examines |
|-------|-----------------|
| F1 — Parsing | Extracts From, Reply-To, Return-Path, body text, links, attachments from `.eml` files using Python's standard `email` library |
| F2 — Authentication | Reads the `Authentication-Results` header written by the receiving mail server; records SPF, DKIM, DMARC pass/fail and the authenticated domain |
| F3 — Contact baseline | Per sender: message count, known domains, display names, Reply-To addresses, usual sending hours, recipients, first and last seen |
| F4 — Lookalike scoring | SequenceMatcher similarity ≥ 85% against the trusted domain list; severity: High ≥ 92%, Medium ≥ 85% |
| F5 — Domain intelligence | DNS records (A, MX, NS, TXT) via dnspython; registration date via RDAP over HTTPS with 7-day cache |

---

## Repository Structure

```
TrustGap/
├── README.md
├── src/
│   ├── pipeline/
│   │   └── pipeline.py              ← End-to-end orchestrator (F1–F5)
│   ├── parser/
│   │   ├── email_parser.py          ← F1: .eml parsing
│   │   └── enron_csv_parser.py      ← F1: Enron CSV parsing
│   ├── authentication/
│   │   └── auth_checker.py          ← F2: SPF/DKIM/DMARC extraction
│   ├── contact_baseline/
│   │   └── contact_analyzer.py      ← F3: per-sender history
│   ├── lookalike/
│   │   └── lookalike_detector.py    ← F4: lookalike domain scoring
│   ├── domain_intelligence/
│   │   └── domain_intelligence.py   ← F5: DNS + RDAP + cache
│   └── dataset_generator/
│       └── synthetic_email_generator.py ← synthetic .eml test cases
├── dataset/
│   ├── original/
│   │   ├── test_emails/             ← 10 hand-crafted .eml test cases
│   │   └── enron/                   ← Enron CSV corpus
│   ├── generated/                   ← Synthetic .eml attack emails
│   ├── processed/                   ← Pipeline output (JSON)
│   └── trusted_domains.json         ← Manually confirmed safe domains
└── tests/                           ← (coming: pytest suite)
```

---

## Test Dataset

Ten labelled `.eml` files in `dataset/original/test_emails/` cover:

| File | Scenario | Expected flag |
|------|----------|---------------|
| 01_normal_known_vendor | Legitimate invoice from known supplier | None |
| 02_normal_internal | Legitimate internal email | None |
| 03_lookalike_one_letter | `northwlnd` vs `northwind` (1 letter) | High |
| 04_lookalike_hyphen_extra_word | `-pk` appended | Medium |
| 05_zero_payload_trust_building | Lookalike; innocuous content | High |
| 06_payment_redirect_urgent | Lookalike; urgent bank change | High |
| 07_replyto_mismatch | Legit domain; Reply-To on freemail | Review |
| 08_credential_request | Unknown domain; asks for password | High |
| 09_new_legit_sender (hard negative) | Genuine new supplier | None |
| 10_auth_fail_spoof | Real domain; SPF/DKIM/DMARC fail | High |

---

## Datasets Used

| Dataset | Use |
|---------|-----|
| Enron corpus (~500 k emails) | Legitimate traffic; building per-contact baselines |
| Nazario phishing corpus (~11,500) | Real phishing text and headers |
| Hand-crafted test set (10 .eml) | Covers all key attack patterns |
| Synthetic generated set (4 .eml) | Additional attack scenarios |

Training and test splits are by contact or by time, never by random email.

---

## Evaluation Plan (December–February)

- **Main metric:** false-positive rate at 90% recall, with bootstrap confidence intervals
- **Baselines:** B0 domain-match-only rule; B1 Sublime's lookalike and sender-profile rules; B2 text-only classifier
- **Ablation:** domain only → + behaviour → + style → full system
- **Stress tests:** edit distance 2–3 domains, aged attacker domain, style-mimicking attacker

---

## Tech Stack

| Area | Tools |
|------|-------|
| Engine | Python 3.11 |
| Email parsing | `email` (standard library) |
| Authentication | Regex on `Authentication-Results` header |
| Lookalike scoring | `difflib.SequenceMatcher` (Levenshtein planned) |
| Domain intelligence | `dnspython`, RDAP/HTTPS |
| Risk model | scikit-learn + XGBoost or LightGBM *(planned)* |
| Explanation | SHAP *(planned)* |
| Storage | SQLite *(planned)* |
| Dashboard | Streamlit *(planned)* |
| Baseline comparison | Sublime Security (Docker) *(planned)* |
| Development | Git/GitHub, pytest, Docker |

---

## Team

| Name | Reg. # | Role |
|------|--------|------|
| Amara Bibi | NUM-BSCS-2023-14 | F1–F6, data pipeline |
| Sumaira Majeed | NUM-BSCS-2023-33 | F7–F11, model and dashboard |

**Supervisor:** Mr. Ramzan Shahid Khan  
**Co-supervisors:** Dr. Mudassar Raza, Dr. Muzammil Ahmad  
**Industry Supervisor:** Mr. Awais Saeed, Amrood Labs

---

## Out of Scope

Automatic quarantine or deletion, outbound mail protection, attachment malware sandboxing, deep URL scanning, multi-tenant SaaS, mobile apps, Microsoft Graph, and non-English / Roman Urdu text (listed as a limitation).

## Disclaimer

TrustGap is an academic research prototype. All attack testing uses fictional domains and synthetic emails; no real company is impersonated.

## License

To be decided with the supervisor — likely MIT for code, CC BY 4.0 for the released dataset. Reused libraries: dnstwist (Apache-2.0), Sublime rules (MIT).
