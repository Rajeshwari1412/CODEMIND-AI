from unittest.mock import AsyncMock

import pytest

from app.services.hindsight_service import HindsightOperationResult
from app.services.llm_service import LLMReviewResult


@pytest.mark.asyncio
async def test_e2e_memory_endpoints_and_analytics_intelligence(client, monkeypatch):
    reg = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "E2E Lead",
            "email": "e2e@codemind-test.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.ensure_bank",
        AsyncMock(return_value=HindsightOperationResult(success=True, status="success", reference="bank-e2e")),
    )
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.retain_experience",
        AsyncMock(return_value=HindsightOperationResult(success=True, status="success", reference="ret-e2e")),
    )
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.recall_memories",
        AsyncMock(
            return_value=HindsightOperationResult(
                success=True,
                status="success",
                reference="rec-e2e",
                items=[{"id": "1", "text": "Use parameterized SQL", "type": "experience", "tags": []}],
            )
        ),
    )
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.reflect_insights",
        AsyncMock(
            return_value=HindsightOperationResult(
                success=True,
                status="success",
                reference="ref-e2e",
                reflection_text="Team consistently enforces parameterized SQL and Pydantic validation.",
            )
        ),
    )
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.list_memories",
        AsyncMock(
            return_value=HindsightOperationResult(
                success=True,
                status="success",
                items=[{"id": "m1", "text": "Use parameterized SQL", "type": "experience", "tags": []}],
            )
        ),
    )
    monkeypatch.setattr(
        "app.services.llm_service.llm_service.generate_review",
        AsyncMock(
            return_value=LLMReviewResult(
                success=True,
                status="active",
                model_name="openai/gpt-oss-120b",
                summary="E2E static + memory review.",
                findings=[],
            )
        ),
    )

    ws = (await client.post("/api/workspaces", json={"name": "E2E Workspace"}, headers=headers)).json()
    repo = (
        await client.post(
            "/api/repositories",
            json={"workspace_id": ws["id"], "name": "e2e-repo", "language": "python"},
            headers=headers,
        )
    ).json()

    # Submit review (falls back to static analysis cleanly when LLM key not set)
    rev = await client.post(
        "/api/reviews",
        json={
            "repository_id": repo["id"],
            "code": "import os\ndef f(x):\n    return eval(x)\n",
            "file_name": "e2e_file.py",
            "submission_type": "snippet",
            "use_memory": True,
        },
        headers=headers,
    )
    assert rev.status_code == 201

    # Memory endpoints
    m_ret = await client.post(
        "/api/memory/retain",
        json={"workspace_id": ws["id"], "content": "Always validate inputs with Pydantic", "topic": "security"},
        headers=headers,
    )
    assert m_ret.status_code == 200 and m_ret.json()["success"] is True

    m_rec = await client.post(
        "/api/memory/recall",
        json={"workspace_id": ws["id"], "query": "SQL validation"},
        headers=headers,
    )
    assert m_rec.status_code == 200 and len(m_rec.json()["results"]) == 1

    m_ref = await client.post(
        "/api/memory/reflect",
        json={"workspace_id": ws["id"], "query": "Summarize team conventions"},
        headers=headers,
    )
    assert m_ref.status_code == 200 and "parameterized SQL" in m_ref.json()["reflection"]

    m_ins = await client.get(f"/api/memory/insights?workspace_id={ws['id']}", headers=headers)
    assert m_ins.status_code == 200

    m_list = await client.get(f"/api/memory/list?workspace_id={ws['id']}", headers=headers)
    assert m_list.status_code == 200 and len(m_list.json()["memories"]) == 1

    # Analytics & Intelligence endpoints
    for ep in [
        f"/api/analytics/overview?workspace_id={ws['id']}",
        f"/api/analytics/recurring-issues?workspace_id={ws['id']}",
        f"/api/analytics/review-trends?workspace_id={ws['id']}",
        f"/api/analytics/decision-graph?workspace_id={ws['id']}",
        f"/api/analytics/risk-radar?workspace_id={ws['id']}",
        f"/api/analytics/audit-logs?workspace_id={ws['id']}",
    ]:
        r = await client.get(ep, headers=headers)
        assert r.status_code == 200, f"{ep} failed: {r.text}"

    health = await client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["app"] == "CodeMind AI"
