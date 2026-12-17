from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_system_permission, require_workspace_member
from app.db.session import get_db
from app.models.entities import User, Workspace, WorkspaceMember
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceMemberAdd,
    WorkspaceMemberOut,
    WorkspaceOut,
)
from app.services.audit_service import record_audit
from app.services.hindsight_service import hindsight_service
from app.services.memory_policy import build_workspace_bank_id

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(require_system_permission("projects:manage")),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceOut:
    ws_id = uuid.uuid4()
    bank_id = build_workspace_bank_id(ws_id)

    workspace = Workspace(
        id=ws_id,
        name=payload.name.strip(),
        description=payload.description,
        hindsight_bank_id=bank_id,
    )
    db.add(workspace)
    await db.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=current_user.id,
        role="admin",
    )
    db.add(member)
    await db.flush()

    await hindsight_service.ensure_bank(
        bank_id=bank_id,
        workspace_name=workspace.name,
        workspace_id=workspace.id,
        db=db,
    )

    await record_audit(
        db,
        action="workspace.created",
        resource_type="workspace",
        resource_id=str(workspace.id),
        workspace_id=workspace.id,
        user_id=current_user.id,
        details={"hindsight_bank_id": bank_id},
    )
    await db.commit()
    await db.refresh(workspace)

    out = WorkspaceOut.model_validate(workspace)
    out.role = "admin"
    return out


@router.get("", response_model=List[WorkspaceOut])
async def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[WorkspaceOut]:
    stmt = (
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id)
        .order_by(Workspace.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    result: List[WorkspaceOut] = []
    for ws, role in rows:
        out = WorkspaceOut.model_validate(ws)
        out.role = role
        result.append(out)
    return result


@router.get("/{workspace_id}", response_model=WorkspaceOut)
async def get_workspace(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceOut:
    workspace, member = await require_workspace_member(db, workspace_id, current_user.id)
    out = WorkspaceOut.model_validate(workspace)
    out.role = member.role
    return out


@router.get("/{workspace_id}/members", response_model=List[WorkspaceMemberOut])
async def list_workspace_members(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[WorkspaceMemberOut]:
    await require_workspace_member(db, workspace_id, current_user.id)
    stmt = (
        select(WorkspaceMember, User)
        .join(User, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        WorkspaceMemberOut(
            id=m.id,
            workspace_id=m.workspace_id,
            user_id=m.user_id,
            user_name=u.name,
            user_email=u.email,
            role=m.role,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post("/{workspace_id}/members", response_model=WorkspaceMemberOut, status_code=status.HTTP_201_CREATED)
async def add_workspace_member(
    workspace_id: uuid.UUID,
    payload: WorkspaceMemberAdd,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceMemberOut:
    workspace, _ = await require_workspace_member(
        db,
        workspace_id,
        current_user.id,
        allowed_roles=("admin",),
        required_permission="users:manage",
    )
    target_user = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalar_one_or_none()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No registered user found with that email.",
        )

    existing = (
        await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.user_id == target_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.role = payload.role
        member = existing
    else:
        member = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=target_user.id,
            role=payload.role,
        )
        db.add(member)

    await db.flush()
    await record_audit(
        db,
        action="workspace.member_added",
        resource_type="workspace_member",
        resource_id=str(member.id),
        workspace_id=workspace.id,
        user_id=current_user.id,
        details={"target_user": target_user.email, "role": payload.role},
    )
    await db.commit()
    await db.refresh(member)

    return WorkspaceMemberOut(
        id=member.id,
        workspace_id=member.workspace_id,
        user_id=member.user_id,
        user_name=target_user.name,
        user_email=target_user.email,
        role=member.role,
        created_at=member.created_at,
    )
