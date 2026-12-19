"""Centralized environment-driven configuration for YearLens."""

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()

# Speed-first model chain: fast lite primary with automatic fallback
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_FALLBACK_MODELS: list[str] = [
    m.strip()
    for m in os.getenv(
        "GEMINI_FALLBACK_MODELS", "gemini-3.1-flash-lite,gemini-4-hydrogen"
    ).split(",")
    if m.strip()
]
GEMINI_TIMEOUT_SECONDS: float = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "15"))

# Database configuration (SQLite by default; DATABASE_URL placeholder for Postgres swap)
DB_PATH: Path = Path(os.getenv("DB_PATH", str(BASE_DIR / "data" / "yearlens.db")))
DATABASE_URL: str = os.getenv("DATABASE_URL", "").strip()

# Security & auth configuration
_raw_secret = os.getenv("SESSION_SECRET", "").strip()
if _raw_secret:
    SESSION_SECRET: str = _raw_secret
    SESSION_SECRET_EPHEMERAL: bool = False
else:
    # Never hardcode a secret; generate a process-local CSPRNG secret if unset.
    SESSION_SECRET = secrets.token_urlsafe(32)
    SESSION_SECRET_EPHEMERAL = True

TOKEN_TTL_SECONDS: int = int(os.getenv("TOKEN_TTL_SECONDS", str(60 * 60 * 24 * 7)))

CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

# Upload & parsing safety caps
MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB
MAX_CSV_ROWS: int = 1000
MAX_ICS_EVENTS: int = 1200
MAX_PROMPT_EVIDENCE: int = 45
ALLOWED_UPLOAD_EXTENSIONS: tuple[str, ...] = (".md", ".txt", ".csv", ".ics")
