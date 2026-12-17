import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.rate_limit import limiter
from app.models.entities import User, UserSession, WorkspaceMember


async def _invite_and_accept(
    client: AsyncClient,
    admin_headers: dict,
    *,
    full_name: str,
    email: str,
    role: str,
    workspace_id: str,
    password: str,
) -> tuple[dict, str]:
    """Invite a user with a given role, accept the invite, and return (auth_headers, user_id)."""
    inv_resp = await client.post(
        "/api/admin/invitations",
        json={
            "full_name": full_name,
            "email": email,
            "role": role,
            "workspace_id": workspace_id,
        },
        headers=admin_headers,
    )
    assert inv_resp.status_code == 201, inv_resp.text
    raw_token = (inv_resp.json().get("dev_invitation_url") or "").split("token=")[-1]
    assert raw_token

    acc_resp = await client.post(
        "/api/auth/invitations/accept",
        json={
            "token": raw_token,
            "password": password,
            "confirm_password": password,
        },
    )
    assert acc_resp.status_code == 201, acc_resp.text
    user_id = acc_resp.json()["user"]["id"]

    login_resp = await client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, user_id


@pytest.mark.asyncio
async def test_rbac_enforcement_across_four_roles(client: AsyncClient):
    limiter.reset()

    # 1. Setup Admin
    admin_resp = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    assert admin_resp.status_code == 201, admin_resp.text
    admin_headers = {"Authorization": f"Bearer {admin_resp.json()['access_token']}"}

    ws_resp = await client.post(
        "/api/workspaces",
        json={"name": "RBAC Workspace"},
        headers=admin_headers,
    )
    assert ws_resp.status_code == 201, ws_resp.text
    ws_id = ws_resp.json()["id"]

    # Create a repo as Admin so downstream review/replay checks have a valid repository
    repo_resp = await client.post(
        "/api/repositories",
        json={
            "workspace_id": ws_id,
            "name": "payments-core",
            "full_name": "org/payments-core",
            "default_branch": "main",
        },
        headers=admin_headers,
    )
    assert repo_resp.status_code == 201, repo_resp.text
    repo_id = repo_resp.json()["id"]

    # Onboard Team Lead, Developer, Viewer
    lead_headers, _ = await _invite_and_accept(
        client,
        admin_headers,
        full_name="Lead Engineer",
        email="lead@codemind.dev",
        role="team_lead",
        workspace_id=ws_id,
        password="BlueOceanTiger!99",
    )
    dev_headers, _ = await _invite_and_accept(
        client,
        admin_headers,
        full_name="Dev Engineer",
        email="dev@codemind.dev",
        role="developer",
        workspace_id=ws_id,
        password="GreenMountainWolf!99",
    )
    viewer_headers, _ = await _invite_and_accept(
        client,
        admin_headers,
        full_name="Viewer Member",
        email="viewer@codemind.dev",
        role="viewer",
        workspace_id=ws_id,
        password="SilverRiverHawk!99",
    )

    # Developer submits a code review (allowed)
    dev_review_resp = await client.post(
        "/api/reviews",
        json={
            "repository_id": repo_id,
            "file_name": "payments.py",
            "code": "def pay(amount):\n    try:\n        return eval(amount)\n    except:\n        return None\n",
        },
        headers=dev_headers,
    )
    assert dev_review_resp.status_code == 201, dev_review_resp.text
    review_payload = dev_review_resp.json()
    review_id = review_payload["id"]
    finding_id = review_payload["findings"][0]["id"]

    # --- VIEWER checks: read allowed, mutations/admin/audit blocked (403) ---
    assert (await client.get(f"/api/analytics/overview?workspace_id={ws_id}", headers=viewer_headers)).status_code == 200
    assert (await client.get(f"/api/team-dna?workspace_id={ws_id}", headers=viewer_headers)).status_code == 200

    assert (
        await client.post(
            "/api/reviews",
            json={
                "repository_id": repo_id,
                "file_name": "blocked.py",
                "code": "x = 1\n",
            },
            headers=viewer_headers,
        )
    ).status_code == 403

    assert (
        await client.post(
            f"/api/reviews/{review_id}/replay",
            headers=viewer_headers,
        )
    ).status_code == 403

    assert (
        await client.post(
            "/api/feedback",
            json={
                "finding_id": finding_id,
                "decision": "accepted",
                "reason": "Viewer should be blocked",
            },
            headers=viewer_headers,
        )
    ).status_code == 403

    assert (
        await client.post(
            "/api/repositories",
            json={"workspace_id": ws_id, "name": "blocked-repo"},
            headers=viewer_headers,
        )
    ).status_code == 403

    assert (
        await client.post(
            "/api/team-dna/conventions",
            json={
                "workspace_id": ws_id,
                "title": "Blocked convention",
                "description": "Should fail for viewer",
                "topic": "security",
            },
            headers=viewer_headers,
        )
    ).status_code == 403

    assert (await client.get(f"/api/analytics/audit-logs?workspace_id={ws_id}", headers=viewer_headers)).status_code == 403
    assert (await client.get("/api/admin/users", headers=viewer_headers)).status_code == 403

    # --- DEVELOPER checks: replay & feedback allowed, project/team-dna manage, audit-logs & admin blocked ---
    assert (await client.post(f"/api/reviews/{review_id}/replay", headers=dev_headers)).status_code == 201
    assert (
        await client.post(
            "/api/feedback",
            json={
                "finding_id": finding_id,
                "decision": "accepted",
                "reason": "Developer feedback allowed",
            },
            headers=dev_headers,
        )
    ).status_code == 201
    assert (await client.get(f"/api/team-dna?workspace_id={ws_id}", headers=dev_headers)).status_code == 200
    assert (await client.get(f"/api/memory/events?workspace_id={ws_id}", headers=dev_headers)).status_code == 200

    # Developer blocked from projects:manage, team_dna:manage, team_activity:read, and /api/admin/*
    assert (
        await client.post(
            "/api/repositories",
            json={"workspace_id": ws_id, "name": "dev-blocked-repo"},
            headers=dev_headers,
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/team-dna/conventions",
            json={
                "workspace_id": ws_id,
                "title": "Dev blocked convention",
                "description": "Should fail for developer",
                "topic": "architecture",
            },
            headers=dev_headers,
        )
    ).status_code == 403
    assert (await client.get(f"/api/analytics/audit-logs?workspace_id={ws_id}", headers=dev_headers)).status_code == 403
    assert (await client.get("/api/admin/users", headers=dev_headers)).status_code == 403

    # --- TEAM LEAD checks: manage projects, Team DNA, feedback verify, audit-logs allowed; /api/admin/* blocked ---
    lead_repo = await client.post(
        "/api/repositories",
        json={"workspace_id": ws_id, "name": "lead-managed-repo"},
        headers=lead_headers,
    )
    assert lead_repo.status_code == 201, lead_repo.text

    lead_conv = await client.post(
        "/api/team-dna/conventions",
        json={
            "workspace_id": ws_id,
            "title": "Validate currency precision",
            "description": "Always use Decimal for monetary calculations.",
            "topic": "correctness",
        },
        headers=lead_headers,
    )
    assert lead_conv.status_code == 201, lead_conv.text

    lead_verify = await client.post(
        "/api/feedback",
        json={
            "finding_id": finding_id,
            "decision": "accepted",
            "mark_verified": True,
            "reason": "Team Lead verified feedback",
        },
        headers=lead_headers,
    )
    assert lead_verify.status_code == 201, lead_verify.text
    assert lead_verify.json()["is_verified"] is True

    assert (await client.get(f"/api/analytics/audit-logs?workspace_id={ws_id}", headers=lead_headers)).status_code == 200
    assert (await client.get("/api/admin/users", headers=lead_headers)).status_code == 403
    assert (await client.get("/api/admin/settings/registration", headers=lead_headers)).status_code == 403


