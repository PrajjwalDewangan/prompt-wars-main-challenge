"""YearLens Main Challenge — FastAPI application entrypoint."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import (
    ALLOWED_UPLOAD_EXTENSIONS,
    CORS_ORIGINS,
    GEMINI_MODEL,
    MAX_UPLOAD_BYTES,
    SESSION_SECRET_EPHEMERAL,
)
from .db import (
    get_cached,
    get_conn,
    init_db,
    invalidate_workspace_cache,
    new_id,
    row_to_evidence,
    row_to_insight,
    set_cached,
    utc_now,
)
from .rate_limit import enforce_rate_limit
from .routes.auth import router as auth_router
from .sample_data import PERSONAL_DEMO_EVIDENCE, TEAM_DEMO_EVIDENCE
from .schemas import (
    AnalysisResponse,
    AskIn,
    AskOut,
    ChallengeIn,
    ChallengeOut,
    CsvPreviewOut,
    EvidenceOut,
    EvidencePatch,
    InsightOut,
    PlanOut,
    StoryOut,
    TextNoteIn,
    WorkspaceCreate,
    WorkspaceOut,
)
from .security import get_current_user
from .services.ai_engine import (
    answer_question,
    generate_insights,
    generate_plan,
    generate_story,
    is_gemini_configured,
    map_csv_schema,
    reshape_insight,
)
from .services.analytics import (
    compute_category_breakdown,
    compute_evidence_hash,
    compute_monthly_stats,
    retrieve_relevant_evidence,
)
from .services.parsers import (
    extract_csv_preview,
    parse_text_entries,
    parse_uploaded_file,
    sanitize_filename,
)
from .services.privacy import filter_for_sharing

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("yearlens.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if SESSION_SECRET_EPHEMERAL:
        logger.warning(
            "[YearLens] SESSION_SECRET not set; using ephemeral runtime secret. "
            "Set SESSION_SECRET in production so sessions survive restarts."
        )
    logger.info(
        "[YearLens] Ready | Gemini configured: %s | Primary model: %s",
        is_gemini_configured(),
        GEMINI_MODEL,
    )
    yield


app = FastAPI(title="YearLens API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'"
    )
    return response


app.include_router(auth_router)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_owned_workspace(conn, workspace_id: str, user: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    if row["owner_id"] != user["sub"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this workspace.",
        )
    return dict(row)


def _fetch_workspace_out(conn, ws: dict[str, Any]) -> WorkspaceOut:
    ws_id = ws["id"]
    ev_count = conn.execute("SELECT COUNT(*) FROM evidence WHERE workspace_id = ?", (ws_id,)).fetchone()[0]
    priv_count = conn.execute(
        "SELECT COUNT(*) FROM evidence WHERE workspace_id = ? AND is_private = 1", (ws_id,)
    ).fetchone()[0]
    ins_count = conn.execute("SELECT COUNT(*) FROM insights WHERE workspace_id = ?", (ws_id,)).fetchone()[0]
    cache_count = conn.execute(
        "SELECT COUNT(*) FROM analysis_cache WHERE workspace_id = ?", (ws_id,)
    ).fetchone()[0]
    return WorkspaceOut(
        id=ws_id,
        name=ws["name"],
        mode=ws["mode"],
        year=ws["year"],
        is_demo=bool(ws["is_demo"]),
        created_at=ws["created_at"],
        gemini_configured=is_gemini_configured(),
        primary_model=GEMINI_MODEL,
        evidence_count=ev_count,
        private_count=priv_count,
        insight_count=ins_count,
        cache_entries=cache_count,
    )


def _fetch_evidence(conn, workspace_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM evidence WHERE workspace_id = ? ORDER BY date ASC, created_at ASC",
        (workspace_id,),
    ).fetchall()
    return [row_to_evidence(r) for r in rows]


def _fetch_insights(conn, workspace_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM insights WHERE workspace_id = ? ORDER BY updated_at DESC",
        (workspace_id,),
    ).fetchall()
    return [row_to_insight(r) for r in rows]


def _fetch_overrides(conn, workspace_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM overrides WHERE workspace_id = ? ORDER BY created_at DESC",
        (workspace_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _run_analysis_internal(
    workspace_id: str,
    user: dict[str, Any],
    force_refresh: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        evidence = _fetch_evidence(conn, workspace_id)
        overrides = _fetch_overrides(conn, workspace_id)
        ev_hash = compute_evidence_hash(evidence, overrides, ws["mode"])
        stats, gaps = compute_monthly_stats(evidence, year=ws["year"])
        breakdown = compute_category_breakdown(evidence)

        if not force_refresh:
            cached = get_cached(conn, workspace_id, "analysis", ev_hash)
            if cached:
                cached["cached"] = True
                cached["latency_ms"] = int((time.perf_counter() - t0) * 1000)
                cached["monthly_stats"] = stats
                cached["category_breakdown"] = breakdown
                cached["data_gaps"] = gaps
                return cached

    # LLM call outside write transaction
    insights, mode, model_used, llm_ms = generate_insights(
        workspace_id=workspace_id,
        workspace_mode=ws["mode"],
        evidence=evidence,
        monthly_stats=stats,
        data_gaps=gaps,
        overrides=overrides,
    )

    now = utc_now()
    with get_conn() as conn:
        conn.execute("DELETE FROM insights WHERE workspace_id = ?", (workspace_id,))
        for ins in insights:
            conn.execute(
                """
                INSERT INTO insights
                (id, workspace_id, kind, title, claim, why, evidence_ids_json, confidence,
                 thin_evidence_reason, months_affected_json, status, user_override, previous_snapshot_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ins["id"],
                    workspace_id,
                    ins["kind"],
                    ins["title"],
                    ins["claim"],
                    ins["why"],
                    json.dumps(ins["evidence_ids"]),
                    ins["confidence"],
                    ins.get("thin_evidence_reason"),
                    json.dumps(ins.get("months_affected") or []),
                    ins["status"],
                    ins.get("user_override"),
                    None,
                    now,
                ),
            )
        payload = {
            "insights": insights,
            "monthly_stats": stats,
            "category_breakdown": breakdown,
            "data_gaps": gaps,
            "mode": mode,
            "generated_at": now,
            "cached": False,
            "evidence_hash": ev_hash,
            "model_used": model_used,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "metadata": {"llm_ms": llm_ms, "evidence_count": len(evidence)},
        }
        set_cached(conn, workspace_id, "analysis", ev_hash, payload)
        return payload


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "gemini_configured": is_gemini_configured(),
        "primary_model": GEMINI_MODEL,
        "auth_enabled": True,
    }


