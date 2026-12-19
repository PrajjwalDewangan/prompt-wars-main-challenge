"""Deterministic analytics, monthly rollups, gap detection, and cache hashing."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from typing import Any

DRAIN_WORDS = (
    "exhaust", "drain", "burnout", "burned", "overwhelm", "stress", "anxious",
    "tired", "late night", "backlog", "context switch", "too many meetings",
    "conflict", "delay", "blocked", "sick", "migraine", "frustrat", "dread",
    "war room", "overtime", "outage", "pager",
)
ENERGY_WORDS = (
    "energiz", "proud", "breakthrough", "flow", "shipped", "launch", "excited",
    "calm", "focus", "clarity", "grateful", "milestone", "deep work", "rested",
    "promoted", "happy", "win", "momentum", "sustainable", "predictable",
)

MONTH_LABELS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def _month_label(ym: str) -> str:
    try:
        idx = int(ym.split("-")[1]) - 1
        if 0 <= idx < 12:
            return MONTH_LABELS[idx]
    except Exception:
        pass
    return ym


def compute_evidence_hash(
    evidence: list[dict[str, Any]],
    overrides: list[dict[str, Any]] | None = None,
    workspace_mode: str = "personal",
) -> str:
    """Deterministic SHA-256 hash over evidence atoms, privacy flags & overrides.

    Used as the cache key so unchanged workspaces return analysis/plan/story in <50ms.
    """
    ev_sig = sorted(
        (
            e["id"],
            e.get("date", ""),
            e.get("source_type", ""),
            bool(e.get("is_private", False)),
            e.get("numeric_value"),
            e.get("category") or "",
            e.get("text", "")[:160],
        )
        for e in evidence
    )
    ov_sig = sorted(
        (o.get("insight_id", ""), o.get("action", ""), o.get("feedback", ""))
        for o in (overrides or [])
    )
    raw = json.dumps({"mode": workspace_mode, "ev": ev_sig, "ov": ov_sig}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def compute_monthly_stats(
    evidence: list[dict[str, Any]], year: int = 2026
) -> tuple[list[dict[str, Any]], list[str]]:
    """Deterministic monthly rollup + explicit data-gap detector."""
    buckets: dict[str, dict[str, Any]] = {}
    for m in range(1, 13):
        key = f"{year}-{m:02d}"
        buckets[key] = {
            "month": key,
            "month_label": MONTH_LABELS[m - 1],
            "total_items": 0,
            "journal_count": 0,
            "calendar_hours": 0.0,
            "expense_total": 0.0,
            "project_count": 0,
            "drain_mentions": 0,
            "energy_mentions": 0,
            "net_energy": 0,
            "is_gap": False,
            "gap_reason": None,
        }

    for ev in evidence:
        mkey = ev.get("month") or f"{year}-01"
        if mkey not in buckets:
            buckets[mkey] = {
                "month": mkey,
                "month_label": _month_label(mkey),
                "total_items": 0,
                "journal_count": 0,
                "calendar_hours": 0.0,
                "expense_total": 0.0,
                "project_count": 0,
                "drain_mentions": 0,
                "energy_mentions": 0,
                "net_energy": 0,
                "is_gap": False,
                "gap_reason": None,
            }
        b = buckets[mkey]
        b["total_items"] += 1
        st = ev.get("source_type", "")
        val = ev.get("numeric_value")
        text_l = (ev.get("text") or "").lower()

        if st in ("journal", "note"):
            b["journal_count"] += 1
        elif st == "calendar":
            b["calendar_hours"] += float(val) if val is not None else 1.0
        elif st == "expense":
            b["expense_total"] += float(val) if val is not None else 0.0
        elif st in ("project", "retro"):
            b["project_count"] += 1

        if any(w in text_l for w in DRAIN_WORDS):
            b["drain_mentions"] += 1
        if any(w in text_l for w in ENERGY_WORDS):
            b["energy_mentions"] += 1

    stats = [buckets[k] for k in sorted(buckets.keys())]
    non_zero = [s["total_items"] for s in stats if s["total_items"] > 0]
    median = sorted(non_zero)[len(non_zero) // 2] if non_zero else 0

    data_gaps: list[str] = []
    for s in stats:
        s["calendar_hours"] = round(s["calendar_hours"], 1)
        s["expense_total"] = round(s["expense_total"], 2)
        s["net_energy"] = s["energy_mentions"] - s["drain_mentions"]
        if s["total_items"] == 0:
            s["is_gap"] = True
            s["gap_reason"] = "No entries recorded at all."
            data_gaps.append(f"{s['month']}: 0 entries recorded.")
        elif s["total_items"] <= 1 and median >= 3:
            s["is_gap"] = True
            s["gap_reason"] = "Very sparse evidence (only 1 item vs typical month)."
            data_gaps.append(f"{s['month']}: only 1 item (evidence is thin).")
        elif s["journal_count"] == 0 and s["total_items"] >= 2:
            s["gap_reason"] = "No qualitative journal notes — only structured logs."

    return stats, data_gaps


def compute_category_breakdown(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate expense amounts, calendar hours, and item counts by category."""
    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"category": "", "count": 0, "amount": 0.0, "hours": 0.0}
    )
    for ev in evidence:
        cat = (ev.get("category") or ev.get("source_type") or "other").strip().lower()
        b = buckets[cat]
        b["category"] = cat
        b["count"] += 1
        val = float(ev["numeric_value"]) if ev.get("numeric_value") is not None else 0.0
        if ev.get("source_type") == "expense":
            b["amount"] += val
        elif ev.get("source_type") == "calendar":
            b["hours"] += val

    items = list(buckets.values())
    for it in items:
        it["amount"] = round(it["amount"], 2)
        it["hours"] = round(it["hours"], 1)
    items.sort(key=lambda x: (x["amount"], x["hours"], x["count"]), reverse=True)
    return items[:10]


