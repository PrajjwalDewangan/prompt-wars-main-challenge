"""Authentication & demo session routes (isolated APIRouter)."""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..db import get_conn, new_id, utc_now
from ..rate_limit import enforce_rate_limit
from ..sample_data import PERSONAL_DEMO_EVIDENCE, TEAM_DEMO_EVIDENCE
from ..schemas import AuthOut, LoginIn, RegisterIn, UserOut
from ..security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def seed_demo_workspace(
    conn, owner_id: str, name: str, mode: str, rows: list[tuple]
) -> str:
    """Seed a demo workspace with realistic evidence atoms owned by owner_id."""
    ws_id = new_id("ws")
    now = utc_now()
    conn.execute(
        "INSERT INTO workspaces (id, owner_id, name, mode, year, is_demo, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
        (ws_id, owner_id, name, mode, 2026, now),
    )
    for src_name, src_type, dt, text, num, unit, cat, is_priv in rows:
        conn.execute(
            """
            INSERT INTO evidence
            (id, workspace_id, source_name, source_type, date, month, text, numeric_value, unit, category, tags_json, is_private, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id("ev"),
                ws_id,
                src_name,
                src_type,
                dt,
                dt[:7],
                text,
                num,
                unit,
                cat,
                json.dumps([cat] if cat else []),
                1 if is_priv else 0,
                now,
            ),
        )
    return ws_id


@router.post(
    "/register",
    response_model=AuthOut,
    status_code=201,
    dependencies=[Depends(enforce_rate_limit("auth_register", max_requests=15, window_seconds=60))],
)
def register(body: RegisterIn):
    email = body.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    user_id = new_id("usr")
    now = utc_now()
    with get_conn() as conn:
        exists = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        conn.execute(
            "INSERT INTO users (id, email, display_name, password_hash, is_demo, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            (user_id, email, body.display_name.strip(), hash_password(body.password), now),
        )
        ws_id = new_id("ws")
        conn.execute(
            "INSERT INTO workspaces (id, owner_id, name, mode, year, is_demo, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (ws_id, user_id, "My 2026 in Review", "personal", 2026, now),
        )
    token = create_access_token(user_id, email, body.display_name.strip(), is_demo=False)
    return AuthOut(
        access_token=token,
        user=UserOut(id=user_id, email=email, display_name=body.display_name.strip(), is_demo=False),
        default_workspace_id=ws_id,
    )


@router.post(
    "/login",
    response_model=AuthOut,
    dependencies=[Depends(enforce_rate_limit("auth_login", max_requests=20, window_seconds=60))],
)
def login(body: LoginIn):
    email = body.email.strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        ws_row = conn.execute(
            "SELECT id FROM workspaces WHERE owner_id = ? ORDER BY created_at DESC LIMIT 1",
            (row["id"],),
        ).fetchone()
    token = create_access_token(
        row["id"], row["email"], row["display_name"], is_demo=bool(row["is_demo"])
    )
    return AuthOut(
        access_token=token,
        user=UserOut(
            id=row["id"],
            email=row["email"],
            display_name=row["display_name"],
            is_demo=bool(row["is_demo"]),
        ),
        default_workspace_id=ws_row["id"] if ws_row else None,
    )


@router.post(
    "/demo",
    response_model=AuthOut,
    status_code=201,
    dependencies=[Depends(enforce_rate_limit("auth_demo", max_requests=20, window_seconds=60))],
)
def start_demo_session():
    """Create an isolated authenticated demo session pre-seeded with BOTH Personal & Team 2026."""
    user_id = new_id("usr")
    email = f"demo-{user_id}@yearlens.local"
    display_name = "Demo Reviewer"
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO users (id, email, display_name, password_hash, is_demo, created_at) VALUES (?, ?, ?, ?, 1, ?)",
            (user_id, email, display_name, hash_password(new_id("pw")), now),
        )
        personal_id = seed_demo_workspace(
            conn, user_id, "Personal 2026 (Demo)", "personal", PERSONAL_DEMO_EVIDENCE
        )
        seed_demo_workspace(
            conn, user_id, "Team Engineering Retro 2026 (Demo)", "team", TEAM_DEMO_EVIDENCE
        )
    token = create_access_token(user_id, email, display_name, is_demo=True)
    return AuthOut(
        access_token=token,
        user=UserOut(id=user_id, email=email, display_name=display_name, is_demo=True),
        default_workspace_id=personal_id,
    )


@router.get("/me", response_model=UserOut)
def get_me(user: dict[str, Any] = Depends(get_current_user)):
    return UserOut(
        id=user["sub"],
        email=user["email"],
        display_name=user.get("name", "User"),
        is_demo=bool(user.get("demo", False)),
    )
