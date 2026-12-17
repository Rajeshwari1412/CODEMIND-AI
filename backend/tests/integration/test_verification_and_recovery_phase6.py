from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.rate_limit import limiter
from app.models.entities import EmailVerificationToken, PasswordResetToken, SystemSetting, User


@pytest.mark.asyncio
async def test_resend_verification_and_password_recovery_flow(client, db_session):
    limiter.reset()

    # Setup admin & enable public registration
    await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    setting = (
        await db_session.execute(
            select(SystemSetting).where(SystemSetting.key == "allow_public_registration")
        )
    ).scalar_one()
    setting.value = {"enabled": True}
    await db_session.commit()

    # Register developer -> unverified
    reg = await client.post(
        "/api/auth/register",
        json={
            "name": "Rajeshwari Kotoju",
            "email": "rajikotoju@gmail.com",
            "password": "RajiInitialPass!99",
            "confirm_password": "RajiInitialPass!99",
        },
    )
    assert reg.status_code == 201
    tok1 = reg.json()["dev_verification_url"].split("token=")[-1]

    # Resend verification rotates token and invalidates tok1
    resent = await client.post(
        "/api/auth/resend-verification",
        json={"email": "rajikotoju@gmail.com"},
    )
    assert resent.status_code == 200
    tok2 = resent.json()["dev_verification_url"].split("token=")[-1]
    assert tok2 != tok1
    assert (await client.post("/api/auth/verify-email", json={"token": tok1})).status_code == 400

    # Verify with tok2 succeeds
    assert (await client.post("/api/auth/verify-email", json={"token": tok2})).status_code == 200

    # Resend for nonexistent email returns generic message without leaking existence
    unknown_resend = await client.post(
        "/api/auth/resend-verification",
        json={"email": "doesnotexist@example.com"},
    )
    assert unknown_resend.status_code == 200
    assert "dev_verification_url" not in unknown_resend.json()

    # Forgot password for existing vs missing email returns identical generic message
    fp_missing = await client.post(
        "/api/auth/forgot-password",
        json={"email": "doesnotexist@example.com"},
    )
    fp_real = await client.post(
        "/api/auth/forgot-password",
        json={"email": "rajikotoju@gmail.com"},
    )
    assert fp_missing.status_code == 200
    assert fp_real.status_code == 200
    assert fp_missing.json()["message"] == fp_real.json()["message"]
    reset_tok = fp_real.json()["dev_reset_url"].split("token=")[-1]

    # Reset password completes and is single-use
    rp_ok = await client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_tok,
            "password": "RajiResetPass!2026",
            "confirm_password": "RajiResetPass!2026",
        },
    )
    assert rp_ok.status_code == 200
    rp_reuse = await client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_tok,
            "password": "RajiResetPass!2026",
            "confirm_password": "RajiResetPass!2026",
        },
    )
    assert rp_reuse.status_code == 400

    # Login with new password, update profile, change password
    client.cookies.clear()
    login_resp = await client.post(
        "/api/auth/login",
        json={"email": "rajikotoju@gmail.com", "password": "RajiResetPass!2026"},
    )
    assert login_resp.status_code == 200
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    prof = await client.patch(
        "/api/auth/profile",
        json={"name": "Rajeshwari K."},
        headers=headers,
    )
    assert prof.status_code == 200
    assert prof.json()["name"] == "Rajeshwari K."

    chg = await client.post(
        "/api/auth/change-password",
        json={
            "current_password": "RajiResetPass!2026",
            "new_password": "RajiUpdatedPass!2027",
            "confirm_password": "RajiUpdatedPass!2027",
        },
        headers=headers,
    )
    assert chg.status_code == 200

    # Old bearer token session is revoked after password change
    assert (await client.get("/api/auth/me", headers=headers)).status_code == 401


@pytest.mark.asyncio
async def test_expired_verification_and_reset_tokens_rejected(client, db_session):
    limiter.reset()
    await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    setting = (
        await db_session.execute(
            select(SystemSetting).where(SystemSetting.key == "allow_public_registration")
        )
    ).scalar_one()
    setting.value = {"enabled": True}
    await db_session.commit()

    reg = await client.post(
        "/api/auth/register",
        json={
            "name": "Dev User",
            "email": "devuser@company.com",
            "password": "StrongTestPass!99",
            "confirm_password": "StrongTestPass!99",
        },
    )
    vtok = reg.json()["dev_verification_url"].split("token=")[-1]
    u = (await db_session.execute(select(User).where(User.email == "devuser@company.com"))).scalar_one()
    vrow = (
        await db_session.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.user_id == u.id)
        )
    ).scalar_one()
    vrow.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    await db_session.commit()
    assert (await client.post("/api/auth/verify-email", json={"token": vtok})).status_code == 400

    fp = await client.post("/api/auth/forgot-password", json={"email": "devuser@company.com"})
    rtok = fp.json()["dev_reset_url"].split("token=")[-1]
    rrow = (
        await db_session.execute(select(PasswordResetToken).where(PasswordResetToken.user_id == u.id))
    ).scalar_one()
    rrow.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    await db_session.commit()
    assert (
        await client.post(
            "/api/auth/reset-password",
            json={
                "token": rtok,
                "password": "NewDevUserPass!99",
                "confirm_password": "NewDevUserPass!99",
            },
        )
    ).status_code == 400