@pytest.mark.asyncio
async def test_admin_user_management_lifecycle_and_settings(client: AsyncClient, db_session):
    limiter.reset()

    # 1. Setup Admin
    admin_resp = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    assert admin_resp.status_code == 201
    admin_id = admin_resp.json()["user"]["id"]
    admin_headers = {"Authorization": f"Bearer {admin_resp.json()['access_token']}"}

    ws_resp = await client.post(
        "/api/workspaces",
        json={"name": "Governance Workspace"},
        headers=admin_headers,
    )
    assert ws_resp.status_code == 201
    ws_id = ws_resp.json()["id"]

    # 2. Invite & accept two users for search/filter/pagination
    _, dev_id = await _invite_and_accept(
        client,
        admin_headers,
        full_name="Rajeshwari Kotoju",
        email="rajikotoju@gmail.com",
        role="developer",
        workspace_id=ws_id,
        password="GoldenSunEagle!99",
    )
    await _invite_and_accept(
        client,
        admin_headers,
        full_name="Alex Viewer",
        email="alex@codemind.dev",
        role="viewer",
        workspace_id=ws_id,
        password="CrimsonStarLion!99",
    )

    # Search, filter & pagination
    page1 = await client.get("/api/admin/users?page=1&page_size=2", headers=admin_headers)
    assert page1.status_code == 200
    assert page1.json()["total"] == 3
    assert page1.json()["total_pages"] == 2
    assert len(page1.json()["items"]) == 2

    filtered = await client.get("/api/admin/users?search=raji&role=developer", headers=admin_headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["email"] == "rajikotoju@gmail.com"

    # 3. Role update + workspace member sync
    promote_resp = await client.patch(
        f"/api/admin/users/{dev_id}",
        json={"name": "Rajeshwari K.", "role": "team_lead", "workspace_id": ws_id},
        headers=admin_headers,
    )
    assert promote_resp.status_code == 200, promote_resp.text
    assert promote_resp.json()["role"] == "team_lead"
    assert promote_resp.json()["name"] == "Rajeshwari K."

    ws_member = (
        await db_session.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == uuid.UUID(ws_id),
                WorkspaceMember.user_id == uuid.UUID(dev_id),
            )
        )
    ).scalar_one()
    assert ws_member.role == "team_lead"

    # 4. Self-deactivation & last-admin demotion guards (400)
    self_deact = await client.patch(
        f"/api/admin/users/{admin_id}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert self_deact.status_code == 400

    last_admin_demote = await client.patch(
        f"/api/admin/users/{admin_id}",
        json={"role": "developer"},
        headers=admin_headers,
    )
    assert last_admin_demote.status_code == 400

    # 5. User logs in via cookie session, then Admin deactivates -> session immediately revoked
    login_resp = await client.post(
        "/api/auth/login",
        json={"email": "rajikotoju@gmail.com", "password": "GoldenSunEagle!99"},
    )
    assert login_resp.status_code == 200
    session_cookie = login_resp.cookies.get("codemind_session")
    assert session_cookie

    me_before = await client.get("/api/auth/me", cookies={"codemind_session": session_cookie})
    assert me_before.status_code == 200

    deact_resp = await client.patch(
        f"/api/admin/users/{dev_id}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False

    # Existing session revoked and login blocked
    me_after = await client.get("/api/auth/me", cookies={"codemind_session": session_cookie})
    assert me_after.status_code in (401, 403)

    login_after = await client.post(
        "/api/auth/login",
        json={"email": "rajikotoju@gmail.com", "password": "GoldenSunEagle!99"},
    )
    assert login_after.status_code == 401

    # Sessions marked revoked in DB
    db_session.expire_all()
    sessions = (
        await db_session.execute(select(UserSession).where(UserSession.user_id == uuid.UUID(dev_id)))
    ).scalars().all()
    assert sessions and all(s.revoked_at is not None for s in sessions)

    # 6. User activity endpoint returns audit logs and sessions
    activity_resp = await client.get(f"/api/admin/users/{dev_id}/activity", headers=admin_headers)
    assert activity_resp.status_code == 200, activity_resp.text
    act_data = activity_resp.json()
    assert act_data["user"]["id"] == dev_id
    assert len(act_data["sessions"]) >= 1
    assert any(log["action"].startswith("admin.user") for log in act_data["audit_logs"])

    # 7. Registration settings toggle
    get_reg = await client.get("/api/admin/settings/registration", headers=admin_headers)
    assert get_reg.status_code == 200
    initial_flag = get_reg.json()["allow_public_registration"]

    patch_reg = await client.patch(
        "/api/admin/settings/registration",
        json={"allow_public_registration": not initial_flag},
        headers=admin_headers,
    )
    assert patch_reg.status_code == 200
    assert patch_reg.json()["allow_public_registration"] is (not initial_flag)

    status_after = await client.get("/api/auth/setup-status")
    assert status_after.status_code == 200
    assert status_after.json()["allow_public_registration"] is (not initial_flag)
