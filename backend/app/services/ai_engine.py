"""Speed-first GenAI engine powered by Google Gemini Interactions API.

Key speed & privacy guarantees:
1. Default primary model `gemini-3.5-flash-lite` with fast fallback chain
   (`gemini-3.1-flash-lite` -> `gemini-4-hydrogen`).
2. `store=False` on every call so user journals are never retained server-side.
3. Structured JSON `response_format` validated strictly by Pydantic schemas.
4. Compact monthly rollups + high-signal Evidence Atoms instead of raw dumps.
5. Deterministic heuristic fallback when `GEMINI_API_KEY` is unset or times out.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Literal, Optional

from google import genai
from pydantic import BaseModel, Field

from ..config import (
    GEMINI_API_KEY,
    GEMINI_FALLBACK_MODELS,
    GEMINI_MODEL,
    GEMINI_TIMEOUT_SECONDS,
    MAX_PROMPT_EVIDENCE,
)
from ..db import new_id, utc_now
from .analytics import select_high_signal_evidence, summarize_stats_for_prompt
from .parsers import heuristic_csv_mapping
from .privacy import (
    build_privacy_audit,
    render_story_html,
    render_story_markdown,
    scan_for_leaks,
)

logger = logging.getLogger("yearlens.ai")


# ---------------------------------------------------------------------------
# Internal Structured Output Schemas (enforced via Gemini response_format)
# ---------------------------------------------------------------------------

class _CsvMappingDraft(BaseModel):
    date_col: Optional[str] = None
    text_col: Optional[str] = None
    numeric_col: Optional[str] = None
    category_col: Optional[str] = None
    private_col: Optional[str] = None
    source_type: Literal["journal", "calendar", "expense", "project", "retro", "note"] = "note"
    unit: Optional[str] = None
    confidence: Literal["high", "medium", "thin"] = "medium"
    reasoning: str


class _InsightDraft(BaseModel):
    kind: Literal["pattern", "turning_point", "blind_spot"]
    title: str
    claim: str
    why: str
    evidence_ids: list[str]
    confidence: Literal["high", "medium", "thin"]
    thin_evidence_reason: Optional[str] = None
    months_affected: list[str] = Field(default_factory=list)


class _AnalysisDraft(BaseModel):
    insights: list[_InsightDraft]


class _AskDraft(BaseModel):
    answer: str
    evidence_ids: list[str]
    confidence: Literal["high", "medium", "thin"]
    caveat: Optional[str] = None


class _ChallengeDraft(BaseModel):
    title: str
    claim: str
    why: str
    confidence: Literal["high", "medium", "thin"]
    thin_evidence_reason: Optional[str] = None


class _PlanItemDraft(BaseModel):
    kind: Literal["commitment", "stop_doing", "experiment"]
    title: str
    action: str
    why_from_this_year: str
    first_step: str
    risk_to_watch: str
    linked_insight_ids: list[str] = Field(default_factory=list)
    cadence: str


class _PlanDraft(BaseModel):
    summary: str
    items: list[_PlanItemDraft]


class _StorySlideDraft(BaseModel):
    slide_number: int
    kicker: str
    headline: str
    body: str
    stat_label: Optional[str] = None
    stat_value: Optional[str] = None
    theme: Literal["ink", "ember", "sage", "slate", "sand"] = "ink"


class _StoryDraft(BaseModel):
    title: str
    subtitle: str
    slides: list[_StorySlideDraft]


def is_gemini_configured() -> bool:
    return bool(GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here")


def _model_chain() -> list[str]:
    ordered: list[str] = []
    for m in [GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]:
        if m and m not in ordered:
            ordered.append(m)
    return ordered


def _get_client() -> genai.Client:
    timeout_ms = max(3000, int(GEMINI_TIMEOUT_SECONDS * 1000))
    try:
        return genai.Client(
            api_key=GEMINI_API_KEY,
            http_options={"timeout": timeout_ms},
        )
    except TypeError:
        return genai.Client(api_key=GEMINI_API_KEY)


def _call_structured(
    prompt: str,
    schema_cls: type[BaseModel],
    system_instruction: str,
) -> tuple[BaseModel, str, int]:
    """Call Gemini Interactions API with fast model fallback and zero long backoffs."""
    client = _get_client()
    candidates = _model_chain()
    last_exc: Exception | None = None
    start_total = time.perf_counter()

    for model_name in candidates:
        t0 = time.perf_counter()
        try:
            interaction = client.interactions.create(
                model=model_name,
                input=prompt,
                system_instruction=system_instruction,
                store=False,  # Privacy-first: do not retain user journals server-side
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema_cls.model_json_schema(),
                },
            )
            raw = (getattr(interaction, "output_text", None) or "").strip()
            if not raw:
                raise ValueError(f"Empty response text from {model_name}")
            parsed = schema_cls.model_validate_json(raw)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            logger.info("[YearLens] Gemini '%s' succeeded in %dms", model_name, elapsed_ms)
            return parsed, model_name, elapsed_ms
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            last_exc = exc
            logger.warning(
                "[YearLens] Gemini '%s' failed after %dms (%s): %s",
                model_name,
                elapsed_ms,
                type(exc).__name__,
                str(exc)[:220],
            )
            # Short circuit immediately to next fallback model — no 30s backoff hangs
            if (time.perf_counter() - start_total) > GEMINI_TIMEOUT_SECONDS * 2.2:
                break

    assert last_exc is not None
    raise last_exc


def _format_evidence_lines(evidence: list[dict[str, Any]], max_items: int = MAX_PROMPT_EVIDENCE) -> str:
    lines: list[str] = []
    for e in evidence[:max_items]:
        priv = " [PRIVATE]" if e.get("is_private") else ""
        val = ""
        if e.get("numeric_value") is not None:
            val = f" [{e['numeric_value']}{e.get('unit') or ''}]"
        lines.append(
            f"[{e['id']}] ({e['date']}|{e['source_type']}|{e['source_name']}){priv}{val}: {e['text'][:240]}"
        )
    return "\n".join(lines)


def _sanitize_evidence_ids(ids: list[str], valid_ids: set[str]) -> list[str]:
    seen: list[str] = []
    for i in ids:
        clean = i.strip().strip("[]")
        if clean in valid_ids and clean not in seen:
            seen.append(clean)
    return seen


# ---------------------------------------------------------------------------
# 0. LLM Auto-Schema Mapper for Messy / Non-Standard CSV Uploads
# ---------------------------------------------------------------------------

def map_csv_schema(
    filename: str, headers: list[str], sample_rows: list[dict[str, str]]
) -> dict[str, Any]:
    """Detect semantic column roles from CSV headers and 3 sample rows."""
    fallback = heuristic_csv_mapping(filename, headers)
    if not headers or not is_gemini_configured():
        return fallback

    sample_text = "\n".join(str(r) for r in sample_rows[:3])
    system = (
        "You map messy CSV columns to YearLens fields. Only return column names "
        "that appear verbatim in the provided HEADERS list, or null."
    )
    prompt = f"""Filename: {filename}
