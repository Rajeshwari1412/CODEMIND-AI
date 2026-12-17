from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    generate_raw_token,
    hash_password,
    hash_token,
    validate_password_strength,
)
from app.models.entities import (
    DevOutboxEmail,
    Invitation,
    User,
    Workspace,
    WorkspaceMember,
)
from app.services.audit_service import record_audit
from app.services.auth_service import _ensure_utc
from app.services.email_service import (
    send_invitation_email,
    send_security_notification_email,
)
from app.services.rbac_service import VALID_SYSTEM_ROLES, normalize_role


async def _latest_dev_invitation_url(db: AsyncSession, email: str) -> Optional[str]:
    settings = get_settings()
    if settings.APP_ENV.lower() == "production":
        return None
    latest = (
        await db.execute(
            select(DevOutboxEmail)
            .where(
                DevOutboxEmail.recipient_email == email,
                DevOutboxEmail.template_type == "invitation",
            )
            .order_by(desc(DevOutboxEmail.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    return latest.action_url if latest else None


async def create_invitation(
    db: AsyncSession,
    *,
    invited_by: User,
    full_name: str,
    email: str,
    role: str,
    workspace_id: Optional[uuid.UUID] = None,
) -> Tuple[Invitation, Optional[str]]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    norm_email = email.strip().lower()
    norm_role = normalize_role(role)
    if norm_role not in VALID_SYSTEM_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{role}'.",
        )

    existing_user = (
        await db.execute(select(User).where(User.email == norm_email))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user account with this email already exists.",
        )

    target_ws_id = workspace_id
    if target_ws_id is not None:
        ws = (await db.execute(select(Workspace).where(Workspace.id == target_ws_id))).scalar_one_or_none()
        if ws is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    else:
        default_ws = (
            await db.execute(select(Workspace).order_by(Workspace.created_at.asc()).limit(1))
        ).scalar_one_or_none()
        target_ws_id = default_ws.id if default_ws else None

    # Revoke any prior pending invitations for the same email so only the latest token is active
    await db.execute(
        update(Invitation)
        .where(Invitation.email == norm_email, Invitation.status == "pending")
        .values(status="revoked", revoked_at=now)
    )

    raw_token = generate_raw_token()
    inv = Invitation(
        workspace_id=target_ws_id,
        invited_by=invited_by.id,
        full_name=full_name.strip(),
        email=norm_email,
        role=norm_role,
        token_hash=hash_token(raw_token),
        status="pending",
        expires_at=now + timedelta(hours=settings.INVITATION_EXPIRE_HOURS),
    )
    db.add(inv)
    await db.flush()

    ok, delivery = await send_invitation_email(
        db,
        recipient_email=inv.email,
        full_name=inv.full_name,
        invited_by_name=invited_by.name,
        role=inv.role,
        raw_token=raw_token,
    )
    dev_url = await _latest_dev_invitation_url(db, inv.email) if (ok and delivery == "dev_outbox") else None

    await record_audit(
        db,
        action="invitation.created",
        resource_type="invitation",
        resource_id=str(inv.id),
        workspace_id=target_ws_id,
        user_id=invited_by.id,
        details={"email": inv.email, "role": inv.role, "delivery": delivery},
    )
    await db.commit()
    await db.refresh(inv)
    return inv, dev_url


async def list_invitations(db: AsyncSession) -> List[Invitation]:
    now = datetime.now(timezone.utc)
    rows = (
        await db.execute(select(Invitation).order_by(desc(Invitation.created_at)))
    ).scalars().all()
    changed = False
    for inv in rows:
        if inv.status == "pending" and _ensure_utc(inv.expires_at) <= now:
            inv.status = "expired"
            changed = True
    if changed:
        await db.commit()
    return list(rows)


async def resend_invitation(
    db: AsyncSession,
    *,
    invitation_id: uuid.UUID,
    admin_user: User,
) -> Tuple[Invitation, Optional[str]]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    inv = (
        await db.execute(select(Invitation).where(Invitation.id == invitation_id))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")
    if inv.status == "accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has already been accepted.",
        )

    raw_token = generate_raw_token()
    inv.token_hash = hash_token(raw_token)
    inv.status = "pending"
    inv.revoked_at = None
    inv.expires_at = now + timedelta(hours=settings.INVITATION_EXPIRE_HOURS)
    await db.flush()

    ok, delivery = await send_invitation_email(
        db,
        recipient_email=inv.email,
        full_name=inv.full_name,
        invited_by_name=admin_user.name,
        role=inv.role,
        raw_token=raw_token,
    )
    dev_url = await _latest_dev_invitation_url(db, inv.email) if (ok and delivery == "dev_outbox") else None

    await record_audit(
        db,
        action="invitation.resent",
        resource_type="invitation",
        resource_id=str(inv.id),
        workspace_id=inv.workspace_id,
        user_id=admin_user.id,
        details={"email": inv.email},
    )
    await db.commit()
    await db.refresh(inv)
    return inv, dev_url


async def revoke_invitation(
    db: AsyncSession,
    *,
    invitation_id: uuid.UUID,
    admin_user: User,
) -> Invitation:
    now = datetime.now(timezone.utc)
    inv = (
        await db.execute(select(Invitation).where(Invitation.id == invitation_id))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")
    if inv.status == "accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke an invitation that was already accepted.",
        )

    inv.status = "revoked"
    inv.revoked_at = now
    await record_audit(
        db,
        action="invitation.revoked",
        resource_type="invitation",
        resource_id=str(inv.id),
        workspace_id=inv.workspace_id,
        user_id=admin_user.id,
        details={"email": inv.email},
    )
    await db.commit()
    await db.refresh(inv)
    return inv


async def validate_invitation_token(db: AsyncSession, raw_token: str) -> Tuple[Invitation, Optional[str]]:
    now = datetime.now(timezone.utc)
    digest = hash_token(raw_token.strip())
    inv = (
        await db.execute(select(Invitation).where(Invitation.token_hash == digest))
    ).scalar_one_or_none()

    if inv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation link is invalid.",
        )
    if inv.status == "accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This single-use invitation has already been used.",
        )
    if inv.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has been revoked by an administrator.",
        )
    if _ensure_utc(inv.expires_at) <= now:
        inv.status = "expired"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation link has expired.",
        )

    ws_name: Optional[str] = None
    if inv.workspace_id:
        ws = (await db.execute(select(Workspace).where(Workspace.id == inv.workspace_id))).scalar_one_or_none()
        if ws:
            ws_name = ws.name
    return inv, ws_name


