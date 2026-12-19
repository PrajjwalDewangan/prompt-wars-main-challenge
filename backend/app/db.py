"""Database layer for YearLens.

Uses SQLite in WAL mode with foreign keys and clean indexes for fast local and
single-container deploys. Schema and helper functions are isolated in this
module so PostgreSQL can be swapped in via DATABASE_URL without touching
services or routes.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from .config import DB_PATH


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    """Yield a WAL-mode SQLite connection and commit cleanly on exit."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create all tables and indexes idempotently."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                name TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'personal',
                year INTEGER NOT NULL DEFAULT 2026,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_workspaces_owner ON workspaces(owner_id);

            CREATE TABLE IF NOT EXISTS evidence (
                id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                date TEXT NOT NULL,
                month TEXT NOT NULL,
                text TEXT NOT NULL,
                numeric_value REAL,
                unit TEXT,
                category TEXT,
                tags_json TEXT NOT NULL DEFAULT '[]',
                is_private INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_evidence_ws ON evidence(workspace_id);
            CREATE INDEX IF NOT EXISTS idx_evidence_ws_month ON evidence(workspace_id, month);

            CREATE TABLE IF NOT EXISTS insights (
                id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                title TEXT NOT NULL,
                claim TEXT NOT NULL,
                why TEXT NOT NULL,
                evidence_ids_json TEXT NOT NULL DEFAULT '[]',
                confidence TEXT NOT NULL DEFAULT 'medium',
                thin_evidence_reason TEXT,
                months_affected_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'active',
                user_override TEXT,
                previous_snapshot_json TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_insights_ws ON insights(workspace_id);

            CREATE TABLE IF NOT EXISTS overrides (
                id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL,
                insight_id TEXT NOT NULL,
                action TEXT NOT NULL,
                feedback TEXT NOT NULL,
                before_json TEXT,
                after_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS plans (
                workspace_id TEXT PRIMARY KEY,
                evidence_hash TEXT,
                plan_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS analysis_cache (
                workspace_id TEXT NOT NULL,
                cache_type TEXT NOT NULL,
                evidence_hash TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (workspace_id, cache_type, evidence_hash),
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_cache_lookup
                ON analysis_cache(workspace_id, cache_type, evidence_hash);
            """
        )


def row_to_evidence(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "workspace_id": row["workspace_id"],
        "source_name": row["source_name"],
        "source_type": row["source_type"],
        "date": row["date"],
        "month": row["month"],
        "text": row["text"],
        "numeric_value": row["numeric_value"],
        "unit": row["unit"],
        "category": row["category"],
        "tags": json.loads(row["tags_json"] or "[]"),
        "is_private": bool(row["is_private"]),
    }


def row_to_insight(row: sqlite3.Row) -> dict[str, Any]:
    prev_raw = row["previous_snapshot_json"]
    return {
        "id": row["id"],
        "workspace_id": row["workspace_id"],
        "kind": row["kind"],
        "title": row["title"],
        "claim": row["claim"],
        "why": row["why"],
        "evidence_ids": json.loads(row["evidence_ids_json"] or "[]"),
        "confidence": row["confidence"],
        "thin_evidence_reason": row["thin_evidence_reason"],
        "months_affected": json.loads(row["months_affected_json"] or "[]"),
        "status": row["status"],
        "user_override": row["user_override"],
        "previous_snapshot": json.loads(prev_raw) if prev_raw else None,
        "updated_at": row["updated_at"],
    }


def get_cached(
    conn: sqlite3.Connection, workspace_id: str, cache_type: str, evidence_hash: str
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT payload_json FROM analysis_cache
        WHERE workspace_id = ? AND cache_type = ? AND evidence_hash = ?
        """,
        (workspace_id, cache_type, evidence_hash),
    ).fetchone()
    if not row:
        return None
    return json.loads(row["payload_json"])


def set_cached(
    conn: sqlite3.Connection,
    workspace_id: str,
    cache_type: str,
    evidence_hash: str,
    payload: dict[str, Any],
) -> None:
    conn.execute(
        """
        INSERT INTO analysis_cache (workspace_id, cache_type, evidence_hash, payload_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(workspace_id, cache_type, evidence_hash) DO UPDATE SET
            payload_json = excluded.payload_json,
            created_at = excluded.created_at
        """,
        (workspace_id, cache_type, evidence_hash, json.dumps(payload), utc_now()),
    )


def invalidate_workspace_cache(conn: sqlite3.Connection, workspace_id: str) -> None:
    conn.execute("DELETE FROM analysis_cache WHERE workspace_id = ?", (workspace_id,))
