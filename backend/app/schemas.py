"""Pydantic v2 request and response schemas for YearLens API."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterIn(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    display_name: str = Field(default="Creator", min_length=1, max_length=80)


class LoginIn(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    is_demo: bool = False


class AuthOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut
    default_workspace_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Workspaces
# ---------------------------------------------------------------------------

class WorkspaceCreate(BaseModel):
    name: str = Field(default="My Year in Review", min_length=1, max_length=120)
    mode: Literal["personal", "team"] = "personal"
    year: int = Field(default=2026, ge=2000, le=2035)


class WorkspaceOut(BaseModel):
    id: str
    name: str
    mode: Literal["personal", "team"]
    year: int
    is_demo: bool = False
    created_at: str
    gemini_configured: bool
    primary_model: str
    evidence_count: int = 0
    private_count: int = 0
    insight_count: int = 0
    cache_entries: int = 0


# ---------------------------------------------------------------------------
# Evidence & Auto-Schema Mapper
# ---------------------------------------------------------------------------

class EvidenceOut(BaseModel):
    id: str
    workspace_id: str
    source_name: str
    source_type: str  # journal | calendar | expense | project | retro | note
    date: str
    month: str
    text: str
    numeric_value: Optional[float] = None
    unit: Optional[str] = None
    category: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    is_private: bool = False


class EvidencePatch(BaseModel):
    is_private: Optional[bool] = None
    tags: Optional[list[str]] = None


class TextNoteIn(BaseModel):
    source_name: str = Field(default="Pasted Note", min_length=1, max_length=120)
    source_type: Literal["journal", "project", "retro", "note"] = "journal"
    date: Optional[str] = None
    text: str = Field(..., min_length=3, max_length=50000)
    is_private: bool = False


class CsvColumnMapping(BaseModel):
    date_col: Optional[str] = None
    text_col: Optional[str] = None
    numeric_col: Optional[str] = None
    category_col: Optional[str] = None
    private_col: Optional[str] = None
    source_type: Literal["journal", "calendar", "expense", "project", "retro", "note"] = "note"
    unit: Optional[str] = None
    confidence: Literal["high", "medium", "thin"] = "medium"
    reasoning: str = ""
    mode: Literal["gemini", "heuristic"] = "heuristic"


class CsvPreviewOut(BaseModel):
    filename: str
    headers: list[str]
    sample_rows: list[dict[str, str]]
    total_rows_estimate: int
    mapping: CsvColumnMapping


# ---------------------------------------------------------------------------
# Insights & Cascading Challenge Diff
# ---------------------------------------------------------------------------

class InsightSnapshot(BaseModel):
    title: str
    claim: str
    why: str
    confidence: Literal["high", "medium", "thin"]
    thin_evidence_reason: Optional[str] = None


class InsightOut(BaseModel):
    id: str
    workspace_id: str
    kind: Literal["pattern", "turning_point", "blind_spot"]
    title: str
    claim: str
    why: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "thin"]
    thin_evidence_reason: Optional[str] = None
    months_affected: list[str] = Field(default_factory=list)
    status: Literal["active", "updated", "dismissed"] = "active"
    user_override: Optional[str] = None
    previous_snapshot: Optional[InsightSnapshot] = None
    updated_at: str


class ChallengeIn(BaseModel):
    feedback: str = Field(..., min_length=3, max_length=2000)
    action: Literal["reframe", "add_context", "downgrade", "dismiss"] = "reframe"


class ChallengeOut(BaseModel):
    insight: InsightOut
    before: InsightSnapshot
    after: InsightSnapshot
    flagged_plan_item_ids: list[str] = Field(default_factory=list)
    flagged_plan_count: int = 0
    mode: Literal["gemini", "heuristic"] = "heuristic"


# ---------------------------------------------------------------------------
# Q&A
# ---------------------------------------------------------------------------

class AskIn(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


class AskOut(BaseModel):
    answer: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "thin"]
    caveat: Optional[str] = None
    mode: Literal["gemini", "heuristic"] = "gemini"
    model_used: str = "heuristic"
    latency_ms: int = 0


# ---------------------------------------------------------------------------
# Year-Ahead Plan
# ---------------------------------------------------------------------------

class PlanItemOut(BaseModel):
    id: str
    kind: Literal["commitment", "stop_doing", "experiment"]
    title: str
    action: str
    why_from_this_year: str
    first_step: str
    risk_to_watch: str
    linked_insight_ids: list[str] = Field(default_factory=list)
    cadence: str
    needs_review: bool = False
    flagged_reason: Optional[str] = None


class PlanOut(BaseModel):
    summary: str
    items: list[PlanItemOut]
    mode: Literal["gemini", "heuristic"] = "gemini"
    cached: bool = False
    model_used: str = "heuristic"
    latency_ms: int = 0


# ---------------------------------------------------------------------------
# Story & Privacy Audit Report
# ---------------------------------------------------------------------------

class StorySlide(BaseModel):
    slide_number: int
    kicker: str
    headline: str
    body: str
    stat_label: Optional[str] = None
    stat_value: Optional[str] = None
    theme: Literal["ink", "ember", "sage", "slate", "sand"] = "ink"


class PrivacyAuditItem(BaseModel):
    source_name: str
    date: str
    category: Optional[str] = None
    reason: str = "Marked private — stripped before LLM generation"


class PrivacyAuditReport(BaseModel):
    total_evidence_scanned: int
    public_evidence_used: int
    excluded_private_evidence: int
    excluded_private_insights: int
    excluded_sources: list[PrivacyAuditItem] = Field(default_factory=list)
    leak_scan_status: Literal["clean", "warning"] = "clean"
    leak_warnings: list[str] = Field(default_factory=list)
    llm_storage_policy: str = "store=False (no server-side retention)"


class StoryOut(BaseModel):
    title: str
    subtitle: str
    slides: list[StorySlide]
    excluded_private_evidence: int
    excluded_private_insights: int
    leak_warnings: list[str] = Field(default_factory=list)
    audit: PrivacyAuditReport
    html_export: str
    markdown_export: str
    mode: Literal["gemini", "heuristic"] = "gemini"
    cached: bool = False
    model_used: str = "heuristic"
    latency_ms: int = 0


# ---------------------------------------------------------------------------
# Analytics & Analysis
# ---------------------------------------------------------------------------

class MonthlyStat(BaseModel):
    month: str
    month_label: str
    total_items: int
    journal_count: int
    calendar_hours: float
    expense_total: float
    project_count: int
    drain_mentions: int
    energy_mentions: int
    net_energy: int
    is_gap: bool
    gap_reason: Optional[str] = None


class CategoryBreakdownItem(BaseModel):
    category: str
    count: int
    amount: float
    hours: float


class AnalysisResponse(BaseModel):
    insights: list[InsightOut]
    monthly_stats: list[MonthlyStat]
    category_breakdown: list[CategoryBreakdownItem] = Field(default_factory=list)
    data_gaps: list[str]
    mode: Literal["gemini", "heuristic"]
    generated_at: str
    cached: bool = False
    evidence_hash: str = ""
    model_used: str = "heuristic"
    latency_ms: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