async def accept_invitation(
    db: AsyncSession,
    *,
    raw_token: str,
    password: str,
    confirm_password: str,
    full_name: Optional[str] = None,
) -> User:
    if password != confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )

    inv, _ = await validate_invitation_token(db, raw_token)
    effective_name = (full_name or inv.full_name).strip()

    try:
        validate_password_strength(password, name=effective_name, email=inv.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    existing = (
        await db.execute(select(User).where(User.email == inv.email))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    user = User(
        name=effective_name,
        email=inv.email,
        password_hash=hash_password(password),
        role=normalize_role(inv.role),
        is_active=True,
        is_verified=True,
        email_verified_at=now,
    )
    db.add(user)
    await db.flush()

    if inv.workspace_id:
        db.add(
            WorkspaceMember(
                workspace_id=inv.workspace_id,
                user_id=user.id,
                role=normalize_role(inv.role),
            )
        )

    inv.status = "accepted"
    inv.accepted_at = now

    await send_security_notification_email(
        db,
        recipient_email=user.email,
        full_name=user.name,
        event_summary=f"Your CodeMind AI account was verified and activated with role '{user.role}'.",
    )
    await record_audit(
        db,
        action="invitation.accepted",
        resource_type="user",
        resource_id=str(user.id),
        workspace_id=inv.workspace_id,
        user_id=user.id,
        details={"email": user.email, "role": user.role, "invitation_id": str(inv.id)},
    )
    await db.commit()
    await db.refresh(user)
    return user
