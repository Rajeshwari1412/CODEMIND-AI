from datetime import datetime
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models.entities import TeamConvention, User
from app.schemas.memory import TeamConventionCreate, TeamConventionOut, TeamConventionUpdate
from app.services.convention_service import (
    create_convention,
    detect_convention_conflicts,
    get_team_dna_feedback_lessons,
    list_workspace_conventions,
    update_convention,
)

router = APIRouter(prefix="/team-dna", tags=["Team DNA"])


@router.get("", response_model=List[TeamConventionOut])
async def get_team_dna(
    workspace_id: uuid.UUID = Query(...),
    repository_id: Optional[uuid.UUID] = Query(default=None),
    language: Optional[str] = Query(default=None),
    topic: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[TeamConventionOut]:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="team_dna:read"
    )
    rows = await list_workspace_conventions(
        db,
        workspace_id,
        repository_id=repository_id,
        language=language,
        topic=topic,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
    )
    return [TeamConventionOut.model_validate(c) for c in rows]


@router.get("/lessons")
async def get_team_dna_lessons(
    workspace_id: uuid.UUID = Query(...),
    repository_id: Optional[uuid.UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="team_dna:read"
    )
    return await get_team_dna_feedback_lessons(db, workspace_id, repository_id=repository_id)


@router.post("/conventions", response_model=TeamConventionOut, status_code=status.HTTP_201_CREATED)
async def add_team_convention(
    payload: TeamConventionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TeamConventionOut:
    workspace, member = await require_workspace_member(
        db, payload.workspace_id, current_user.id, required_permission="team_dna:manage"
    )
    conv = await create_convention(
        db,
        workspace=workspace,
        user_id=current_user.id,
        user_role=member.role,
        payload=payload,
    )
    return TeamConventionOut.model_validate(conv)


@router.patch("/conventions/{convention_id}", response_model=TeamConventionOut)
async def patch_team_convention(
    convention_id: uuid.UUID,
    payload: TeamConventionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TeamConventionOut:
    conv = (
        await db.execute(select(TeamConvention).where(TeamConvention.id == convention_id))
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Convention not found")

    workspace, member = await require_workspace_member(
        db, conv.workspace_id, current_user.id, required_permission="team_dna:manage"
    )
    try:
        updated = await update_convention(
            db,
            convention=conv,
            workspace=workspace,
            user_id=current_user.id,
            user_role=member.role,
            payload=payload,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    return TeamConventionOut.model_validate(updated)


@router.get("/conflicts")
async def get_convention_conflicts(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="team_dna:read"
    )
    return await detect_convention_conflicts(db, workspace_id)
