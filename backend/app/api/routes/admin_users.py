from datetime import datetime, timezone
import math
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_system_permission
from app.api.routes.auth import _create_and_send_verification
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    SystemSetting,
    User,
    UserSession,
    Workspace,
    WorkspaceMember,
)
from app.schemas.admin import (
    AdminUserActivityOut,
    AdminUserOut,
    AdminUsersPageOut,
    AdminUserUpdateRequest,
    RegistrationSettingsOut,
    RegistrationSettingsUpdate,
)
from app.services.audit_service import record_audit
from app.services.auth_service import revoke_all_user_sessions
from app.services.email_service import send_security_notification_email
from app.services.rbac_service import ensure_rbac_seeded, normalize_role

router = APIRouter(prefix="/admin", tags=["Admin User Management"])


@router.get("/users", response_model=AdminUsersPageOut)
async def list_admin_users(
    search: Optional[str] = Query(default=None, max_length=120),
    role: Optional[str] = Query(default=None),
    active: Optional[bool] = Query(default=None),
    verified: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(require_system_permission("users:manage")),
    db: AsyncSession = Depends(get_db),
) -> AdminUsersPageOut:
    filters = []
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
    if role and role.strip():
        filters.append(User.role == normalize_role(role))
    if active is not None:
        filters.append(User.is_active == active)
    if verified is not None:
        filters.append(User.is_verified == verified)

    count_stmt = select(func.count(User.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)
    total_pages = max(1, math.ceil(total / page_size))

    stmt = (
        select(User, func.count(WorkspaceMember.id))
        .outerjoin(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .group_by(User.id)
        .order_by(desc(User.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if filters:
        stmt = stmt.where(*filters)

    rows = (await db.execute(stmt)).all()
    items = []
    for u, ws_cnt in rows:
        out = AdminUserOut.model_validate(u)
        out.workspaces_count = int(ws_cnt or 0)
        items.append(out)

    return AdminUsersPageOut(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.patch("/users/{user_id}", response_model=AdminUserOut)
async def update_admin_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    admin_user: User = Depends(require_system_permission("users:manage")),
    db: AsyncSession = Depends(get_db),
) -> AdminUserOut:
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.id == admin_user.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own administrator account.",
        )

    active_admins_count = int(
        (
            await db.execute(
                select(func.count(User.id)).where(User.role == "admin", User.is_active.is_(True))
            )
        ).scalar_one()
        or 0
    )
    if target.role == "admin" and target.is_active and active_admins_count <= 1:
        if (payload.role and payload.role != "admin") or payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote or deactivate the last active administrator.",
            )

    changes = {}
    if payload.name is not None:
        target.name = payload.name.strip()
        changes["name"] = target.name

    if payload.role is not None:
        new_role = normalize_role(payload.role)
        if new_role != target.role:
            changes["role"] = {"from": target.role, "to": new_role}
            target.role = new_role
            # Sync workspace memberships when role changes
            members = (
                await db.execute(select(WorkspaceMember).where(WorkspaceMember.user_id == target.id))
            ).scalars().all()
            for m in members:
                m.role = new_role

    if payload.workspace_id is not None:
        ws = (
            await db.execute(select(Workspace).where(Workspace.id == payload.workspace_id))
        ).scalar_one_or_none()
        if ws is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
        existing_mem = (
            await db.execute(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == ws.id,
                    WorkspaceMember.user_id == target.id,
                )
            )
        ).scalar_one_or_none()
        if existing_mem is None:
            db.add(WorkspaceMember(workspace_id=ws.id, user_id=target.id, role=target.role))
            changes["workspace_assigned"] = ws.name

    if payload.is_active is not None and payload.is_active != target.is_active:
        target.is_active = payload.is_active
        changes["is_active"] = payload.is_active
        if not payload.is_active:
            await revoke_all_user_sessions(db, target.id)
            await send_security_notification_email(
                db,
                recipient_email=target.email,
                full_name=target.name,
                event_summary="Your CodeMind AI account was deactivated by an administrator.",
            )
        else:
            await send_security_notification_email(
                db,
                recipient_email=target.email,
                full_name=target.name,
                event_summary="Your CodeMind AI account was reactivated by an administrator.",
            )

    await record_audit(
        db,
        action="admin.user_updated",
        resource_type="user",
        resource_id=str(target.id),
        user_id=admin_user.id,
        details={"target_email": target.email, "changes": changes},
    )
    await db.commit()
    await db.refresh(target)

    ws_count = int(
        (
            await db.execute(
                select(func.count(WorkspaceMember.id)).where(WorkspaceMember.user_id == target.id)
            )
        ).scalar_one()
        or 0
    )
    out = AdminUserOut.model_validate(target)
    out.workspaces_count = ws_count
    return out


@router.post("/users/{user_id}/resend-verification", status_code=status.HTTP_200_OK)
async def admin_resend_verification(
    user_id: uuid.UUID,
    admin_user: User = Depends(require_system_permission("users:manage")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.is_verified:
        return {"message": "This user's email is already verified."}

    dev_url = await _create_and_send_verification(db, target)
    await record_audit(
        db,
        action="admin.verification_resent",
        resource_type="user",
        resource_id=str(target.id),
        user_id=admin_user.id,
        details={"target_email": target.email},
    )
    await db.commit()
    resp = {"message": f"Verification email sent to {target.email}."}
    if dev_url:
        resp["dev_verification_url"] = dev_url
    return resp


@router.get("/users/{user_id}/activity", response_model=AdminUserActivityOut)
async def get_admin_user_activity(
    user_id: uuid.UUID,
    _: User = Depends(require_system_permission("users:manage")),
    db: AsyncSession = Depends(get_db),
) -> AdminUserActivityOut:
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    ws_count = int(
        (
            await db.execute(
                select(func.count(WorkspaceMember.id)).where(WorkspaceMember.user_id == target.id)
            )
        ).scalar_one()
        or 0
    )
    user_out = AdminUserOut.model_validate(target)
    user_out.workspaces_count = ws_count

    logs = (
        await db.execute(
            select(AuditLog)
            .where(or_(AuditLog.user_id == target.id, AuditLog.resource_id == str(target.id)))
            .order_by(desc(AuditLog.created_at))
            .limit(25)
        )
    ).scalars().all()

    sessions = (
        await db.execute(
            select(UserSession)
            .where(UserSession.user_id == target.id)
            .order_by(desc(UserSession.created_at))
            .limit(10)
        )
    ).scalars().all()

    return AdminUserActivityOut(
        user=user_out,
        audit_logs=[
            {
                "id": str(l.id),
                "action": l.action,
                "resource_type": l.resource_type,
                "details": l.details,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
        sessions=[
            {
                "id": str(s.id),
                "ip_address": s.ip_address,
                "user_agent": s.user_agent,
                "created_at": s.created_at.isoformat(),
                "expires_at": s.expires_at.isoformat(),
                "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            }
            for s in sessions
        ],
    )


@router.get("/settings/registration", response_model=RegistrationSettingsOut)
async def get_registration_settings(
    _: User = Depends(require_system_permission("settings:manage")),
    db: AsyncSession = Depends(get_db),
) -> RegistrationSettingsOut:
    await ensure_rbac_seeded(db)
    row = (
        await db.execute(
            select(SystemSetting).where(SystemSetting.key == "allow_public_registration")
        )
    ).scalar_one_or_none()
    enabled = bool(row and isinstance(row.value, dict) and row.value.get("enabled", False))
    return RegistrationSettingsOut(
        allow_public_registration=enabled,
        updated_at=row.updated_at if row else None,
    )


@router.patch("/settings/registration", response_model=RegistrationSettingsOut)
async def update_registration_settings(
    payload: RegistrationSettingsUpdate,
    admin_user: User = Depends(require_system_permission("settings:manage")),
    db: AsyncSession = Depends(get_db),
) -> RegistrationSettingsOut:
    await ensure_rbac_seeded(db)
    row = (
        await db.execute(
            select(SystemSetting).where(SystemSetting.key == "allow_public_registration")
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if row is None:
        row = SystemSetting(
            key="allow_public_registration",
            value={"enabled": payload.allow_public_registration},
            updated_by=admin_user.id,
            updated_at=now,
        )
        db.add(row)
    else:
        row.value = {"enabled": payload.allow_public_registration}
        row.updated_by = admin_user.id
        row.updated_at = now

    await record_audit(
        db,
        action="admin.registration_setting_updated",
        resource_type="system_setting",
        resource_id="allow_public_registration",
        user_id=admin_user.id,
        details={"allow_public_registration": payload.allow_public_registration},
    )
    await db.commit()
    await db.refresh(row)
    return RegistrationSettingsOut(
        allow_public_registration=bool(row.value.get("enabled", False)),
        updated_at=row.updated_at,
    )
