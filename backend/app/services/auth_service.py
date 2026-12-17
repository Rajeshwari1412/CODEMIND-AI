from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import Request, Response
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import create_access_token, generate_raw_token, hash_token
from app.models.entities import User, UserSession


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def create_user_session(
    db: AsyncSession,
    *,
    user: User,
    request: Optional[Request] = None,
    response: Optional[Response] = None,
) -> tuple[str, str, UserSession]:
    """Create a tracked server-side session, signed JWT, and optional HttpOnly + CSRF cookies."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jti = str(uuid.uuid4())
    csrf_token = generate_raw_token()

    ip_addr = request.client.host if request and request.client else None
    user_agent = (request.headers.get("user-agent") or "")[:255] if request else None

    session_row = UserSession(
        user_id=user.id,
        token_jti_hash=hash_token(jti),
        expires_at=expires_at,
        ip_address=ip_addr,
        user_agent=user_agent,
    )
    db.add(session_row)
    await db.flush()

    access_token = create_access_token(
        subject=str(user.id),
        extra_claims={"email": user.email, "role": user.role},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        jti=jti,
    )

    if response is not None:
        max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        response.set_cookie(
            key=settings.AUTH_COOKIE_NAME,
            value=access_token,
            max_age=max_age,
            httponly=True,
            samesite="lax",
            secure=settings.is_cookie_secure,
            path="/",
        )
        response.set_cookie(
            key=settings.CSRF_COOKIE_NAME,
            value=csrf_token,
            max_age=max_age,
            httponly=False,
            samesite="lax",
            secure=settings.is_cookie_secure,
            path="/",
        )

    return access_token, csrf_token, session_row


def clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(key=settings.AUTH_COOKIE_NAME, path="/")
    response.delete_cookie(key=settings.CSRF_COOKIE_NAME, path="/")


async def revoke_all_user_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    now = datetime.now(timezone.utc)
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )


def is_session_valid(session_row: Optional[UserSession]) -> bool:
    if session_row is None or session_row.revoked_at is not None:
        return False
    return _ensure_utc(session_row.expires_at) > datetime.now(timezone.utc)