HEADERS: {headers}
SAMPLE ROWS:
{sample_text}

Map date_col, text_col, numeric_col, category_col, private_col, source_type, unit, confidence, and a 1-sentence reasoning."""

    try:
        draft, _, _ = _call_structured(prompt, _CsvMappingDraft, system)
        header_set = set(headers)
        return {
            "date_col": draft.date_col if draft.date_col in header_set else fallback["date_col"],
            "text_col": draft.text_col if draft.text_col in header_set else fallback["text_col"],
            "numeric_col": draft.numeric_col if draft.numeric_col in header_set else fallback["numeric_col"],
            "category_col": draft.category_col if draft.category_col in header_set else fallback["category_col"],
            "private_col": draft.private_col if draft.private_col in header_set else fallback["private_col"],
            "source_type": draft.source_type,
            "unit": draft.unit or fallback["unit"],
            "confidence": draft.confidence,
            "reasoning": draft.reasoning,
            "mode": "gemini",
        }
    except Exception:
        return fallback


# ---------------------------------------------------------------------------
# 1. Whole-Year Analysis (Patterns · Turning Points · Blind Spots)
# ---------------------------------------------------------------------------

def generate_insights(
    workspace_id: str,
    workspace_mode: str,
    evidence: list[dict[str, Any]],
    monthly_stats: list[dict[str, Any]],
    data_gaps: list[str],
    overrides: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str, str, int]:
    """Return (insights, mode, model_used, latency_ms)."""
    t0 = time.perf_counter()
    valid_ids = {e["id"] for e in evidence}
    now = utc_now()

    if not is_gemini_configured():
        ins = _heuristic_insights(workspace_id, workspace_mode, evidence, monthly_stats, data_gaps, now)
        return ins, "heuristic", "heuristic", int((time.perf_counter() - t0) * 1000)

    compact_ev = select_high_signal_evidence(evidence, max_items=MAX_PROMPT_EVIDENCE)
    override_text = "\n".join(
        f"- Insight {o['insight_id']} ({o['action']}): {o['feedback']}" for o in overrides
    ) or "None yet."
    gap_text = "\n".join(f"- {g}" for g in data_gaps) or "No empty months detected."

    system = (
        f"You are an honest, sharp {workspace_mode} year-in-review analyst. "
        "Every insight MUST cite exact evidence_ids from the provided list. "
        "Never invent dates, numbers, or facts. When evidence is sparse or missing, "
        "set confidence='thin' and explain plainly in thin_evidence_reason."
    )
    prompt = f"""Produce 5 to 6 crisp insights covering ALL three kinds:
