"""Tests for the deterministic hard privacy gate and leak scanner."""

from app.services.privacy import build_privacy_audit, filter_for_sharing, scan_for_leaks


def test_filter_for_sharing_strips_private_evidence_and_linked_insights():
    evidence = [
        {"id": "ev_pub1", "text": "Great launch week", "is_private": False},
        {"id": "ev_priv1", "text": "Riverside Clinic migraine medication", "is_private": True},
    ]
    insights = [
        {"id": "ins_pub", "status": "active", "evidence_ids": ["ev_pub1"]},
        {"id": "ins_priv", "status": "active", "evidence_ids": ["ev_priv1"]},
        {"id": "ins_mixed", "status": "active", "evidence_ids": ["ev_pub1", "ev_priv1"]},
    ]
    pub_ev, priv_ev, pub_ins, excluded_ins = filter_for_sharing(evidence, insights)
    assert [e["id"] for e in pub_ev] == ["ev_pub1"]
    assert [e["id"] for e in priv_ev] == ["ev_priv1"]
    assert [i["id"] for i in pub_ins] == ["ins_pub"]
    assert excluded_ins == 2


def test_scan_for_leaks_clean_and_detected():
    private_ev = [
        {
            "date": "2026-04-02",
            "source_name": "private_journal.md",
            "text": "Confidential medical follow-up at Riverside Clinic for recurring migraine medication adjustment.",
        }
    ]
    assert scan_for_leaks("Focused on async updates and shipped calmly.", private_ev) == []
    warnings = scan_for_leaks("Visited Riverside Clinic for migraine care.", private_ev)
    assert len(warnings) == 1
    assert "private_journal.md" in warnings[0]


def test_build_privacy_audit_report():
    priv_ev = [{"source_name": "secret.md", "date": "2026-05-01", "category": "personal"}]
    audit = build_privacy_audit(
        total_evidence_count=10,
        public_evidence_count=9,
        private_evidence=priv_ev,
        excluded_private_insights=1,
        leak_warnings=[],
    )
    assert audit["leak_scan_status"] == "clean"
    assert audit["excluded_private_evidence"] == 1
    assert audit["llm_storage_policy"] == "store=False (no server-side retention)"
