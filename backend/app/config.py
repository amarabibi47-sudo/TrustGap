"""Settings for the TrustGap API.

Values come from environment variables or from backend/.env.
backend/.env is created on the first run with a new random secret key;
it is in .gitignore, so it never goes to GitHub.
"""

import os
import secrets
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
ENV_FILE = BACKEND_DIR / ".env"


def _load_env_file():
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _flag(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


_load_env_file()

# PostgreSQL: users, organizations, scans and the audit log.
DATABASE_URL = os.environ.get(
    "TRUSTGAP_DATABASE_URL",
    "postgresql+psycopg://trustgap:TrustGap_Dev_2026@localhost:5432/trustgap",
)

def _kept_secret(name, make):
    """Read a secret from the environment, or make one and keep it in backend/.env."""
    value = os.environ.get(name, "")
    if not value:
        value = make()
        with ENV_FILE.open("a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")
        os.environ[name] = value
    return value


def _fernet_key():
    from cryptography.fernet import Fernet

    return Fernet.generate_key().decode()


# Signs login tokens. Made once and kept in backend/.env.
SECRET_KEY = _kept_secret("TRUSTGAP_SECRET_KEY", lambda: secrets.token_urlsafe(48))

# Encrypts mailbox access tokens (Gmail) before they are saved.
TOKEN_KEY = _kept_secret("TRUSTGAP_TOKEN_KEY", _fernet_key)

# Gmail (Step 4). Values come from Google Auth Platform > Clients.
GOOGLE_CLIENT_ID = os.environ.get("TRUSTGAP_GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("TRUSTGAP_GOOGLE_CLIENT_SECRET", "").strip()
GOOGLE_REDIRECT_URI = os.environ.get(
    "TRUSTGAP_GOOGLE_REDIRECT_URI",
    "http://127.0.0.1:8000/api/v1/integrations/gmail/callback",
)
GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
GMAIL_MAX_MESSAGES = int(os.environ.get("TRUSTGAP_GMAIL_MAX_MESSAGES", "200"))

TOKEN_MINUTES = int(os.environ.get("TRUSTGAP_TOKEN_MINUTES", "60"))

# Each organization's engine memory (contact history, writing style,
# domain cache) lives in its own file until Step 3 moves it to PostgreSQL.
ORG_DATA_DIR = Path(
    os.environ.get("TRUSTGAP_ORG_DATA_DIR", BACKEND_DIR / "data" / "orgs")
)

MAX_UPLOAD_BYTES = int(os.environ.get("TRUSTGAP_MAX_UPLOAD_MB", "10")) * 1024 * 1024
CHECK_DOMAIN = _flag("TRUSTGAP_CHECK_DOMAIN", False)
ENABLE_LLAMA = _flag("TRUSTGAP_ENABLE_LLAMA", False)
TRUSTED_MIN_MESSAGES = int(os.environ.get("TRUSTGAP_TRUSTED_MIN_MESSAGES", "3"))
MIN_PASSWORD_LENGTH = 10