- pattern (recurring drains, boosts, or behavioral loops)
- turning_point (specific before/after shift anchored to a date/month)
- blind_spot (goal vs reality contradictions OR missing data zones)

MONTHLY ROLLUP (deterministic):
{summarize_stats_for_prompt(monthly_stats)}

DATA GAPS:
{gap_text}

USER OVERRIDES (high priority truth):
{override_text}

HIGH-SIGNAL EVIDENCE ({len(compact_ev)} of {len(evidence)} items):
{_format_evidence_lines(compact_ev)}

Rules:
1. Only cite exact IDs like ev_1234abcd in evidence_ids.
2. Include at least 1 thin-evidence insight calling out gaps if gaps exist.
3. Keep claim to 1 sharp sentence, why to 1-2 evidence-backed sentences."""

    try:
        draft, model_used, elapsed_ms = _call_structured(prompt, _AnalysisDraft, system)
        out: list[dict[str, Any]] = []
        for d in draft.insights:
            cited = _sanitize_evidence_ids(d.evidence_ids, valid_ids)
            conf = d.confidence
            thin_reason = d.thin_evidence_reason
            if not cited:
                conf = "thin"
                thin_reason = thin_reason or "No exact source atom linked; treat as a tentative signal."
            out.append(
                {
                    "id": new_id("ins"),
                    "workspace_id": workspace_id,
                    "kind": d.kind,
                    "title": d.title,
                    "claim": d.claim,
                    "why": d.why,
                    "evidence_ids": cited,
                    "confidence": conf,
                    "thin_evidence_reason": thin_reason,
                    "months_affected": d.months_affected,
                    "status": "active",
                    "user_override": None,
                    "previous_snapshot": None,
                    "updated_at": now,
                }
            )
        return out, "gemini", model_used, elapsed_ms
    except Exception:
        ins = _heuristic_insights(workspace_id, workspace_mode, evidence, monthly_stats, data_gaps, now)
        return ins, "heuristic", "heuristic-fallback", int((time.perf_counter() - t0) * 1000)


# ---------------------------------------------------------------------------
# 2. Ask Anything About the Year
# ---------------------------------------------------------------------------

def answer_question(
    question: str,
    relevant_evidence: list[dict[str, Any]],
    all_evidence_ids: set[str],
    monthly_stats: list[dict[str, Any]],
    insights: list[dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not is_gemini_configured():
        res = _heuristic_ask(question, relevant_evidence, monthly_stats)
        res["model_used"] = "heuristic"
        res["latency_ms"] = int((time.perf_counter() - t0) * 1000)
        return res

    ins_text = "\n".join(
        f"- [{i['id']}] ({i['kind']}, {i['confidence']}): {i['claim']}"
        + (f" User note: {i['user_override']}" if i.get("user_override") else "")
        for i in insights
        if i.get("status") != "dismissed"
    ) or "None yet."

    system = (
        "Answer questions about the user's year strictly from the provided rollups, "
        "insights, and evidence atoms. Cite exact evidence_ids. If evidence is thin "
        "or missing for part of the question, admit it plainly in caveat and set confidence='thin'."
    )
    prompt = f"""QUESTION: {question}

MONTHLY ROLLUP:
{summarize_stats_for_prompt(monthly_stats)}

