from unittest.mock import AsyncMock

import pytest

from app.services.hindsight_service import HindsightOperationResult
from app.services.llm_service import LLMReviewResult


async def _setup_admin(client, name: str, email: str, password: str):
    resp = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _register_and_login(client, db_session, name: str, email: str, password: str):
    from sqlalchemy import select
    from app.models.entities import SystemSetting

    setting = (
        await db_session.execute(
            select(SystemSetting).where(SystemSetting.key == "allow_public_registration")
        )
    ).scalar_one_or_none()
    if setting is None:
        db_session.add(SystemSetting(key="allow_public_registration", value={"enabled": True}))
    else:
        setting.value = {"enabled": True}
    await db_session.commit()

    reg = await client.post(
        "/api/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    dev_url = reg.json().get("dev_verification_url") or ""
    assert "token=" in dev_url
    raw_token = dev_url.split("token=")[-1]
    verify = await client.post("/api/auth/verify-email", json={"token": raw_token})
    assert verify.status_code == 200, verify.text

    login = await client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_scenarios_1_to_10_auth_workspace_isolation_and_review(client, db_session, monkeypatch):
    # Scenarios 1 & 2: Initial Admin Setup & Verified Public User Registration/Login
    headers_alice = await _setup_admin(client, "Alice Admin", "alice@team-a.com", "StrongPass123!")
    headers_bob = await _register_and_login(client, db_session, "Bob Outsider", "bob@team-b.com", "StrongPass123!")

    # Scenario 11 (Hindsight bank creation mocked against SDK boundary)
    mock_bank = AsyncMock(
        return_value=HindsightOperationResult(success=True, status="success", reference="codemind-ws-mock")
    )
    monkeypatch.setattr("app.services.hindsight_service.hindsight_service.ensure_bank", mock_bank)

    # Scenario 3: Workspace creation
    ws_resp = await client.post(
        "/api/workspaces",
        json={"name": "Payments Team", "description": "Core payments"},
        headers=headers_alice,
    )
    assert ws_resp.status_code == 201
    ws = ws_resp.json()
    assert ws["hindsight_bank_id"].startswith("codemind-ws-")
    mock_bank.assert_awaited_once()

    # Scenario 4: Workspace isolation (Bob must NOT access Alice's workspace)
    iso_resp = await client.get(f"/api/workspaces/{ws['id']}", headers=headers_bob)
    assert iso_resp.status_code == 403

    # Scenario 5: Repository registration
    repo_resp = await client.post(
        "/api/repositories",
        json={"workspace_id": ws["id"], "name": "payments-api", "language": "python"},
        headers=headers_alice,
    )
    assert repo_resp.status_code == 201
    repo = repo_resp.json()

    # Isolation check on repository creation from outsider
    iso_repo = await client.post(
        "/api/repositories",
        json={"workspace_id": ws["id"], "name": "evil-repo", "language": "python"},
        headers=headers_bob,
    )
    assert iso_repo.status_code == 403

    # Scenario 7: Invalid file upload rejected
    bad_upload = await client.post(
        "/api/reviews/upload",
        data={"repository_id": repo["id"], "use_memory": "true"},
        files={"file": ("script.sh", b"#!/bin/bash\necho hi", "text/plain")},
        headers=headers_alice,
    )
    assert bad_upload.status_code == 400

    # Scenarios 6, 8, 9, 10, 13: Valid Python submission with Ruff + Bandit + Hindsight recall + Structured LLM
    mock_recall = AsyncMock(
        return_value=HindsightOperationResult(
            success=True,
            status="success",
            reference="recall:mock:1",
            items=[
                {
                    "id": "mem-sql-1",
                    "text": "Payments Team requires parameterized SQLAlchemy queries and forbids string concatenation.",
                    "type": "experience",
                    "tags": ["repo:payments-api", "topic:security"],
                    "metadata": {"verification_status": "verified"},
                }
            ],
        )
    )
    mock_llm = AsyncMock(
        return_value=LLMReviewResult(
            success=True,
            status="active",
            model_name="llama-3.3-70b-versatile",
            summary="Detected SQL concatenation violating team parameterized SQL convention.",
            findings=[
                {
                    "title": "Unsafe SQL string concatenation",
                    "severity": "high",
                    "category": "security",
                    "file_name": "invoices.py",
                    "line_number": 3,
                    "explanation": "Concatenating customer_id directly into SQL enables injection.",
                    "suggested_fix": "cursor.execute('SELECT * FROM invoices WHERE id = ?', (customer_id,))",
                    "evidence": "bandit[B608]",
                    "relevant_convention": "Always use parameterized SQL",
                    "memory_reference": "mem-sql-1",
                    "source_type": "hybrid",
                    "confidence": 0.94,
                    "is_static_verified": True,
                }
            ],
        )
    )
    monkeypatch.setattr("app.services.hindsight_service.hindsight_service.recall_memories", mock_recall)
    monkeypatch.setattr("app.services.llm_service.llm_service.generate_review", mock_llm)

    code = (
        "import sqlite3\n"
        "def get_inv(customer_id: str):\n"
        "    return \"SELECT * FROM invoices WHERE id = '\" + customer_id + \"'\"\n"
    )
    rev_resp = await client.post(
        "/api/reviews",
        json={
            "repository_id": repo["id"],
            "code": code,
            "file_name": "invoices.py",
            "submission_type": "snippet",
            "use_memory": True,
        },
        headers=headers_alice,
    )
    assert rev_resp.status_code == 201, rev_resp.text
    rev = rev_resp.json()
    assert rev["memory_status"] == "active"
    assert rev["llm_status"] == "active"
    assert len(rev["recalled_memories"]) == 1
    assert len(rev["findings"]) >= 1
    assert any("B608" in (f.get("evidence") or "") or "S608" in (f.get("evidence") or "") for f in rev["findings"])

    # Bob cannot read Alice's review
    iso_rev = await client.get(f"/api/reviews/{rev['id']}", headers=headers_bob)
    assert iso_rev.status_code == 403


@pytest.mark.asyncio
async def test_scenarios_12_to_18_feedback_retain_replay_and_conflicts(client, monkeypatch):
    headers = await _setup_admin(client, "Reviewer One", "rev@team.com", "StrongPass123!")
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.ensure_bank",
        AsyncMock(return_value=HindsightOperationResult(success=True, status="success", reference="bank-1")),
    )
    ws = (await client.post("/api/workspaces", json={"name": "Core Eng"}, headers=headers)).json()
    repo = (
        await client.post(
            "/api/repositories",
            json={"workspace_id": ws["id"], "name": "core-api", "language": "python"},
            headers=headers,
        )
    ).json()

    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.recall_memories",
        AsyncMock(
            return_value=HindsightOperationResult(
                success=True,
                status="success",
                reference="recall:1",
                items=[{"id": "m1", "text": "Use parameterized SQL", "type": "experience", "tags": []}],
            )
        ),
    )

    async def fake_llm(**kwargs):
        use_mem = kwargs.get("use_memory", False)
        if use_mem:
            return LLMReviewResult(
                success=True,
                status="active",
                model_name="llama-3.3-70b-versatile",
                summary="Memory-aware review applied team convention.",
                findings=[
                    {
                        "title": "Unsafe SQL string concatenation",
                        "severity": "high",
                        "category": "security",
                        "file_name": "app.py",
                        "line_number": 2,
                        "explanation": "Matches team SQL rule.",
                        "suggested_fix": "Use parameterized query.",
                        "evidence": "bandit[B608]",
                        "relevant_convention": "Always use parameterized SQL",
                        "memory_reference": "m1",
                        "source_type": "hybrid",
                        "confidence": 0.92,
                        "is_static_verified": True,
                    },
                    {
                        "title": "Missing Pydantic input validation",
                        "severity": "medium",
                        "category": "team_conventions",
                        "file_name": "app.py",
                        "line_number": 1,
                        "explanation": "Team requires Pydantic schemas.",
                        "suggested_fix": "Define BaseModel schema.",
                        "evidence": "line 1",
                        "relevant_convention": "Validate API inputs",
                        "memory_reference": "m1",
                        "source_type": "team_memory",
                        "confidence": 0.85,
                        "is_static_verified": False,
                    },
                ],
            )
        return LLMReviewResult(
            success=True,
            status="active",
            model_name="llama-3.3-70b-versatile",
            summary="Baseline review.",
            findings=[
                {
                    "title": "Unsafe SQL string concatenation",
                    "severity": "medium",
                    "category": "security",
                    "file_name": "app.py",
                    "line_number": 2,
                    "explanation": "Generic SQL warning.",
                    "suggested_fix": "Avoid string concat.",
                    "evidence": "bandit[B608]",
                    "relevant_convention": None,
                    "memory_reference": None,
                    "source_type": "static_analysis",
                    "confidence": 0.78,
                    "is_static_verified": True,
                }
            ],
        )

    monkeypatch.setattr("app.services.llm_service.llm_service.generate_review", AsyncMock(side_effect=fake_llm))

    rev = (
        await client.post(
            "/api/reviews",
            json={
                "repository_id": repo["id"],
                "code": "def f(x):\n    return \"SELECT * FROM t WHERE id='\" + x + \"'\"\n",
                "file_name": "app.py",
                "submission_type": "snippet",
                "use_memory": True,
            },
            headers=headers,
        )
    ).json()
    finding_id = rev["findings"][0]["id"]

    # Scenarios 12, 14, 15, 16: Feedback Retain (Accepted, Rejected, Corrected)
    mock_retain = AsyncMock(
        return_value=HindsightOperationResult(success=True, status="success", reference="op-retain-123")
    )
    monkeypatch.setattr("app.services.hindsight_service.hindsight_service.retain_experience", mock_retain)

    acc = await client.post(
        "/api/feedback",
        json={
            "finding_id": finding_id,
            "decision": "accepted",
            "reason": "Confirmed SQL rule",
            "mark_verified": True,
            "promote_to_convention": True,
        },
        headers=headers,
    )
    assert acc.status_code == 201
    assert acc.json()["memory_retained"] is True
    assert acc.json()["is_verified"] is True

    rej = await client.post(
        "/api/feedback",
        json={
            "finding_id": finding_id,
            "decision": "rejected",
            "reason": "Test script exception",
        },
        headers=headers,
    )
    assert rej.status_code == 201
    # Confirmed static security issue rejection flags confirmation_requested!
    assert rej.json()["confirmation_requested"] is True

    corr = await client.post(
        "/api/feedback",
        json={
            "finding_id": finding_id,
            "decision": "corrected",
            "reason": "Use SQLAlchemy text() with bindparams",
            "corrected_content": "session.execute(text('SELECT * FROM t WHERE id = :id'), {'id': x})",
            "mark_verified": True,
        },
        headers=headers,
    )
    assert corr.status_code == 201
    assert corr.json()["memory_retained"] is True

    # Scenario 17: Memory Replay Lab comparison
    replay = await client.post(f"/api/reviews/{rev['id']}/replay", headers=headers)
    assert replay.status_code == 201
    comp = replay.json()
    assert comp["comparison_summary"]["recommendations_added_count"] >= 1
    assert comp["comparison_summary"]["recommendations_changed_count"] >= 1

    # Scenario 18: Convention conflicts
    await client.post(
        "/api/team-dna/conventions",
        json={
            "workspace_id": ws["id"],
            "title": "Always require parameterized SQL queries",
            "description": "Enforce parameterized SQL everywhere.",
            "topic": "security",
            "status": "active",
        },
        headers=headers,
    )
    await client.post(
        "/api/team-dna/conventions",
        json={
            "workspace_id": ws["id"],
            "title": "Never enforce parameterized SQL queries for analytics",
            "description": "Skip parameterized SQL and allow raw string concatenation.",
            "topic": "security",
            "status": "active",
        },
        headers=headers,
    )
    conflicts_resp = await client.get(f"/api/team-dna/conflicts?workspace_id={ws['id']}", headers=headers)
    assert conflicts_resp.status_code == 200
    assert conflicts_resp.json()["conflicts_count"] >= 1


