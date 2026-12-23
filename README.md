<div align="center">

# TrustGap

**Finds fake supplier emails that pass SPF, DKIM and DMARC**

*Detecting Authentication Passing Business Email Compromise via Contact Baseline and Lookalike Domain Analysis*

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-dashboard-20232A?logo=react&logoColor=61DAFB)
![Status](https://img.shields.io/badge/status-in%20development-orange)

Final Year Project, BS Computer Science, Namal University, Mianwali (2023-2027)

[Problem](#the-problem) · [Screenshots](#screenshots) · [How it works](#how-it-works) · [Results](#first-results) · [Run it](#run-the-web-app) · [Team](#team)

</div>

![TrustGap overview page](docs/images/overview.png)

## The problem

A company gets an email from its supplier asking to change the bank account. Which one is real?

| Sender | Domain | SPF | DKIM | DMARC |
|--------|--------|:---:|:----:|:-----:|
| Real supplier | `northwind-traders.com` | pass | pass | pass |
| Attacker | `northwlnd-traders.com` | pass | pass | pass |

Only one letter is different (**i** became **l**), and both emails pass every check. SPF, DKIM and DMARC only prove that an email came from its own domain. They do not tell us if we know that domain. We call this the **trust gap**.

## What TrustGap does

- Learns the normal behaviour of each contact from old emails
- Compares every new email with that history
- Gives a score from 0 to 100 and a low, medium or high risk level
- Shows the reason for every point, in simple words
- Lets the analyst mark an email as quarantine, safe or escalate, and keeps an audit log

TrustGap only gives advice. It never sends, moves or deletes an email.

## Screenshots

**An alert with its reasons**

![Alert page](docs/images/alert.png)

**Lookalike domains, with the changed letters marked**

![Lookalike domains page](docs/images/lookalike.png)

All emails in these screenshots are made up for testing.

## How it works

```mermaid
flowchart LR
    A[Email file or Gmail] --> B[Read the email]
    B --> C[SPF, DKIM, DMARC]
    B --> D[Lookalike domain]
    B --> E[Behaviour]
    B --> F[Writing style and intent]
    H[(Contact history)] --> D
    H --> E
    H --> F
    C --> G[Risk score and reasons]
    D --> G
    E --> G
    F --> G
    G --> I[Dashboard]
    I --> J[Analyst decides]
```

### How the score is made

| Finding | Points |
|---------|:------:|
| Domain looks like a known contact | 55 |
| Domain is 30 days old or less | 15 |
| Replies go to a different domain | 10 |
| Asks for a payment change or login details (new or lookalike sender) | 10 |
| Fake reply thread | 10 |
| Writing style is different | 10 |
| First email from this address | 5 |
| SPF, DKIM or DMARC failed | 5 |
| Unusual sending hour | 5 |

**Low:** 0 to 39 &nbsp;|&nbsp; **Medium:** 40 to 69 &nbsp;|&nbsp; **High:** 70 or more

## First results

We scanned 10 test emails that we made ourselves, with 8 old emails as contact history.

| Type of email | Emails | Result |
|---------------|:------:|--------|
| Lookalike domain | 5 | All 5 gave an alert (4 high, 1 medium) |
| Normal email | 3 | No false alert |
| Other suspicious email | 2 | Both missed (a different reply address, and failed SPF, DKIM and DMARC) |

Ten emails are too few to claim an accuracy. The full evaluation is planned for January and February 2027.

## Project status

| Part | Status |
|------|--------|
| Email parsing and authentication results | Done |
| Contact baseline | Done |
| Lookalike domain check | Done |
| Domain age and DNS check | Done, off by default on the web |
| Behaviour, writing style and intent | Done |
| Web platform and dashboard | Done |
| Gmail connection (read only) | Built, final testing |
| Desktop application | Prototype |
| Machine learning model | To be trained again |
| Automatic mailbox scanning | Planned |
| Full evaluation | Planned |

The web platform uses the rules above. Our first model gave almost perfect results, but the number of Cc recipients separated the two data sources, so we do not report those results.

## Run the web app

You need Python 3.11 or newer. Run these commands from the main folder.

**1. Install the packages**

```bash
python -m pip install -r backend/requirements.txt
```

**2. Choose the database**

PostgreSQL is the default. For a quick test you can use SQLite.

```powershell
# Windows PowerShell
New-Item -ItemType Directory -Force backend/data
$env:TRUSTGAP_DATABASE_URL="sqlite:///backend/data/trustgap_saas.db"
```

```bash
# Linux or macOS
mkdir -p backend/data
export TRUSTGAP_DATABASE_URL="sqlite:///backend/data/trustgap_saas.db"
```

**3. Start the app**

```bash
python -m uvicorn backend.app.main:app
```

**4. Open** http://127.0.0.1:8000/app/ and create an account.

**First test:** upload some old trusted emails as the baseline, then scan a new `.eml` file. Three or more emails from a domain make it trusted.

> `backend/.env` is created on the first run and holds secret keys. Never upload it. The settings are explained in `backend/.env.example`.

<details>
<summary><b>Run the tests</b></summary>

```bash
python -m pytest backend/tests -q
```

The tests use a temporary SQLite database.

</details>

<details>
<summary><b>Change the dashboard</b></summary>

You need Node.js. The built dashboard is already in `web/dist`, so this is only for changes.

```bash
cd web
npm ci
npm run build
```

</details>

<details>
<summary><b>Run the desktop app</b></summary>

```bash
python -m pip install customtkinter pandas scikit-learn shap joblib
python -m src.desktop_app.main
```

It also needs the model file and the processed data, which are not in this repository.

</details>

## Folders

```
TrustGap/
├── src/        Detection engine, model code and desktop app
├── backend/    Web application (FastAPI) and its tests
├── web/        Dashboard (React and TypeScript)
├── tests/      Tests of the detection engine
└── docs/       SRS report, mid presentation and images
```

## Documents

- [SRS report](docs/TrustGap_SRS_Report.docx)
- [Mid presentation](docs/TrustGap_Mid_Presentation.pptx)
- [Project proposal](TrustGap_FYP_Proposal_Updated.docx)
- [Comparison with Sublime Security](docs/sublime_results.md)

## Privacy

- The email text is checked on the server and is not stored.
- Each organization has its own contact history.
- Gmail access is read only, and the access key is stored encrypted.
- Datasets, models, databases and `.eml` files are not uploaded here.

## Team

| Name | Registration number |
|------|---------------------|
| Amara Bibi | NUM-BSCS-2023-14 |
| Sumaira Majeed | NUM-BSCS-2023-33 |

**Supervisor:** Mr. Ramzan Shahid Khan<br>
**Co-supervisors:** Dr. Mudassar Raza, Dr. Muzammil Ahmad<br>
**Industry supervisor:** Mr. Awais Saeed, Amrood Labs

---

TrustGap is a student research project. Our attack tests use made-up domains and emails.