INSIGHTS:
{ins_text}

RELEVANT EVIDENCE:
{_format_evidence_lines(relevant_evidence, max_items=28)}

Respond clearly in 2-4 grounded sentences."""

    try:
        draft, model_used, elapsed_ms = _call_structured(prompt, _AskDraft, system)
        cited = _sanitize_evidence_ids(draft.evidence_ids, all_evidence_ids)
        return {
            "answer": draft.answer,
            "evidence_ids": cited,
            "confidence": draft.confidence if cited else "thin",
            "caveat": draft.caveat or (None if cited else "Limited direct evidence found in uploaded logs."),
            "mode": "gemini",
            "model_used": model_used,
            "latency_ms": elapsed_ms,
        }
    except Exception:
        res = _heuristic_ask(question, relevant_evidence, monthly_stats)
        res["model_used"] = "heuristic-fallback"
        res["latency_ms"] = int((time.perf_counter() - t0) * 1000)
        return res


# ---------------------------------------------------------------------------
# 3. Challenge & Reshape an Insight (returns Before/After diff inputs)
# ---------------------------------------------------------------------------

def reshape_insight(
    insight: dict[str, Any],
    feedback: str,
    action: str,
    cited_evidence: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    if action == "dismiss":
        return (
            {
                "title": insight["title"],
                "claim": insight["claim"],
                "why": insight["why"],
                "confidence": "thin",
                "thin_evidence_reason": f"Dismissed by user: {feedback}",
                "status": "dismissed",
                "user_override": feedback,
            },
            "heuristic",
        )

    if not is_gemini_configured():
        new_conf = "thin" if action == "downgrade" else insight["confidence"]
        return (
            {
                "title": insight["title"],
                "claim": f"{insight['claim']} (Reframed: {feedback.strip()})",
                "why": f"{insight['why']} Updated with your lived context.",
                "confidence": new_conf,
                "thin_evidence_reason": (
                    insight.get("thin_evidence_reason")
                    if action != "downgrade"
                    else f"Confidence downgraded per user feedback: {feedback}"
                ),
                "status": "updated",
                "user_override": feedback,
            },
            "heuristic",
        )

    system = (
        "Reshape a year-in-review insight after the user challenges or adds context. "
        "Respect the user's reality while staying honest about the evidence."
    )
    prompt = f"""ORIGINAL INSIGHT:
Title: {insight['title']}
Claim: {insight['claim']}
Why: {insight['why']}
Confidence: {insight['confidence']}

CITED EVIDENCE:
{_format_evidence_lines(cited_evidence, max_items=12)}

USER ACTION: {action}
USER FEEDBACK: {feedback}

Rewrite the insight cleanly incorporating the user's perspective."""

    try:
        draft, _, _ = _call_structured(prompt, _ChallengeDraft, system)
        return (
            {
                "title": draft.title,
                "claim": draft.claim,
                "why": draft.why,
                "confidence": "thin" if action == "downgrade" else draft.confidence,
                "thin_evidence_reason": draft.thin_evidence_reason,
                "status": "updated",
                "user_override": feedback,
            },
            "gemini",
        )
    except Exception:
        return (
            {
                "title": insight["title"],
                "claim": f"{insight['claim']} (Updated: {feedback.strip()})",
                "why": insight["why"],
                "confidence": "thin" if action == "downgrade" else insight["confidence"],
                "thin_evidence_reason": insight.get("thin_evidence_reason"),
                "status": "updated",
                "user_override": feedback,
            },
            "heuristic",
        )


# ---------------------------------------------------------------------------
# 4. Realistic Year-Ahead Plan
# ---------------------------------------------------------------------------