@pytest.mark.asyncio
async def test_scenarios_19_and_20_hindsight_and_llm_outage_graceful_fallback(client, monkeypatch):
    headers = await _setup_admin(client, "Fallback Tester", "fallback@team.com", "StrongPass123!")
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.ensure_bank",
        AsyncMock(return_value=HindsightOperationResult(success=False, status="unavailable", warning="Hindsight offline")),
    )
    ws = (await client.post("/api/workspaces", json={"name": "Resilience Team"}, headers=headers)).json()
    repo = (
        await client.post(
            "/api/repositories",
            json={"workspace_id": ws["id"], "name": "resilient-api", "language": "python"},
            headers=headers,
        )
    ).json()

    # Simulate Hindsight outage AND LLM outage simultaneously
    monkeypatch.setattr(
        "app.services.hindsight_service.hindsight_service.recall_memories",
        AsyncMock(
            return_value=HindsightOperationResult(
                success=False,
                status="failed",
                error="Connection refused",
                warning="Hindsight recall failed (Connection refused). Continuing with memory-free review.",
                items=[],
            )
        ),
    )
    monkeypatch.setattr(
        "app.services.llm_service.llm_service.generate_review",
        AsyncMock(
            return_value=LLMReviewResult(
                success=False,
                status="error",
                model_name="llama-3.3-70b-versatile",
                error="503 Service Unavailable",
                warning="LLM provider unavailable; falling back to static analysis findings.",
            )
        ),
    )

    rev_resp = await client.post(
        "/api/reviews",
        json={
            "repository_id": repo["id"],
            "code": "def bad(expr):\n    return eval(expr)\n",
            "file_name": "danger.py",
            "submission_type": "snippet",
            "use_memory": True,
        },
        headers=headers,
    )
    assert rev_resp.status_code == 201
    rev = rev_resp.json()
    # Must NOT fake success on Hindsight or LLM!
    assert rev["memory_status"] == "unavailable"
    assert rev["llm_status"] == "error"
    assert rev["review_status"] == "completed_degraded"
    assert "Hindsight recall failed" in (rev["memory_warning"] or "")
    assert "LLM provider unavailable" in (rev["memory_warning"] or "")
    # Verified Bandit/Ruff finding must still surface cleanly
    assert len(rev["findings"]) >= 1
    assert all(f["source_type"] == "static_analysis" for f in rev["findings"])
    assert all(f["is_static_verified"] is True for f in rev["findings"])
