import hmac
from typing import Optional, Tuple
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decode_access_token, hash_token
from app.db.session import get_db
from app.models.entities import Repository, User, UserSession, Workspace, WorkspaceMember
from app.services.auth_service import is_session_valid
from app.services.rbac_service import effective_permissions, normalize_role, role_has_permission

bearer_scheme = HTTPBearer(auto_error=False)
SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS"}


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    settings = get_settings()
    raw_token: Optional[str] = None
    via_cookie = False

    if credentials is not None and credentials.credentials:
        raw_token = credentials.credentials
    else:
        cookie_token = request.cookies.get(settings.AUTH_COOKIE_NAME)
        if cookie_token:
            raw_token = cookie_token
            via_cookie = True

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing",
        )

    if via_cookie and request.method.upper() not in SAFE_HTTP_METHODS:
        csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME) or ""
        csrf_header = request.headers.get("X-CSRF-Token") or ""
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed",
            )

    payload = decode_access_token(raw_token)
    if not payload or not payload.get("sub") or not payload.get("jti"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    session_row = (
        await db.execute(
            select(UserSession).where(
                UserSession.token_jti_hash == hash_token(str(payload["jti"])),
                UserSession.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if not is_session_valid(session_row):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked",
        )

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email address must be verified before accessing this resource.",
        )

    request.state.session_jti_hash = session_row.token_jti_hash
    return user


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if normalize_role(current_user.role) != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user


def require_system_permission(permission: str):
    async def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if not role_has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied ({permission}).",
            )
        return current_user

    return _dependency


async def require_workspace_member(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    allowed_roles: Optional[tuple[str, ...]] = None,
    required_permission: Optional[str] = None,
) -> Tuple[Workspace, WorkspaceMember]:
    stmt = (
        select(Workspace, WorkspaceMember, User)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(Workspace.id == workspace_id, WorkspaceMember.user_id == user_id)
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you are not a member of this workspace.",
        )
    workspace, member, user = row
    norm_member_role = normalize_role(member.role)
    if allowed_roles:
        normalized_allowed = {normalize_role(r) for r in allowed_roles}
        if norm_member_role not in normalized_allowed and normalize_role(user.role) != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient workspace role. Required: {', '.join(allowed_roles)}.",
            )
    if required_permission:
        perms = effective_permissions(user.role, member.role)
        if required_permission not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions ({required_permission}).",
            )
    return workspace, member


async def require_repository_access(
    db: AsyncSession,
    repository_id: uuid.UUID,
    user_id: uuid.UUID,
    allowed_roles: Optional[tuple[str, ...]] = None,
    required_permission: Optional[str] = None,
) -> Tuple[Repository, Workspace, WorkspaceMember]:
    stmt = select(Repository).where(Repository.id == repository_id)
    repo = (await db.execute(stmt)).scalar_one_or_none()
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    workspace, member = await require_workspace_member(
        db,
        repo.workspace_id,
        user_id,
        allowed_roles=allowed_roles,
        required_permission=required_permission,
    )
    return repo, workspace, member
