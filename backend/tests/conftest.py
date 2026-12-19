"""Test fixtures providing an isolated temporary SQLite DB and FastAPI TestClient."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_yearlens.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")  # Ensure deterministic heuristic mode in unit/e2e tests

    from app import config, db
    from app.rate_limit import rate_limiter

    rate_limiter.reset()
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db, "DB_PATH", db_file)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")

    from app.services import ai_engine
    monkeypatch.setattr(ai_engine, "GEMINI_API_KEY", "")

    from fastapi.testclient import TestClient
    from app.main import app

    db.init_db()
    with TestClient(app) as tc:
        yield tc
