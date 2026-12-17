from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.services.hindsight_service import HindsightOperationResult
from app.services.llm_service import LLMReviewResult

SAMPLE_DIR = Path(__file__).resolve().parents[3] / "sample_data"


async def _setup_workspace_and_repo(client, monkeypatch):
    reg = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Pipeline Reviewer",
            "email": "pipeline@payments-org.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.ensure_bank",
        AsyncMock(
            return_value=HindsightOperationResult(
                success=True, status="success", reference="codemind-ws-pipeline"
            )
        ),
    )
    ws_resp = await client.post(
        "/api/workspaces",
        json={"name": "Payments Pipeline Team"},
        headers=headers,
    )
    assert ws_resp.status_code == 201
    ws = ws_resp.json()

    repo_resp = await client.post(
        "/api/repositories",
        json={"workspace_id": ws["id"], "name": "payments-api", "language": "python"},
        headers=headers,
    )
    assert repo_resp.status_code == 201
    repo = repo_resp.json()
    return headers, ws, repo


@pytest.mark.asyncio
async def test_realistic_upload_recall_structured_results_and_feedback_loop(client, monkeypatch):
    headers, ws, repo = await _setup_workspace_and_repo(client, monkeypatch)

    retained_memories = []

    async def fake_retain(**kwargs):
        retained_memories.append(
            {
                "id": f"hs-mem-{len(retained_memories) + 1}",
                "text": kwargs["content"],
                "type": "experience",
                "tags": [f"repo:{kwargs['repository_name']}", f"topic:{kwargs['topic']}"],
                "metadata": {"verification_status": kwargs["verification_status"]},
            }
        )
        return HindsightOperationResult(
            success=True,
            status="success",
            reference=f"op-ret-{len(retained_memories)}",
        )

    async def fake_recall(**kwargs):
        return HindsightOperationResult(
            success=True,
            status="success",
            reference=f"recall:{len(retained_memories)}",
            items=list(retained_memories),
        )

    async def fake_llm(**kwargs):
        memories = kwargs.get("recalled_memories") or []
        static_findings = kwargs.get("static_findings") or []
        findings = []
        for sf in static_findings:
            findings.append(
                {
                    "title": sf["title"],
                    "severity": sf["severity"],
                    "category": sf["category"],
                    "file_name": sf["file_name"],
                    "line_number": sf["line_number"],
                    "explanation": f"Verified issue on line {sf['line_number']}: {sf['message']}",
                    "suggested_fix": "Use parameterized SQL or Pydantic validation per team standards.",
                    "evidence": sf["evidence"],
                    "relevant_convention": "Always use parameterized SQL" if memories else None,
                    "memory_reference": memories[0]["text"][:120] if memories else None,
                    "source_type": "hybrid" if memories else "static_analysis",
                    "confidence": 0.91,
                    "is_static_verified": True,
                }
            )
        return LLMReviewResult(
            success=True,
            status="active",
            model_name="llama-3.3-70b-versatile",
            summary=f"Evaluated {kwargs['file_name']} with {len(memories)} recalled memory item(s).",
            findings=findings,
        )

    monkeypatch.setattr("app.services.hindsight_service.hindsight_service.retain_experience", fake_retain)
    monkeypatch.setattr("app.services.hindsight_service.hindsight_service.recall_memories", fake_recall)
    monkeypatch.setattr("app.services.llm_service.llm_service.generate_review", fake_llm)

    # 1. Code Upload (.py) using realistic sample_data/payments_sql_concat.py
    sql_bytes = (SAMPLE_DIR / "payments_sql_concat.py").read_bytes()
    upload_resp = await client.post(
        "/api/reviews/upload",
        data={"repository_id": repo["id"], "use_memory": "true", "commit_hash": "c1a2b3c"},
        files={"file": ("payments_sql_concat.py", sql_bytes, "text/x-python")},
        headers=headers,
    )
    assert upload_resp.status_code == 201, upload_resp.text
    rev1 = upload_resp.json()
    assert rev1["submission_type"] == "upload"
    assert rev1["commit_hash"] == "c1a2b3c"
    assert rev1["static_analysis_raw"]["bandit_raw_count"] >= 1
    assert any("B608" in (f.get("evidence") or "") for f in rev1["findings"])
    assert rev1["findings"][0]["confidence_note"] == "Estimated confidence score (not a validated probability)"

    # 2. Feedback Retention: Accept & Promote SQL finding -> stored in retained_memories
    sql_finding_id = rev1["findings"][0]["id"]
    fb_resp = await client.post(
        "/api/feedback",
        json={
            "finding_id": sql_finding_id,
            "decision": "accepted",
            "reason": "Payments API must always use parameterized SQLAlchemy queries.",
            "mark_verified": True,
            "promote_to_convention": True,
        },
        headers=headers,
    )
    assert fb_resp.status_code == 201, fb_resp.text
    assert fb_resp.json()["memory_retained"] is True
    assert len(retained_memories) >= 1

    # 3. Git Diff Submission with line offset (@@ -20,2 +20,5 @@) introducing urlopen & secret
    git_diff = """diff --git a/services/settlement_sync.py b/services/settlement_sync.py
--- a/services/settlement_sync.py
+++ b/services/settlement_sync.py
@@ -20,2 +20,6 @@
+import urllib.request
+WEBHOOK_TOKEN = "whsec_hardcoded_diff_token_9988"
 def sync_batch(url: str):
+    resp = urllib.request.urlopen(url)
+    return resp.read()
"""
    diff_resp = await client.post(
        "/api/reviews",
        json={
            "repository_id": repo["id"],
            "code": git_diff,
            "file_name": "fallback.py",
            "submission_type": "diff",
            "use_memory": True,
        },
        headers=headers,
    )
    assert diff_resp.status_code == 201, diff_resp.text
    rev2 = diff_resp.json()
    assert rev2["file_name"] == "services/settlement_sync.py"
    assert rev2["submission_type"] == "diff"
    # Changed lines mapped from hunk +20: lines 20, 21, 23, 24
    assert rev2["static_analysis_raw"]["changed_lines"] == [20, 21, 23, 24]
    # Hindsight recall ran and returned the retained memory from rev1
    assert len(rev2["recalled_memories"]) >= 1
    assert any(f["memory_reference"] is not None for f in rev2["findings"])
    # Bandit/Ruff detected hardcoded secret (line 21) and urlopen (line 23) at target file lines!
    finding_lines = {f["line_number"] for f in rev2["findings"]}
    assert 21 in finding_lines or 23 in finding_lines

    # 4. Verify structured findings endpoint & corrected feedback retention
    findings_resp = await client.get(f"/api/reviews/{rev2['id']}/findings", headers=headers)
    assert findings_resp.status_code == 200
    f_list = findings_resp.json()
    corr_resp = await client.post(
        "/api/feedback",
        json={
            "finding_id": f_list[0]["id"],
            "decision": "corrected",
            "reason": "Use httpx.AsyncClient with explicit timeout=10.0 and env secret.",
            "corrected_content": "async with httpx.AsyncClient(timeout=10.0) as client: ...",
            "mark_verified": True,
        },
        headers=headers,
    )
    assert corr_resp.status_code == 201
    assert corr_resp.json()["memory_retained"] is True
    assert len(retained_memories) >= 2

    # 5. Clean Python file submission (payments_clean_service.py) -> zero Bandit/Ruff security findings
    clean_code = (SAMPLE_DIR / "payments_clean_service.py").read_text(encoding="utf-8")
    clean_resp = await client.post(
        "/api/reviews",
        json={
            "repository_id": repo["id"],
            "code": clean_code,
            "file_name": "payments_clean_service.py",
            "submission_type": "snippet",
            "use_memory": True,
        },
        headers=headers,
    )
    assert clean_resp.status_code == 201
    clean_rev = clean_resp.json()
    assert clean_rev["static_analysis_raw"]["bandit_raw_count"] == 0
    assert clean_rev["static_analysis_raw"]["ruff_raw_count"] == 0
