"""End-to-end smoke test covering the full YearLens v2 user workflow."""

import json


def test_full_end_to_end_workflow_with_privacy_and_cascade(client):
    # 1. Start isolated demo session (seeds BOTH Personal & Team 2026 workspaces)
    auth = client.post("/api/auth/demo")
    assert auth.status_code == 201
    token = auth.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    workspaces = client.get("/api/workspaces", headers=headers).json()
    assert len(workspaces) == 2
    modes = {w["mode"] for w in workspaces}
    assert modes == {"personal", "team"}
    ws_id = auth.json()["default_workspace_id"]

    # 2. CSV Auto-Schema Mapper preview
    csv_bytes = b"Date,Activity,Cost,Tag\n2026-07-08,Team lunch,75,food\n"
    preview = client.post(
        f"/api/workspaces/{ws_id}/sources/preview-csv",
        headers=headers,
        files={"file": ("lunch.csv", csv_bytes, "text/csv")},
    )
    assert preview.status_code == 200
    mapping = preview.json()["mapping"]
    assert mapping["date_col"] == "Date"
    assert mapping["numeric_col"] == "Cost"

    # 3. Upload using mapped schema
    uploaded = client.post(
        f"/api/workspaces/{ws_id}/sources/upload",
        headers=headers,
        files={"file": ("lunch.csv", csv_bytes, "text/csv")},
        data={"mapping_json": json.dumps(mapping)},
    )
    assert uploaded.status_code == 200
    assert len(uploaded.json()) == 1

    # 4. Run SSE streaming analysis
    with client.stream("POST", f"/api/workspaces/{ws_id}/analyze/stream", headers=headers) as stream_res:
        assert stream_res.status_code == 200
        body = "".join(stream_res.iter_text())
    assert "event: step" in body
    assert "event: complete" in body

    # Second run MUST hit cache fast
    cached_res = client.post(f"/api/workspaces/{ws_id}/analyze", headers=headers)
    assert cached_res.status_code == 200
    assert cached_res.json()["cached"] is True
    assert cached_res.json()["latency_ms"] < 250
    insights = cached_res.json()["insights"]
    assert len(insights) >= 3

    # 5. Ask a question and verify clickable citations exist in workspace
    ev_ids = {e["id"] for e in client.get(f"/api/workspaces/{ws_id}/evidence", headers=headers).json()}
    ask_res = client.post(
        f"/api/workspaces/{ws_id}/ask",
        headers=headers,
        json={"question": "Which months drained me most, and why?"},
    )
    assert ask_res.status_code == 200
    for cid in ask_res.json()["evidence_ids"]:
        assert cid in ev_ids

    # 6. Generate Year-Ahead Plan
    plan_res = client.post(f"/api/workspaces/{ws_id}/plan", headers=headers)
    assert plan_res.status_code == 200
    assert len(plan_res.json()["items"]) >= 3

    # 7. Challenge an insight linked to a plan item -> verify Before/After diff + cascading flag
    linked_ins_id = plan_res.json()["items"][0]["linked_insight_ids"][0]
    chal_res = client.post(
        f"/api/workspaces/{ws_id}/insights/{linked_ins_id}/challenge",
        headers=headers,
        json={"action": "reframe", "feedback": "March spike was caused by two teammates on leave."},
    )
    assert chal_res.status_code == 200
    chal = chal_res.json()
    assert chal["before"]["claim"] != chal["after"]["claim"]
    assert chal["flagged_plan_count"] >= 1

    # Confirm plan item is now flagged
    updated_plan = client.get(f"/api/workspaces/{ws_id}/plan", headers=headers).json()
    assert any(item["needs_review"] is True for item in updated_plan["items"])

    # 8. Generate Story & assert HARD privacy leak protection
    story_res = client.post(f"/api/workspaces/{ws_id}/story", headers=headers)
    assert story_res.status_code == 200
    story = story_res.json()
    assert story["excluded_private_evidence"] == 2
    assert story["audit"]["leak_scan_status"] == "clean"
    assert story["leak_warnings"] == []

    # Verify secret phrases from personal_2026.py NEVER appear in exports or slides
    combined = (story["html_export"] + story["markdown_export"]).lower()
    assert "riverside clinic" not in combined
    assert "migraine medication" not in combined
    assert "mortgage refinancing" not in combined
    assert "eldercare savings" not in combined