def select_high_signal_evidence(
    evidence: list[dict[str, Any]], max_items: int = 45
) -> list[dict[str, Any]]:
    """Pick the most informative Evidence Atoms to keep prompts compact & fast."""
    if len(evidence) <= max_items:
        return evidence

    scored: list[tuple[int, dict[str, Any]]] = []
    seen_months: dict[str, int] = defaultdict(int)
    for ev in evidence:
        text_l = (ev.get("text") or "").lower()
        score = 0
        if ev.get("source_type") in ("journal", "retro"):
            score += 3
        if any(w in text_l for w in DRAIN_WORDS):
            score += 3
        if any(w in text_l for w in ENERGY_WORDS):
            score += 2
        if any(k in text_l for k in ("turning point", "deleted", "async", "goal", "okr")):
            score += 4
        if (ev.get("numeric_value") or 0) >= 200 or (
            ev.get("source_type") == "calendar" and (ev.get("numeric_value") or 0) >= 25
        ):
            score += 2
        scored.append((score, ev))

    scored.sort(key=lambda pair: (pair[0], pair[1].get("date", "")), reverse=True)
    selected: list[dict[str, Any]] = []
    for _, ev in scored:
        m = ev.get("month", "")
        if seen_months[m] >= 6 and len(selected) < max_items - 5:
            continue
        selected.append(ev)
        seen_months[m] += 1
        if len(selected) >= max_items:
            break
    selected.sort(key=lambda e: e.get("date", ""))
    return selected


def retrieve_relevant_evidence(
    evidence: list[dict[str, Any]], question: str, limit: int = 24
) -> list[dict[str, Any]]:
    """Keyword + month + sentiment relevance ranking for Q&A."""
    q = question.lower()
    tokens = [t for t in q.replace("?", "").replace(",", "").replace(".", "").split() if len(t) > 2]
    month_hints = {
        "jan": "-01", "feb": "-02", "mar": "-03", "apr": "-04", "may": "-05",
        "jun": "-06", "jul": "-07", "aug": "-08", "sep": "-09", "oct": "-10",
        "nov": "-11", "dec": "-12",
    }
    target_months = {mm for word, mm in month_hints.items() if word in q}
    ask_drain = any(w in q for w in ("drain", "exhaust", "worst", "tired", "burn", "hard", "stress"))
    ask_energy = any(w in q for w in ("best", "energ", "happy", "proud", "win", "highlight", "calm"))
    ask_spend = any(w in q for w in ("spend", "cost", "money", "expense", "takeout", "food", "budget"))

    scored: list[tuple[int, dict[str, Any]]] = []
    for ev in evidence:
        text_l = (ev.get("text") or "").lower()
        score = 0
        for t in tokens:
            if t in text_l:
                score += 2
            if t in (ev.get("source_type") or "").lower():
                score += 1
            if t in (ev.get("category") or "").lower():
                score += 2
        if target_months and any(ev.get("month", "").endswith(mm) for mm in target_months):
            score += 4
        if ask_drain and any(w in text_l for w in DRAIN_WORDS):
            score += 3
        if ask_energy and any(w in text_l for w in ENERGY_WORDS):
            score += 3
        if ask_spend and ev.get("source_type") == "expense":
            score += 4
        if ev.get("source_type") in ("journal", "retro"):
            score += 1
        scored.append((score, ev))

    scored.sort(key=lambda pair: (pair[0], pair[1].get("date", "")), reverse=True)
    top = [ev for sc, ev in scored[:limit] if sc > 0]
    if len(top) < min(12, len(evidence)):
        seen = {e["id"] for e in top}
        for ev in evidence:
            if ev["id"] not in seen:
                top.append(ev)
                seen.add(ev["id"])
            if len(top) >= min(limit, len(evidence)):
                break
    return top


def summarize_stats_for_prompt(stats: list[dict[str, Any]]) -> str:
    lines = ["month | total | journal | cal_hrs | expenses | projects | drain | energy | gap"]
    for s in stats:
        gap = s["gap_reason"] or ""
        lines.append(
            f"{s['month']} | {s['total_items']} | {s['journal_count']} | "
            f"{s['calendar_hours']} | {s['expense_total']} | {s['project_count']} | "
            f"{s['drain_mentions']} | {s['energy_mentions']} | {gap}"
        )
    return "\n".join(lines)
