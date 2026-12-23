"""TrustGap API: login, organizations, mailboxes, alerts, insights and the assistant.

Run from the TrustGap folder (the one that contains src/ and backend/):

    python -m uvicorn backend.app.main:app --reload

Then open http://127.0.0.1:8000/docs
"""

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import config, service
from backend.app.audit import audit
from backend.app.assistant import router as assistant_router
from backend.app.insights import router as insights_router
from backend.app.mailboxes import router as mailbox_router
from backend.app.db import get_db, init_db
from backend.app.models import AuditEvent, Organization, Scan, User
from backend.app.security import create_token, get_current_user, hash_password, verify_password


@asynccontextmanager
async def lifespan(app):
    if os.environ.get("TRUSTGAP_SKIP_DB_INIT") != "1":
        init_db()
    yield


app = FastAPI(
    title="TrustGap API",
    version="0.5.0",
    description=(
        "Step 2: login, organizations and PostgreSQL on top of the shared "
        "TrustGap engine. Every company sees only its own data."
    ),
    lifespan=lifespan,
)
app.include_router(mailbox_router)
app.include_router(insights_router)
app.include_router(assistant_router)


# ---------- helpers ----------

async def read_eml(upload: UploadFile):
    """Read one uploaded .eml file with size and type checks."""
    name = upload.filename or ""
    if not name.lower().endswith(".eml"):
        raise HTTPException(400, f"{name or 'File'} is not an .eml file.")
    raw = await upload.read(config.MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise HTTPException(400, f"{name} is empty.")
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(
            413, f"{name} is larger than {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
        )
    return name, raw


def org_scan(db, user, scan_id):
    """A scan of the user's own organization, or 404. Never another company's."""
    scan = db.scalar(select(Scan).where(Scan.id == scan_id, Scan.org_id == user.org_id))
    if scan is None:
        raise HTTPException(404, "Scan not found.")
    return scan


# ---------- request bodies ----------

class RegisterIn(BaseModel):
    organization_name: str
    email: str
    password: str


class DecisionIn(BaseModel):
    decision: Literal["quarantine", "safe", "escalate"]


# ---------- public ----------

@app.get("/health")
def health():
    return {
        "status": "ok",
        "engine": "TrustGap F1-F7",
        "risk_method": "rules_v1",
        "ml_model": "off until validation is fixed",
    }


@app.post("/api/v1/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    """Create a new organization and its first user (the owner)."""
    email = body.email.strip().lower()
    name = body.organization_name.strip()

    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(422, "Enter a valid email address.")
    if not name:
        raise HTTPException(422, "Enter the organization name.")
    if len(body.password) < config.MIN_PASSWORD_LENGTH:
        raise HTTPException(
            422, f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters."
        )
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists.")

    org = Organization(name=name[:200])
    db.add(org)
    db.flush()
    user = User(org_id=org.id, email=email, password_hash=hash_password(body.password))
    db.add(user)
    db.flush()
    audit(db, user, "organization.created", str(org.id))
    db.commit()

    return {"access_token": create_token(user), "token_type": "bearer"}


@app.post("/api/v1/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Log in with email (in the username box) and password."""
    user = db.scalar(select(User).where(User.email == form.username.strip().lower()))
    if not verify_password(user.password_hash if user else None, form.password) or user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Wrong email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    audit(db, user, "user.login")
    db.commit()
    return {"access_token": create_token(user), "token_type": "bearer"}


# ---------- logged in ----------

@app.get("/api/v1/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = db.get(Organization, user.org_id)
    return {
        "email": user.email,
        "role": user.role,
        "organization": {"id": str(org.id), "name": org.name},
    }


@app.post("/api/v1/baseline")
async def upload_baseline(
    files: list[UploadFile] = File(..., description="Known-good past emails (.eml)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Build this organization's contact history from emails it already trusts."""
    items = [await read_eml(upload) for upload in files]
    store = service.open_store(service.org_store_path(user.org_id))
    try:
        outcome = service.import_baseline(store, items)
    finally:
        store.close()
    audit(db, user, "baseline.imported", details={"added": outcome["added"]})
    db.commit()
    return outcome


@app.post("/api/v1/scans", status_code=201)
async def create_scan(
    file: UploadFile = File(..., description="The email to check (.eml)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Check one email against this organization's history and save the result."""
    name, raw = await read_eml(file)
    store = service.open_store(service.org_store_path(user.org_id))
    try:
        result = service.scan_email(store, name, raw)
    finally:
        store.close()

    scan = Scan(
        org_id=user.org_id,
        filename=name[:255],
        message_id=(result.get("message_id") or "")[:512] or None,
        sender_email=(result.get("sender_email") or "")[:320],
        subject=(result.get("subject") or "")[:1000],
        risk_score=result["risk"]["score"],
        risk_level=result["risk"]["level"],
        result=result,
    )
    db.add(scan)
    db.flush()
    audit(db, user, "scan.created", str(scan.id), {"risk_level": scan.risk_level})
    db.commit()
    return service.scan_detail(scan)


@app.get("/api/v1/scans")
def list_scans(
    limit: int = Query(50, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Newest scans first, this organization only."""
    scans = db.scalars(
        select(Scan).where(Scan.org_id == user.org_id).order_by(Scan.id.desc()).limit(limit)
    )
    return [service.scan_summary(scan) for scan in scans]


@app.get("/api/v1/scans/{scan_id}")
def get_scan(scan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.scan_detail(org_scan(db, user, scan_id))


@app.post("/api/v1/scans/{scan_id}/decision")
def decide(
    scan_id: int,
    body: DecisionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record the analyst's decision: quarantine, safe or escalate."""
    scan = org_scan(db, user, scan_id)
    scan.decision = body.decision
    scan.decided_by = user.id
    scan.decided_at = datetime.now(timezone.utc)
    audit(db, user, "scan.decision", str(scan.id), {"decision": body.decision})
    db.commit()
    return {"id": scan.id, "decision": scan.decision}


@app.get("/api/v1/audit")
def audit_log(
    limit: int = Query(100, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Who did what in this organization, newest first."""
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.org_id == user.org_id)
        .order_by(AuditEvent.id.desc())
        .limit(limit)
    )
    emails = dict(db.execute(select(User.id, User.email).where(User.org_id == user.org_id)).all())
    return [
        {
            "at": event.created_at,
            "user": emails.get(event.user_id),
            "action": event.action,
            "target": event.target,
            "details": event.details,
        }
        for event in events
    ]


@app.get("/api/v1/stats")
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Counts for the dashboard header."""
    rows = db.execute(
        select(Scan.risk_level, func.count())
        .where(Scan.org_id == user.org_id)
        .group_by(Scan.risk_level)
    ).all()
    counts = {level: count for level, count in rows}
    pending = db.scalar(
        select(func.count()).select_from(Scan)
        .where(Scan.org_id == user.org_id, Scan.decision.is_(None), Scan.risk_level != "low")
    )
    return {
        "total": sum(counts.values()),
        "high": counts.get("high", 0),
        "medium": counts.get("medium", 0),
        "low": counts.get("low", 0),
        "needs_decision": pending,
    }


# ---------- web dashboard (Step 3) ----------

WEB_DIST = config.PROJECT_ROOT / "web" / "dist"

if WEB_DIST.is_dir():
    app.mount("/app", StaticFiles(directory=WEB_DIST, html=True), name="dashboard")

    @app.get("/", include_in_schema=False)
    def open_dashboard():
        return RedirectResponse("/app/")
