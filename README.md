# TrustGap

Detecting Authentication Passing Business Email Compromise via Contact Baseline and Lookalike Domain Analysis

Final Year Project, BS Computer Science, Namal University, Mianwali (Session 2023-2027)

## The problem

SPF, DKIM and DMARC check that an email came from its own domain. They do not check if we know that domain. An attacker can register `northwlnd-traders.com`, set it up correctly and pass all three checks. We call this the trust gap.

TrustGap learns the history of each contact from old emails. It compares every new email with this history and shows low, medium or high risk with the reasons.

## Status (December 2026)

| ID | Function | Status |
|----|----------|--------|
| F1 | Email parsing | Done |
| F2 | SPF, DKIM and DMARC results | Done |
| F3 | Contact baseline | Done |
| F4 | Lookalike domain check | Done |
| F5 | Domain age and DNS | Done, off by default on the web |
| F6 | Behaviour and request checks | Done |
| F7 | Writing style and intent | Done |
| F8 | Risk score | Rules used on the web, model to be trained again |
| F9 | Explanation | Points on the web, SHAP on the desktop |
| | Web platform and dashboard | Done |
| | Gmail connection (read only) | Built, final testing |
| | Desktop application | Prototype |
| | Evaluation | Planned for January and February 2027 |

The first model results are not reported, because the number of Cc recipients separated the two data sources. The model will be trained again.

## Run the web app

Python 3.11 or newer is needed. Run these commands from the main folder.

```bash
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app
```

Then open http://127.0.0.1:8000

The default database is PostgreSQL. To use SQLite in PowerShell, run this before starting the app:

```powershell
$env:TRUSTGAP_DATABASE_URL="sqlite:///backend/data/trustgap_saas.db"
```

`backend/.env` is created on the first run. It holds secret keys and must never be uploaded. See `backend/.env.example` for the settings.

## Run the desktop app

```bash
python -m pip install customtkinter pandas scikit-learn shap joblib
python -m src.desktop_app.main
```

The desktop app also needs the model file and the processed data, which are not in this repository.

## Folders

| Folder | Content |
|--------|---------|
| `src/` | Detection engine, model code and desktop app |
| `backend/` | Web application (FastAPI) |
| `web/` | Dashboard (React) |
| `tests/` | Tests |
| `docs/` | SRS report and mid presentation |

Datasets, trained models, databases and `.eml` files are not uploaded.

## Team

| Name | Registration number |
|------|---------------------|
| Amara Bibi | NUM-BSCS-2023-14 |
| Sumaira Majeed | NUM-BSCS-2023-33 |

Supervisor: Mr. Ramzan Shahid Khan
Co-supervisors: Dr. Mudassar Raza, Dr. Muzammil Ahmad
Industry supervisor: Mr. Awais Saeed, Amrood Labs

## Note

TrustGap is a student research project. Our attack tests use made-up domains and emails.
