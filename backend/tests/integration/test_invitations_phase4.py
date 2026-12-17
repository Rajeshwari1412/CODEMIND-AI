from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.security import hash_token
from app.models.entities import Invitation


@pytest.mark.asyncio
async def test_admin_invitation_lifecycle_and_rajeshwari_onboarding(client, db_session):
    # 1. Initial Admin Setup (Raju Perumalla)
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
    admin_headers = {"Authorization": f"Bearer {admin_resp.json()['access_token']}"}

    # Create workspace
    ws_resp = await client.post(
        "/api/workspaces",
        json={"name": "Core Engineering"},
        headers=admin_headers,
    )
    assert ws_resp.status_code == 201
    ws_id = ws_resp.json()["id"]

    # 2. Admin invites Rajeshwari Kotoju as developer (Team Member)
    inv_resp = await client.post(
        "/api/admin/invitations",
        json={
            "full_name": "Rajeshwari Kotoju",
            "email": "rajikotoju@gmail.com",
            "role": "developer",
            "workspace_id": ws_id,
        },
        headers=admin_headers,
    )
    assert inv_resp.status_code == 201, inv_resp.text
    inv_data = inv_resp.json()
    assert inv_data["email"] == "rajikotoju@gmail.com"
    assert inv_data["status"] == "pending"
    dev_url = inv_data.get("dev_invitation_url") or ""
    assert "token=" in dev_url
    raw_token = dev_url.split("token=")[-1]

    # Raw token is NOT stored in DB (only SHA-256 hash)
    inv_row = (
        await db_session.execute(select(Invitation).where(Invitation.email == "rajikotoju@gmail.com"))
    ).scalar_one()
    assert inv_row.token_hash == hash_token(raw_token)
    assert inv_row.token_hash != raw_token

    # 3. Validate token publicly
    val_resp = await client.get(f"/api/auth/invitations/validate?token={raw_token}")
    assert val_resp.status_code == 200
    assert val_resp.json()["email"] == "rajikotoju@gmail.com"
    assert val_resp.json()["full_name"] == "Rajeshwari Kotoju"

    # 4. Weak password rejected during acceptance
    weak_acc = await client.post(
        "/api/auth/invitations/accept",
        json={
            "token": raw_token,
            "password": "weak",
            "confirm_password": "weak",
        },
    )
    assert weak_acc.status_code in (400, 422)

    # 5. Rajeshwari accepts invitation and sets her own password
    acc_resp = await client.post(
        "/api/auth/invitations/accept",
        json={
            "token": raw_token,
            "password": "RajiPrivatePass!2026",
            "confirm_password": "RajiPrivatePass!2026",
        },
    )
    assert acc_resp.status_code == 201, acc_resp.text
    assert acc_resp.json()["user"]["is_verified"] is True
    assert acc_resp.json()["user"]["role"] == "developer"

    # Single-use: reusing the token fails
    reuse_resp = await client.post(
        "/api/auth/invitations/accept",
        json={
            "token": raw_token,
            "password": "RajiPrivatePass!2026",
            "confirm_password": "RajiPrivatePass!2026",
        },
    )
    assert reuse_resp.status_code == 400

    # 6. Rajeshwari logs in with her new credentials
    login_resp = await client.post(
        "/api/auth/login",
        json={"email": "rajikotoju@gmail.com", "password": "RajiPrivatePass!2026"},
    )
    assert login_resp.status_code == 200
    raji_headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Rajeshwari has access to her assigned workspace, but NOT admin invitations
    ws_list = await client.get("/api/workspaces", headers=raji_headers)
    assert ws_list.status_code == 200
    assert any(w["id"] == ws_id for w in ws_list.json())

    unauth_invite = await client.post(
        "/api/admin/invitations",
        json={"full_name": "Someone", "email": "someone@example.com", "role": "developer"},
        headers=raji_headers,
    )
    assert unauth_invite.status_code == 403


@pytest.mark.asyncio
async def test_invitation_resend_revoke_and_expiration(client, db_session):
    admin_resp = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    admin_headers = {"Authorization": f"Bearer {admin_resp.json()['access_token']}"}

    inv1 = await client.post(
        "/api/admin/invitations",
        json={"full_name": "Alex", "email": "alex@company.com", "role": "team_lead"},
        headers=admin_headers,
    )
    assert inv1.status_code == 201
    inv_id = inv1.json()["id"]
    old_token = inv1.json()["dev_invitation_url"].split("token=")[-1]

    # Resend generates a new token and invalidates the old one
    resent = await client.post(f"/api/admin/invitations/{inv_id}/resend", headers=admin_headers)
    assert resent.status_code == 200
    new_token = resent.json()["dev_invitation_url"].split("token=")[-1]
    assert new_token != old_token
    assert (await client.get(f"/api/auth/invitations/validate?token={old_token}")).status_code == 404
    assert (await client.get(f"/api/auth/invitations/validate?token={new_token}")).status_code == 200

    # Expired token fails
    row = (await db_session.execute(select(Invitation).where(Invitation.email == "alex@company.com"))).scalar_one()
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    await db_session.commit()
    assert (await client.get(f"/api/auth/invitations/validate?token={new_token}")).status_code == 400

    # Revoked token fails
    resent2 = await client.post(f"/api/admin/invitations/{inv_id}/resend", headers=admin_headers)
    tok3 = resent2.json()["dev_invitation_url"].split("token=")[-1]
    revoked = await client.post(f"/api/admin/invitations/{inv_id}/revoke", headers=admin_headers)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    assert (await client.get(f"/api/auth/invitations/validate?token={tok3}")).status_code == 400