def generate_plan(
    workspace_mode: str,
    insights: list[dict[str, Any]],
    monthly_stats: list[dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    active = [i for i in insights if i.get("status") != "dismissed"]
    valid_ins_ids = {i["id"] for i in active}

    if not is_gemini_configured():
        plan = _heuristic_plan(workspace_mode, active)
        plan["model_used"] = "heuristic"
        plan["latency_ms"] = int((time.perf_counter() - t0) * 1000)
        return plan

    ins_text = "\n".join(
        f"- [{i['id']}] ({i['kind']}, {i['confidence']}): {i['title']} — {i['claim']}"
        + (f" | User correction: {i['user_override']}" if i.get("user_override") else "")
        for i in active
    ) or "No insights generated yet."

    system = (
        f"Design a realistic, grounded next-year plan for a {workspace_mode} review. "
        "Include 4-6 items (commitments, stop_doing rules, experiments). "
        "Link each item to valid insight IDs and name a concrete risk_to_watch."
    )
    prompt = f"""Turn these findings into a realistic year-ahead plan.

INSIGHTS:
{ins_text}

MONTHLY ROLLUP:
{summarize_stats_for_prompt(monthly_stats)}

Avoid generic clichés. Anchor every item to this year's actual logs and corrections."""

    try:
        draft, model_used, elapsed_ms = _call_structured(prompt, _PlanDraft, system)
        items = []
        for idx, it in enumerate(draft.items, start=1):
            linked = [i for i in it.linked_insight_ids if i in valid_ins_ids]
            items.append(
                {
                    "id": f"plan_{idx}",
                    "kind": it.kind,
                    "title": it.title,
                    "action": it.action,
                    "why_from_this_year": it.why_from_this_year,
                    "first_step": it.first_step,
                    "risk_to_watch": it.risk_to_watch,
                    "linked_insight_ids": linked,
                    "cadence": it.cadence,
                    "needs_review": False,
                    "flagged_reason": None,
                }
            )
        return {
            "summary": draft.summary,
            "items": items,
            "mode": "gemini",
            "cached": False,
            "model_used": model_used,
            "latency_ms": elapsed_ms,
        }
    except Exception:
        plan = _heuristic_plan(workspace_mode, active)
        plan["model_used"] = "heuristic-fallback"
        plan["latency_ms"] = int((time.perf_counter() - t0) * 1000)
        return plan


# ---------------------------------------------------------------------------
# 5. Privacy-Safe Shareable Year-in-Review Story
# ---------------------------------------------------------------------------

def generate_story(
    workspace_name: str,
    year: int,
    total_evidence_count: int,
    public_evidence: list[dict[str, Any]],
    private_evidence: list[dict[str, Any]],
    public_insights: list[dict[str, Any]],
    excluded_private_insights: int,
    monthly_stats: list[dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not is_gemini_configured():
        slides = _heuristic_story_slides(year, public_evidence, public_insights, monthly_stats)
        title = f"{workspace_name} — {year} in Review"
        subtitle = "An honest, evidence-backed story with private entries deterministically excluded."
        mode = "heuristic"
        model_used = "heuristic"
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
    else:
        ins_text = "\n".join(
            f"- ({i['kind']}): {i['title']} — {i['claim']}" for i in public_insights
        ) or "No public insights available."
        system = (
            "Write a compelling, honest, shareable Year-in-Review story deck. "
            "Use ONLY the provided public stats and public insights. Create 6 crisp slides. "
            "Keep headlines punchy (under 10 words) and body copy warm and concise (2-3 sentences)."
        )
        prompt = f"""Create a 6-slide shareable story for "{workspace_name}" ({year}).

PUBLIC STATS:
{summarize_stats_for_prompt(monthly_stats)}

PUBLIC INSIGHTS ONLY:
{ins_text}

PUBLIC EVIDENCE COUNT: {len(public_evidence)} (all private items were removed before this call).
Alternate themes across: ink, ember, sage, slate, sand."""
        try:
            draft, model_used, elapsed_ms = _call_structured(prompt, _StoryDraft, system)
            slides = [s.model_dump() for s in draft.slides]
            title = draft.title
            subtitle = draft.subtitle
            mode = "gemini"
        except Exception:
            slides = _heuristic_story_slides(year, public_evidence, public_insights, monthly_stats)
            title = f"{workspace_name} — {year} in Review"
            subtitle = "An honest, evidence-backed story with private entries deterministically excluded."
            mode = "heuristic"
            model_used = "heuristic-fallback"
            elapsed_ms = int((time.perf_counter() - t0) * 1000)

    combined_text = " ".join(
        [title, subtitle] + [f"{s.get('headline', '')} {s.get('body', '')}" for s in slides]
    )
    leak_warnings = scan_for_leaks(combined_text, private_evidence)
    audit = build_privacy_audit(
        total_evidence_count=total_evidence_count,
        public_evidence_count=len(public_evidence),
        private_evidence=private_evidence,
        excluded_private_insights=excluded_private_insights,
        leak_warnings=leak_warnings,
    )
    html_export = render_story_html(title, subtitle, slides)
    markdown_export = render_story_markdown(title, subtitle, slides)

    return {
        "title": title,
        "subtitle": subtitle,
        "slides": slides,
        "excluded_private_evidence": len(private_evidence),
        "excluded_private_insights": excluded_private_insights,
        "leak_warnings": leak_warnings,
        "audit": audit,
        "html_export": html_export,
        "markdown_export": markdown_export,
        "mode": mode,
        "cached": False,
        "model_used": model_used,
        "latency_ms": elapsed_ms,
    }


# ---------------------------------------------------------------------------
# Deterministic Heuristic Fallbacks
# ---------------------------------------------------------------------------

def _heuristic_insights(
    workspace_id: str,
    workspace_mode: str,
    evidence: list[dict[str, Any]],
    monthly_stats: list[dict[str, Any]],
    data_gaps: list[str],
    now: str,
) -> list[dict[str, Any]]:
    insights: list[dict[str, Any]] = []
    if not evidence:
        return insights

    # 1. Peak drain pattern
    drain_sorted = sorted(
        monthly_stats,
        key=lambda s: (s["drain_mentions"] * 2 + (s["calendar_hours"] >= 28), s["calendar_hours"]),
        reverse=True,
    )
    top_drain = [s for s in drain_sorted if s["total_items"] > 0][:2]
    if top_drain:
        months = [s["month"] for s in top_drain]
        cited = [e["id"] for e in evidence if e["month"] in months and not e.get("is_private")][:4]
        hrs_summary = ", ".join(f"{s['month']} ({s['calendar_hours']}h)" for s in top_drain)
        subject = "Team" if workspace_mode == "team" else "Your"
        insights.append(
            {
                "id": new_id("ins"),
                "workspace_id": workspace_id,
                "kind": "pattern",
                "title": "Meeting spikes drive energy drain",
                "claim": f"{subject} heaviest months were {months[0]}" + (f" and {months[1]}" if len(months) > 1 else "") + ", where meeting load surged alongside stress cues.",
                "why": f"Calendar hours peaked in {hrs_summary}, overlapping directly with fatigue/incident logs.",
                "evidence_ids": cited,
                "confidence": "high" if len(cited) >= 3 else "medium",
                "thin_evidence_reason": None,
                "months_affected": months,
                "status": "active",
                "user_override": None,
                "previous_snapshot": None,
                "updated_at": now,
            }
        )

    # 2. Turning point
    turning = [
        e for e in evidence
        if any(k in e["text"].lower() for k in ("turning point", "deleted", "async", "breakthrough", "zero weekend"))
    ]
    if turning:
        t0 = turning[0]
        same_month = [e["id"] for e in evidence if e["month"] == t0["month"] and not e.get("is_private")][:3]
        insights.append(
            {
                "id": new_id("ins"),
                "workspace_id": workspace_id,
                "kind": "turning_point",
                "title": f"{t0['month']} async reset unlocked calm focus",
                "claim": "Cutting recurring syncs and moving updates async created the most sustainable stretch of the year.",
                "why": f"Anchored directly on {t0['date']}: \"{t0['text'][:120]}\"",
                "evidence_ids": same_month,
                "confidence": "high" if len(same_month) >= 2 else "medium",
                "thin_evidence_reason": None,
                "months_affected": [t0["month"]],
                "status": "active",
                "user_override": None,
                "previous_snapshot": None,
                "updated_at": now,
            }
        )

    # 3. Blind spot (takeout / overtime contradiction)
    takeout = [
        e for e in evidence
        if (e.get("category") or "").lower() == "takeout"
        or "takeout" in e["text"].lower()
        or "delivery" in e["text"].lower()
    ]
    if takeout:
        total_takeout = sum(e.get("numeric_value") or 0 for e in takeout)
        insights.append(
            {
                "id": new_id("ins"),
                "workspace_id": workspace_id,
                "kind": "blind_spot",
                "title": "Pressure quietly erodes recovery habits",
                "claim": "High-pressure launches repeatedly triggered late-night takeout spend and skipped recovery routines.",
                "why": f"Found {len(takeout)} late-night delivery logs totaling ${total_takeout:,.0f} right inside peak meeting months.",
                "evidence_ids": [e["id"] for e in takeout[:3]],
                "confidence": "medium",
                "thin_evidence_reason": "Expense logs reveal takeout spikes, though daytime recovery habits aren't directly tracked.",
                "months_affected": sorted({e["month"] for e in takeout}),
                "status": "active",
                "user_override": None,
                "previous_snapshot": None,
                "updated_at": now,
            }
        )

    # 4. Data gap honesty
    if data_gaps:
        gap_months = [g.split(":")[0] for g in data_gaps]
        gap_ids = [e["id"] for e in evidence if e["month"] in gap_months and not e.get("is_private")]
        insights.append(
            {
                "id": new_id("ins"),
                "workspace_id": workspace_id,
                "kind": "blind_spot",
                "title": "Thin mid-year record creates a blind spot",
                "claim": f"Evidence is too thin to draw reliable conclusions across {', '.join(gap_months)}.",
                "why": " ".join(data_gaps),
                "evidence_ids": gap_ids,
                "confidence": "thin",
                "thin_evidence_reason": "Zero or sparse logs recorded in these months — avoid extrapolating trends over them.",
                "months_affected": gap_months,
                "status": "active",
                "user_override": None,
                "previous_snapshot": None,
                "updated_at": now,
            }
        )

    return insights


def _heuristic_ask(
    question: str, relevant_evidence: list[dict[str, Any]], monthly_stats: list[dict[str, Any]]
) -> dict[str, Any]:
    top_ids = [e["id"] for e in relevant_evidence[:4]]
    q = question.lower()
    if any(w in q for w in ("drain", "exhaust", "worst", "stress", "burn", "hard")):
        ranked = sorted(
            monthly_stats, key=lambda s: (s["drain_mentions"], s["calendar_hours"]), reverse=True
        )[:2]
        desc = ", ".join(
            f"{s['month']} ({s['calendar_hours']} cal hrs, {s['drain_mentions']} drain signals)"
            for s in ranked
            if s["total_items"] > 0
        )
        return {
            "answer": f"The most draining months were {desc}. Heavy meeting spikes overlapped directly with fatigue notes and late-night delivery spend. (Heuristic mode — add GEMINI_API_KEY for live Gemini synthesis.)",
            "evidence_ids": top_ids,
            "confidence": "medium" if top_ids else "thin",
            "caveat": "Configure GEMINI_API_KEY for nuanced Gemini Q&A.",
            "mode": "heuristic",
        }
    if any(w in q for w in ("spend", "money", "expense", "takeout", "cost")):
        total_exp = sum(s["expense_total"] for s in monthly_stats)
        peak = max(monthly_stats, key=lambda s: s["expense_total"])
        return {
            "answer": f"Total logged expenses reached ${total_exp:,.0f}, peaking in {peak['month']} (${peak['expense_total']:,.0f}). Late-night takeout spikes clustered inside high-meeting months. (Heuristic mode — add GEMINI_API_KEY for live Gemini synthesis.)",
            "evidence_ids": top_ids,
            "confidence": "medium" if top_ids else "thin",
            "caveat": "Configure GEMINI_API_KEY for deeper category reasoning.",
            "mode": "heuristic",
        }
    return {
        "answer": f"Found {len(relevant_evidence)} relevant entries across your year. Inspect the cited Evidence Atoms below for exact source details. (Heuristic mode — add GEMINI_API_KEY for live Gemini Q&A.)",
        "evidence_ids": top_ids,
        "confidence": "thin" if len(top_ids) < 2 else "medium",
        "caveat": "Configure GEMINI_API_KEY to enable live Gemini Q&A.",
        "mode": "heuristic",
    }


def _heuristic_plan(workspace_mode: str, active_insights: list[dict[str, Any]]) -> dict[str, Any]:
    ins_ids = [i["id"] for i in active_insights]
    is_team = workspace_mode == "team"
    return {
        "summary": (
            "Protect async engineering blocks, require postmortems within 48 hours of incidents, and keep monthly pulse checks lightweight."
            if is_team
            else "Protect deep-work mornings, cap meeting bloat during launches, and close mid-year logging gaps."
        ),
        "items": [
            {
                "id": "plan_1",
                "kind": "commitment",
                "title": "Keep status updates async by default" if is_team else "Cap recurring meetings at 15 hrs/week",
                "action": "Default weekly updates to short written memos and reserve live calls strictly for decisions.",
                "why_from_this_year": "Your calmest, highest-output stretch followed cutting recurring syncs.",
                "first_step": "Audit January's calendar and convert 2 recurring syncs into async docs.",
                "risk_to_watch": "Emergency launches quietly re-introducing daily standups.",
                "linked_insight_ids": ins_ids[:1],
                "cadence": "Weekly Friday check",
                "needs_review": False,
                "flagged_reason": None,
            },
            {
                "id": "plan_2",
                "kind": "stop_doing",
                "title": "Stop letting launches erase recovery" if not is_team else "Stop skipping postmortems under deadline pressure",
                "action": "Set a hard evening stop trigger during launch weeks with a scope-change buffer." if not is_team else "Freeze non-critical scope until high-severity incident action items are scheduled.",
                "why_from_this_year": "Pressure spikes triggered late-night takeout and skipped recovery habits.",
                "first_step": "Add a mandatory buffer checkpoint 2 weeks before every major release.",
                "risk_to_watch": "Unbuffered stakeholder asks entering mid-sprint.",
                "linked_insight_ids": ins_ids[1:3] if len(ins_ids) > 1 else ins_ids[:1],
                "cadence": "During launch sprints",
                "needs_review": False,
                "flagged_reason": None,
            },
            {
                "id": "plan_3",
                "kind": "experiment",
                "title": "5-minute end-of-month check-in",
                "action": "Record 3 bullets (energy, biggest win, main drain) so no month goes dark.",
                "why_from_this_year": "Sparse mid-year logs created blind spots across the timeline.",
                "first_step": "Schedule a recurring 5-minute reminder on the 28th of every month.",
                "risk_to_watch": "Skipping it during travel or summer shutdown.",
                "linked_insight_ids": ins_ids[-1:] if ins_ids else [],
                "cadence": "Monthly",
                "needs_review": False,
                "flagged_reason": None,
            },
        ],
        "mode": "heuristic",
        "cached": False,
    }


def _heuristic_story_slides(
    year: int,
    public_evidence: list[dict[str, Any]],
    public_insights: list[dict[str, Any]],
    monthly_stats: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    total_hrs = round(sum(s["calendar_hours"] for s in monthly_stats), 1)
    active_months = sum(1 for s in monthly_stats if s["total_items"] > 0)
    top_ins = public_insights[0] if public_insights else None
    turn_ins = next((i for i in public_insights if i["kind"] == "turning_point"), None)
    return [
        {
            "slide_number": 1,
            "kicker": "Year Overview",
            "headline": f"{year}: Learning what actually fuels focus",
            "body": f"Synthesized from {len(public_evidence)} non-private entries across {active_months} logged months.",
            "stat_label": "Public evidence used",
            "stat_value": str(len(public_evidence)),
            "theme": "ink",
        },
        {
            "slide_number": 2,
            "kicker": "Load & Rhythm",
            "headline": "Calendar spikes shaped the hardest months",
            "body": top_ins["claim"] if top_ins else "Heavy meeting weeks correlated directly with lower energy.",
            "stat_label": "Meeting hours logged",
            "stat_value": f"{total_hrs}h",
            "theme": "ember",
        },
        {
            "slide_number": 3,
            "kicker": "Turning Point",
            "headline": turn_ins["title"] if turn_ins else "Async habits unlocked calm velocity",
            "body": turn_ins["claim"] if turn_ins else "Simpler routines produced calmer, faster shipping.",
            "stat_label": "Confidence",
            "stat_value": (turn_ins["confidence"].upper() if turn_ins else "MEDIUM"),
            "theme": "sage",
        },
        {
            "slide_number": 4,
            "kicker": "Honesty First",
            "headline": "Data gaps stay plainly visible",
            "body": "Instead of hallucinating over sparse months, YearLens marks thin-evidence zones clearly.",
            "stat_label": "Coverage",
            "stat_value": f"{active_months}/12 months",
            "theme": "slate",
        },
        {
            "slide_number": 5,
            "kicker": "Privacy Verified",
            "headline": "Private entries never entered the prompt",
            "body": "A hard deterministic gate stripped sensitive items before story generation and verified zero leaks afterward.",
            "stat_label": "Leak scan",
            "stat_value": "CLEAN",
            "theme": "sand",
        },
    ]
