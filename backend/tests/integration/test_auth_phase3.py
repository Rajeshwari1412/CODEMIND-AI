import pytest
from sqlalchemy import select

from app.core.rate_limit import limiter
from app.models.entities import SystemSetting


@pytest.mark.asyncio
async def test_initial_admin_setup_lock_and_public_registration_flow(client, db_session):
    limiter.reset()

    # 1. Before setup: admin_exists=False, allow_public_registration=False
    st0 = await client.get("/api/auth/setup-status")
    assert st0.status_code == 200
    assert st0.json()["admin_exists"] is False
    assert st0.json()["allow_public_registration"] is False

    # 2. Weak password rejected on setup
    weak = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "short",
            "confirm_password": "short",
        },
    )
    assert weak.status_code in (400, 422)

    # 3. Initial Admin Setup succeeds for Raju Perumalla & sets HttpOnly + CSRF cookies
    setup_resp = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Raju Perumalla",
            "email": "raju@codemind.dev",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    assert setup_resp.status_code == 201, setup_resp.text
    assert setup_resp.json()["user"]["role"] == "admin"
    assert setup_resp.json()["user"]["is_verified"] is True
    assert "codemind_session" in setup_resp.cookies
    assert "codemind_csrf" in setup_resp.cookies

    # 4. Second admin setup attempt is strictly blocked
    second_setup = await client.post(
        "/api/auth/setup-admin",
        json={
            "name": "Attacker",
            "email": "attacker@evil.com",
            "password": "AdminSecurePass!99",
            "confirm_password": "AdminSecurePass!99",
        },
    )
    assert second_setup.status_code == 403

    # 5. Public registration fails while disabled
    blocked_reg = await client.post(
        "/api/auth/register",
        json={
            "name": "New Dev",
            "email": "newdev@company.com",
            "password": "DevSecurePass!99",
            "confirm_password": "DevSecurePass!99",
        },
    )
    assert blocked_reg.status_code == 403

    # 6. Enable public registration -> register requires email verification & never grants admin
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
            "name": "New Dev",
            "email": "newdev@company.com",
            "password": "DevSecurePass!99",
            "confirm_password": "DevSecurePass!99",
        },
    )
    assert reg.status_code == 201, reg.text
    dev_url = reg.json().get("dev_verification_url") or ""
    assert "token=" in dev_url

    # Duplicate email rejected
    dup = await client.post(
        "/api/auth/register",
        json={
            "name": "New Dev",
            "email": "newdev@company.com",
            "password": "DevSecurePass!99",
            "confirm_password": "DevSecurePass!99",
        },
    )
    assert dup.status_code == 409

    # Login blocked before verification
    unverified_login = await client.post(
        "/api/auth/login",
        json={"email": "newdev@company.com", "password": "DevSecurePass!99"},
    )
    assert unverified_login.status_code == 403

    # Verify email once -> succeeds; second reuse fails (single-use)
    raw_token = dev_url.split("token=")[-1]
    verify_ok = await client.post("/api/auth/verify-email", json={"token": raw_token})
    assert verify_ok.status_code == 200
    verify_reuse = await client.post("/api/auth/verify-email", json={"token": raw_token})
    assert verify_reuse.status_code == 400

    # Login now succeeds and sets non-admin role 'developer'
    client.cookies.clear()
    login_ok = await client.post(
        "/api/auth/login",
        json={"email": "newdev@company.com", "password": "DevSecurePass!99"},
    )
    assert login_ok.status_code == 200
    assert login_ok.json()["user"]["role"] == "developer"

    # Cookie-based CSRF check: mutating POST /api/auth/logout without X-CSRF-Token fails (403)
    csrf_fail = await client.post("/api/auth/logout")
    assert csrf_fail.status_code == 403
    csrf_val = client.cookies.get("codemind_csrf")
    csrf_ok = await client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_val})
    assert csrf_ok.status_code == 200

    # After logout, session is revoked server-side
    after_logout = await client.get("/api/auth/me")
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_login_generic_errors_and_rate_limiting(client):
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

    # Wrong password vs nonexistent email must return identical generic message
    bad_existing = await client.post(
        "/api/auth/login",
        json={"email": "raju@codemind.dev", "password": "WrongPassword1!"},
    )
    bad_missing = await client.post(
        "/api/auth/login",
        json={"email": "nobody@codemind.dev", "password": "WrongPassword1!"},
    )
    assert bad_existing.status_code == 401
    assert bad_missing.status_code == 401
    assert bad_existing.json()["detail"] == bad_missing.json()["detail"]

    # Rate limit triggers (5/minute) after repeated login calls
    statuses = [bad_existing.status_code, bad_missing.status_code]
    for _ in range(5):
        r = await client.post(
            "/api/auth/login",
            json={"email": "nobody@codemind.dev", "password": "WrongPassword1!"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses
