"""Tests for deterministic analytics rollups, gap detection, and evidence hash caching."""

from app.services.analytics import (
    compute_category_breakdown,
    compute_evidence_hash,
    compute_monthly_stats,
)


def test_compute_monthly_stats_flags_empty_and_thin_months():
    evidence = [
        {"id": "ev_1", "month": "2026-01", "source_type": "journal", "text": "Felt exhausted by meetings"},
        {"id": "ev_2", "month": "2026-01", "source_type": "calendar", "numeric_value": 25.0, "text": "Syncs"},
        {"id": "ev_3", "month": "2026-01", "source_type": "expense", "numeric_value": 120.0, "category": "takeout", "text": "Delivery"},
        {"id": "ev_4", "month": "2026-02", "source_type": "journal", "text": "Energized and calm deep work"},
        {"id": "ev_5", "month": "2026-02", "source_type": "calendar", "numeric_value": 10.0, "text": "Light"},
        {"id": "ev_6", "month": "2026-02", "source_type": "project", "text": "Shipped v2"},
    ]
    stats, gaps = compute_monthly_stats(evidence, year=2026)
    assert len(stats) == 12
    jan = next(s for s in stats if s["month"] == "2026-01")
    mar = next(s for s in stats if s["month"] == "2026-03")
    assert jan["calendar_hours"] == 25.0
    assert jan["expense_total"] == 120.0
    assert jan["drain_mentions"] == 1
    assert mar["is_gap"] is True
    assert any("2026-03" in g for g in gaps)

    breakdown = compute_category_breakdown(evidence)
    assert breakdown[0]["category"] == "takeout"
    assert breakdown[0]["amount"] == 120.0


def test_evidence_hash_changes_on_privacy_or_override():
    ev = [{"id": "ev_1", "date": "2026-01-01", "source_type": "journal", "is_private": False, "numeric_value": None, "category": "work", "text": "Hi"}]
    h_base = compute_evidence_hash(ev, [], "personal")
    assert h_base == compute_evidence_hash(ev, [], "personal")

    ev_priv = [{**ev[0], "is_private": True}]
    assert compute_evidence_hash(ev_priv, [], "personal") != h_base
    assert compute_evidence_hash(ev, [{"insight_id": "ins_1", "action": "reframe", "feedback": "note"}], "personal") != h_base
