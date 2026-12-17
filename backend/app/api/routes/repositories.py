from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_repository_access, require_workspace_member
from app.db.session import get_db
from app.models.entities import Repository, User, WorkspaceMember
from app.schemas.workspace import RepositoryCreate, RepositoryOut
from app.services.audit_service import record_audit

router = APIRouter(prefix="/repositories", tags=["Repositories"])


@router.post("", response_model=RepositoryOut, status_code=status.HTTP_201_CREATED)
async def create_repository(
    payload: RepositoryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RepositoryOut:
    workspace, _ = await require_workspace_member(db, payload.workspace_id, current_user.id)

    existing = (
        await db.execute(
            select(Repository).where(
                Repository.workspace_id == workspace.id,
                Repository.name == payload.name.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A repository with this name already exists in this workspace.",
        )

    repo = Repository(
        workspace_id=workspace.id,
        name=payload.name.strip(),
        language=payload.language.strip().lower(),
        repository_url=payload.repository_url,
    )
    db.add(repo)
    await db.flush()
    await record_audit(
        db,
        action="repository.created",
        resource_type="repository",
        resource_id=str(repo.id),
        workspace_id=workspace.id,
        user_id=current_user.id,
        details={"name": repo.name, "language": repo.language},
    )
    await db.commit()
    await db.refresh(repo)
    return RepositoryOut.model_validate(repo)


@router.get("", response_model=List[RepositoryOut])
async def list_repositories(
    workspace_id: Optional[uuid.UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[RepositoryOut]:
    if workspace_id is not None:
        await require_workspace_member(db, workspace_id, current_user.id)
        stmt = (
            select(Repository)
            .where(Repository.workspace_id == workspace_id)
            .order_by(Repository.created_at.desc())
        )
    else:
        stmt = (
            select(Repository)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Repository.workspace_id)
            .where(WorkspaceMember.user_id == current_user.id)
            .order_by(Repository.created_at.desc())
        )
    repos = (await db.execute(stmt)).scalars().all()
    return [RepositoryOut.model_validate(r) for r in repos]


@router.delete("/{repository_id}", status_code=status.HTTP_200_OK)
async def delete_repository(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    repo, workspace, member = await require_repository_access(db, repository_id, current_user.id)
    if member.role not in ("admin", "reviewer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace admins or reviewers can delete repositories.",
        )
    await record_audit(
        db,
        action="repository.deleted",
        resource_type="repository",
        resource_id=str(repo.id),
        workspace_id=workspace.id,
        user_id=current_user.id,
        details={"name": repo.name},
    )
    await db.delete(repo)
    await db.commit()
    return {"message": f"Repository '{repo.name}' deleted."}