# ---------------------------------------------------------------------------
# Workspace Endpoints (Strictly Owner-Scoped)
# ---------------------------------------------------------------------------

@app.get("/api/workspaces", response_model=list[WorkspaceOut])
def list_workspaces(user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM workspaces WHERE owner_id = ? ORDER BY created_at ASC",
            (user["sub"],),
        ).fetchall()
        return [_fetch_workspace_out(conn, dict(r)) for r in rows]


@app.post("/api/workspaces", response_model=WorkspaceOut, status_code=201)
def create_workspace(body: WorkspaceCreate, user: dict[str, Any] = Depends(get_current_user)):
    ws_id = new_id("ws")
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO workspaces (id, owner_id, name, mode, year, is_demo, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (ws_id, user["sub"], body.name.strip(), body.mode, body.year, now),
        )
        ws = _get_owned_workspace(conn, ws_id, user)
        return _fetch_workspace_out(conn, ws)


@app.get("/api/workspaces/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(workspace_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        return _fetch_workspace_out(conn, ws)


@app.delete("/api/workspaces/{workspace_id}")
def delete_workspace(workspace_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)
        conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
    return {"deleted": True, "workspace_id": workspace_id}


@app.post("/api/workspaces/{workspace_id}/seed-demo", response_model=WorkspaceOut)
def seed_demo(
    workspace_id: str,
    mode: Optional[str] = None,
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        target_mode = mode if mode in ("personal", "team") else ws["mode"]
        dataset = TEAM_DEMO_EVIDENCE if target_mode == "team" else PERSONAL_DEMO_EVIDENCE
        conn.execute("DELETE FROM evidence WHERE workspace_id = ?", (workspace_id,))
        conn.execute("DELETE FROM insights WHERE workspace_id = ?", (workspace_id,))
        conn.execute("DELETE FROM overrides WHERE workspace_id = ?", (workspace_id,))
        conn.execute("DELETE FROM plans WHERE workspace_id = ?", (workspace_id,))
        invalidate_workspace_cache(conn, workspace_id)
        now = utc_now()
        for src_name, src_type, dt, text, num, unit, cat, is_priv in dataset:
            conn.execute(
                """
                INSERT INTO evidence
                (id, workspace_id, source_name, source_type, date, month, text, numeric_value, unit, category, tags_json, is_private, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("ev"),
                    workspace_id,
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
        conn.execute("UPDATE workspaces SET mode = ? WHERE id = ?", (target_mode, workspace_id))
        ws = _get_owned_workspace(conn, workspace_id, user)
        return _fetch_workspace_out(conn, ws)


# ---------------------------------------------------------------------------
# Sources & Evidence + LLM Auto-Schema Mapper
# ---------------------------------------------------------------------------

@app.get("/api/workspaces/{workspace_id}/evidence", response_model=list[EvidenceOut])
def list_evidence(workspace_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)
        return _fetch_evidence(conn, workspace_id)


@app.post(
    "/api/workspaces/{workspace_id}/sources/preview-csv",
    response_model=CsvPreviewOut,
    dependencies=[Depends(enforce_rate_limit("ai_preview_csv", max_requests=30, window_seconds=60))],
)
async def preview_csv_mapping(
    workspace_id: str,
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)

    safe_name = sanitize_filename(file.filename or "upload.csv")
    if not safe_name.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Auto-Schema Mapper supports .csv files.")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")

    headers, sample_rows, total_rows = extract_csv_preview(raw, max_sample_rows=3)
    if not headers:
        raise HTTPException(status_code=400, detail="CSV file appears empty or missing headers.")

    # Offload blocking Gemini HTTP call so the asyncio event loop stays responsive
    mapping = await asyncio.to_thread(map_csv_schema, safe_name, headers, sample_rows)
    return CsvPreviewOut(
        filename=safe_name,
        headers=headers,
        sample_rows=sample_rows,
        total_rows_estimate=total_rows,
        mapping=mapping,
    )


@app.post("/api/workspaces/{workspace_id}/sources/upload", response_model=list[EvidenceOut])
async def upload_source(
    workspace_id: str,
    file: UploadFile = File(...),
    mapping_json: Optional[str] = Form(default=None),
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)

    safe_name = sanitize_filename(file.filename or "upload.txt")
    if not safe_name.lower().endswith(ALLOWED_UPLOAD_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_UPLOAD_EXTENSIONS)}",
        )
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")

    explicit_mapping = None
    if mapping_json:
        try:
            explicit_mapping = json.loads(mapping_json)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid mapping_json payload.")

    atoms = parse_uploaded_file(
        workspace_id,
        safe_name,
        raw,
        fallback_year=ws["year"],
        explicit_mapping=explicit_mapping,
    )
    if not atoms:
        raise HTTPException(status_code=400, detail="Could not extract any entries from this file.")

    now = utc_now()
    with get_conn() as conn:
        for a in atoms:
            conn.execute(
                """
                INSERT INTO evidence
                (id, workspace_id, source_name, source_type, date, month, text, numeric_value, unit, category, tags_json, is_private, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    a["id"],
                    a["workspace_id"],
                    a["source_name"],
                    a["source_type"],
                    a["date"],
                    a["month"],
                    a["text"],
                    a["numeric_value"],
                    a["unit"],
                    a["category"],
                    json.dumps(a["tags"]),
                    1 if a["is_private"] else 0,
                    now,
                ),
            )
        invalidate_workspace_cache(conn, workspace_id)
    return atoms


@app.post("/api/workspaces/{workspace_id}/sources/note", response_model=list[EvidenceOut])
def add_text_note(
    workspace_id: str,
    body: TextNoteIn,
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
    atoms = parse_text_entries(
        workspace_id=workspace_id,
        source_name=body.source_name,
        source_type=body.source_type,
        text=body.text,
        default_date=body.date,
        is_private=body.is_private,
        fallback_year=ws["year"],
    )
    if not atoms:
        raise HTTPException(status_code=400, detail="Note text is too short to ingest.")

    now = utc_now()
    with get_conn() as conn:
        for a in atoms:
            conn.execute(
                """
                INSERT INTO evidence
                (id, workspace_id, source_name, source_type, date, month, text, numeric_value, unit, category, tags_json, is_private, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    a["id"],
                    a["workspace_id"],
                    a["source_name"],
                    a["source_type"],
                    a["date"],
                    a["month"],
                    a["text"],
                    a["numeric_value"],
                    a["unit"],
                    a["category"],
                    json.dumps(a["tags"]),
                    1 if a["is_private"] else 0,
                    now,
                ),
            )
        invalidate_workspace_cache(conn, workspace_id)
    return atoms


@app.patch("/api/workspaces/{workspace_id}/evidence/{evidence_id}", response_model=EvidenceOut)
def patch_evidence(
    workspace_id: str,
    evidence_id: str,
    body: EvidencePatch,
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)
        row = conn.execute(
            "SELECT * FROM evidence WHERE id = ? AND workspace_id = ?",
            (evidence_id, workspace_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Evidence item not found.")
        if body.is_private is not None:
            conn.execute(
                "UPDATE evidence SET is_private = ? WHERE id = ?",
                (1 if body.is_private else 0, evidence_id),
            )
        if body.tags is not None:
            conn.execute(
                "UPDATE evidence SET tags_json = ? WHERE id = ?",
                (json.dumps(body.tags), evidence_id),
            )
        invalidate_workspace_cache(conn, workspace_id)
        updated = conn.execute("SELECT * FROM evidence WHERE id = ?", (evidence_id,)).fetchone()
        return row_to_evidence(updated)


@app.delete("/api/workspaces/{workspace_id}/evidence/{evidence_id}")
def delete_evidence(
    workspace_id: str,
    evidence_id: str,
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)
        conn.execute(
            "DELETE FROM evidence WHERE id = ? AND workspace_id = ?",
            (evidence_id, workspace_id),
        )
        invalidate_workspace_cache(conn, workspace_id)
    return {"deleted": True, "evidence_id": evidence_id}


# ---------------------------------------------------------------------------
# Analysis, Insights & SSE Streaming Progress
# ---------------------------------------------------------------------------

@app.get("/api/workspaces/{workspace_id}/analysis", response_model=AnalysisResponse)
def get_analysis(workspace_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        evidence = _fetch_evidence(conn, workspace_id)
        insights = _fetch_insights(conn, workspace_id)
        overrides = _fetch_overrides(conn, workspace_id)
        stats, gaps = compute_monthly_stats(evidence, year=ws["year"])
        breakdown = compute_category_breakdown(evidence)
        ev_hash = compute_evidence_hash(evidence, overrides, ws["mode"])
        cached = get_cached(conn, workspace_id, "analysis", ev_hash)
    return AnalysisResponse(
        insights=insights,
        monthly_stats=stats,
        category_breakdown=breakdown,
        data_gaps=gaps,
        mode=cached.get("mode", "gemini" if is_gemini_configured() else "heuristic") if cached else ("gemini" if is_gemini_configured() else "heuristic"),
        generated_at=cached.get("generated_at", utc_now()) if cached else utc_now(),
        cached=bool(cached),
        evidence_hash=ev_hash,
        model_used=cached.get("model_used", GEMINI_MODEL) if cached else (GEMINI_MODEL if is_gemini_configured() else "heuristic"),
        latency_ms=0,
        metadata={"evidence_count": len(evidence)},
    )


@app.post(
    "/api/workspaces/{workspace_id}/analyze",
    response_model=AnalysisResponse,
    dependencies=[Depends(enforce_rate_limit("ai_analyze", max_requests=25, window_seconds=60))],
)
def run_analysis(
    workspace_id: str,
    force: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
):
    return _run_analysis_internal(workspace_id, user, force_refresh=force)


@app.post(
    "/api/workspaces/{workspace_id}/analyze/stream",
    dependencies=[Depends(enforce_rate_limit("ai_analyze_stream", max_requests=25, window_seconds=60))],
)
def run_analysis_stream(
    workspace_id: str,
    force: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
):
    """Server-Sent Events endpoint streaming live analysis progress steps."""
    # Authorize synchronously before starting stream
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        evidence = _fetch_evidence(conn, workspace_id)
        overrides = _fetch_overrides(conn, workspace_id)
        ev_hash = compute_evidence_hash(evidence, overrides, ws["mode"])
        cached = None if force else get_cached(conn, workspace_id, "analysis", ev_hash)

    def _sse(event: str, data: dict[str, Any]) -> str:
        return f"event: {event}\ndata: {json.dumps(data)}\n\n"

    def _gen() -> Iterator[str]:
        t0 = time.perf_counter()
        yield _sse("step", {"stage": "rollup", "label": "Computing monthly rollups & coverage gaps...", "pct": 20})
        stats, gaps = compute_monthly_stats(evidence, year=ws["year"])
        breakdown = compute_category_breakdown(evidence)

        if cached:
            yield _sse("step", {"stage": "cache", "label": "Cache hit — returning verified analysis instantly!", "pct": 90})
            cached["cached"] = True
            cached["monthly_stats"] = stats
            cached["category_breakdown"] = breakdown
            cached["data_gaps"] = gaps
            cached["latency_ms"] = int((time.perf_counter() - t0) * 1000)
            yield _sse("complete", cached)
            return

        yield _sse(
            "step",
            {
                "stage": "ai",
                "label": (
                    f"Synthesizing insights with {GEMINI_MODEL} (compact rollups)..."
                    if is_gemini_configured()
                    else "Synthesizing insights with deterministic heuristic engine..."
                ),
                "pct": 55,
            },
        )
        insights, mode, model_used, llm_ms = generate_insights(
            workspace_id=workspace_id,
            workspace_mode=ws["mode"],
            evidence=evidence,
            monthly_stats=stats,
            data_gaps=gaps,
            overrides=overrides,
        )

        yield _sse("step", {"stage": "citations", "label": "Validating exact ev_xxxxxxxx citations & saving...", "pct": 85})
        now = utc_now()
        with get_conn() as conn:
            conn.execute("DELETE FROM insights WHERE workspace_id = ?", (workspace_id,))
            for ins in insights:
                conn.execute(
                    """
                    INSERT INTO insights
                    (id, workspace_id, kind, title, claim, why, evidence_ids_json, confidence,
                     thin_evidence_reason, months_affected_json, status, user_override, previous_snapshot_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ins["id"],
                        workspace_id,
                        ins["kind"],
                        ins["title"],
                        ins["claim"],
                        ins["why"],
                        json.dumps(ins["evidence_ids"]),
                        ins["confidence"],
                        ins.get("thin_evidence_reason"),
                        json.dumps(ins.get("months_affected") or []),
                        ins["status"],
                        ins.get("user_override"),
                        None,
                        now,
                    ),
                )
            payload = {
                "insights": insights,
                "monthly_stats": stats,
                "category_breakdown": breakdown,
                "data_gaps": gaps,
                "mode": mode,
                "generated_at": now,
                "cached": False,
                "evidence_hash": ev_hash,
                "model_used": model_used,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "metadata": {"llm_ms": llm_ms, "evidence_count": len(evidence)},
            }
            set_cached(conn, workspace_id, "analysis", ev_hash, payload)
        yield _sse("complete", payload)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Cascading Challenge -> Before/After Diff -> Linked Plan Update
# ---------------------------------------------------------------------------

@app.post(
    "/api/workspaces/{workspace_id}/insights/{insight_id}/challenge",
    response_model=ChallengeOut,
)
def challenge_insight(
    workspace_id: str,
    insight_id: str,
    body: ChallengeIn,
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)
        row = conn.execute(
            "SELECT * FROM insights WHERE id = ? AND workspace_id = ?",
            (insight_id, workspace_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Insight not found.")
        insight = row_to_insight(row)
        evidence = _fetch_evidence(conn, workspace_id)
        cited_ev = [e for e in evidence if e["id"] in set(insight["evidence_ids"])]

    before_snap = {
        "title": insight["title"],
        "claim": insight["claim"],
        "why": insight["why"],
        "confidence": insight["confidence"],
        "thin_evidence_reason": insight.get("thin_evidence_reason"),
    }

    updated_fields, mode = reshape_insight(insight, body.feedback, body.action, cited_ev)
    after_snap = {
        "title": updated_fields["title"],
        "claim": updated_fields["claim"],
        "why": updated_fields["why"],
        "confidence": updated_fields["confidence"],
        "thin_evidence_reason": updated_fields.get("thin_evidence_reason"),
    }

    now = utc_now()
    flagged_ids: list[str] = []
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE insights
            SET title = ?, claim = ?, why = ?, confidence = ?, thin_evidence_reason = ?,
                status = ?, user_override = ?, previous_snapshot_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                updated_fields["title"],
                updated_fields["claim"],
                updated_fields["why"],
                updated_fields["confidence"],
                updated_fields.get("thin_evidence_reason"),
                updated_fields["status"],
                updated_fields.get("user_override"),
                json.dumps(before_snap),
                now,
                insight_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO overrides (id, workspace_id, insight_id, action, feedback, before_json, after_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id("ovr"),
                workspace_id,
                insight_id,
                body.action,
                body.feedback,
                json.dumps(before_snap),
                json.dumps(after_snap),
                now,
            ),
        )

        # Cascade: flag any linked Year-Ahead Plan item for review
        plan_row = conn.execute(
            "SELECT plan_json FROM plans WHERE workspace_id = ?", (workspace_id,)
        ).fetchone()
        if plan_row:
            plan_data = json.loads(plan_row["plan_json"])
            changed = False
            for item in plan_data.get("items", []):
                if insight_id in (item.get("linked_insight_ids") or []):
                    item["needs_review"] = True
                    item["flagged_reason"] = (
                        f"Linked insight \"{updated_fields['title']}\" was {body.action}d: {body.feedback[:140]}"
                    )
                    flagged_ids.append(item["id"])
                    changed = True
            if changed:
                conn.execute(
                    "UPDATE plans SET plan_json = ?, updated_at = ? WHERE workspace_id = ?",
                    (json.dumps(plan_data), now, workspace_id),
                )

        invalidate_workspace_cache(conn, workspace_id)
        updated_row = conn.execute("SELECT * FROM insights WHERE id = ?", (insight_id,)).fetchone()
        updated_ins = row_to_insight(updated_row)

    return ChallengeOut(
        insight=InsightOut(**updated_ins),
        before=before_snap,
        after=after_snap,
        flagged_plan_item_ids=flagged_ids,
        flagged_plan_count=len(flagged_ids),
        mode=mode,
    )


# ---------------------------------------------------------------------------
# Ask Anything About the Year
# ---------------------------------------------------------------------------

@app.post(
    "/api/workspaces/{workspace_id}/ask",
    response_model=AskOut,
    dependencies=[Depends(enforce_rate_limit("ai_ask", max_requests=40, window_seconds=60))],
)
def ask_year(
    workspace_id: str,
    body: AskIn,
    user: dict[str, Any] = Depends(get_current_user),
):
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        evidence = _fetch_evidence(conn, workspace_id)
        insights = _fetch_insights(conn, workspace_id)
    if not evidence:
        return AskOut(
            answer="No data has been uploaded yet. Load a demo year or upload notes/CSVs first.",
            evidence_ids=[],
            confidence="thin",
            caveat="Workspace is empty.",
            mode="heuristic",
            model_used="heuristic",
            latency_ms=0,
        )
    stats, _ = compute_monthly_stats(evidence, year=ws["year"])
    relevant = retrieve_relevant_evidence(evidence, body.question, limit=24)
    all_ids = {e["id"] for e in evidence}
    return answer_question(body.question, relevant, all_ids, stats, insights)


# ---------------------------------------------------------------------------
# Year-Ahead Plan (cached by evidence + override hash)
# ---------------------------------------------------------------------------

@app.get("/api/workspaces/{workspace_id}/plan", response_model=Optional[PlanOut])
def get_plan(workspace_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        _get_owned_workspace(conn, workspace_id, user)
        row = conn.execute(
            "SELECT plan_json FROM plans WHERE workspace_id = ?", (workspace_id,)
        ).fetchone()
    if not row:
        return None
    data = json.loads(row["plan_json"])
    return data


@app.post(
    "/api/workspaces/{workspace_id}/plan",
    response_model=PlanOut,
    dependencies=[Depends(enforce_rate_limit("ai_plan", max_requests=20, window_seconds=60))],
)
def create_plan(
    workspace_id: str,
    force: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
):
    t0 = time.perf_counter()
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        evidence = _fetch_evidence(conn, workspace_id)
        insights = _fetch_insights(conn, workspace_id)
        overrides = _fetch_overrides(conn, workspace_id)
        ev_hash = compute_evidence_hash(evidence, overrides, ws["mode"])
        if not force:
            cached = get_cached(conn, workspace_id, "plan", ev_hash)
            if cached:
                cached["cached"] = True
                cached["latency_ms"] = int((time.perf_counter() - t0) * 1000)
                return cached

    stats, _ = compute_monthly_stats(evidence, year=ws["year"])
    plan = generate_plan(ws["mode"], insights, stats)
    plan["cached"] = False
    plan["latency_ms"] = int((time.perf_counter() - t0) * 1000)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO plans (workspace_id, evidence_hash, plan_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(workspace_id) DO UPDATE SET
                evidence_hash = excluded.evidence_hash,
                plan_json = excluded.plan_json,
                updated_at = excluded.updated_at
            """,
            (workspace_id, ev_hash, json.dumps(plan), utc_now()),
        )
        set_cached(conn, workspace_id, "plan", ev_hash, plan)
    return plan


# ---------------------------------------------------------------------------
# Shareable Story with Hard Deterministic Privacy Gate + Audit Report
# ---------------------------------------------------------------------------

@app.post(
    "/api/workspaces/{workspace_id}/story",
    response_model=StoryOut,
    dependencies=[Depends(enforce_rate_limit("ai_story", max_requests=20, window_seconds=60))],
)
def create_story(
    workspace_id: str,
    force: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
):
    t0 = time.perf_counter()
    with get_conn() as conn:
        ws = _get_owned_workspace(conn, workspace_id, user)
        evidence = _fetch_evidence(conn, workspace_id)
        insights = _fetch_insights(conn, workspace_id)
        overrides = _fetch_overrides(conn, workspace_id)
        ev_hash = compute_evidence_hash(evidence, overrides, ws["mode"])
        if not force:
            cached = get_cached(conn, workspace_id, "story", ev_hash)
            if cached:
                cached["cached"] = True
                cached["latency_ms"] = int((time.perf_counter() - t0) * 1000)
                return cached

    public_ev, private_ev, public_ins, excluded_ins_count = filter_for_sharing(evidence, insights)
    stats, _ = compute_monthly_stats(public_ev, year=ws["year"])
    story = generate_story(
        workspace_name=ws["name"],
        year=ws["year"],
        total_evidence_count=len(evidence),
        public_evidence=public_ev,
        private_evidence=private_ev,
        public_insights=public_ins,
        excluded_private_insights=excluded_ins_count,
        monthly_stats=stats,
    )
    story["cached"] = False
    story["latency_ms"] = int((time.perf_counter() - t0) * 1000)
    with get_conn() as conn:
        set_cached(conn, workspace_id, "story", ev_hash, story)
    return story


# ---------------------------------------------------------------------------
# Single-container SPA Static Serving (used in Docker / Render builds)
# ---------------------------------------------------------------------------

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.exists():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = (STATIC_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(STATIC_DIR.resolve())):
            return FileResponse(str(candidate))
        return FileResponse(str(STATIC_DIR / "index.html"))
