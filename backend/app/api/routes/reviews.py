from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_repository_access, require_workspace_member
from app.core.config import get_settings
from app.db.session import get_db
from app.models.entities import (
    Repository,
    Review,
    ReviewComparison,
    ReviewFinding,
    User,
    WorkspaceMember,
)
from app.schemas.review import (
    ReplayComparisonOut,
    ReplayRequest,
    ReviewCreate,
    ReviewFindingOut,
    ReviewListItemOut,
    ReviewOut,
)
from app.services.review_orchestrator import execute_review_pipeline, run_memory_replay_comparison

router = APIRouter(prefix="/reviews", tags=["Code Reviews"])


async def _load_review_with_access(
    db: AsyncSession,
    review_id: uuid.UUID,
    user_id: uuid.UUID,
    required_permission: str = "reviews:read",
) -> tuple[Review, Repository]:
    stmt = (
        select(Review)
        .options(selectinload(Review.findings).selectinload(ReviewFinding.feedback_entries))
        .where(Review.id == review_id)
    )
    review = (await db.execute(stmt)).scalar_one_or_none()
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    repo, _, _ = await require_repository_access(
        db, review.repository_id, user_id, required_permission=required_permission
    )
    return review, repo


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
async def create_review(
    payload: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    repo, workspace, _ = await require_repository_access(
        db, payload.repository_id, current_user.id, required_permission="reviews:submit"
    )
    try:
        review = await execute_review_pipeline(
            db,
            workspace=workspace,
            repository=repo,
            user_id=current_user.id,
            code=payload.code,
            file_name=payload.file_name,
            submission_type=payload.submission_type,
            commit_hash=payload.commit_hash,
            use_memory=payload.use_memory,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    loaded, _ = await _load_review_with_access(db, review.id, current_user.id)
    return ReviewOut.model_validate(loaded)


@router.post("/upload", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
async def upload_review_file(
    repository_id: uuid.UUID = Form(...),
    use_memory: bool = Form(default=True),
    commit_hash: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    settings = get_settings()
    repo, workspace, _ = await require_repository_access(
        db, repository_id, current_user.id, required_permission="reviews:submit"
    )

    filename = (file.filename or "upload.py").strip()
    lower = filename.lower()
    if not (lower.endswith(".py") or lower.endswith(".diff") or lower.endswith(".patch")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only .py, .diff, or .patch files are permitted.",
        )

    raw_bytes = await file.read(settings.MAX_UPLOAD_SIZE_BYTES + 1)
    if len(raw_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_BYTES} bytes.",
        )

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be valid UTF-8 encoded text.",
        )

    sub_type = "diff" if (lower.endswith(".diff") or lower.endswith(".patch")) else "upload"
    try:
        review = await execute_review_pipeline(
            db,
            workspace=workspace,
            repository=repo,
            user_id=current_user.id,
            code=text,
            file_name=filename,
            submission_type=sub_type,
            commit_hash=commit_hash,
            use_memory=use_memory,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    loaded, _ = await _load_review_with_access(db, review.id, current_user.id)
    return ReviewOut.model_validate(loaded)


@router.get("", response_model=List[ReviewListItemOut])
async def list_reviews(
    workspace_id: Optional[uuid.UUID] = Query(default=None),
    repository_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ReviewListItemOut]:
    if repository_id is not None:
        await require_repository_access(
            db, repository_id, current_user.id, required_permission="reviews:read"
        )
        stmt = (
            select(Review, func.count(ReviewFinding.id))
            .outerjoin(ReviewFinding, ReviewFinding.review_id == Review.id)
            .where(Review.repository_id == repository_id)
            .group_by(Review.id)
            .order_by(desc(Review.created_at))
            .offset(offset)
            .limit(limit)
        )
    elif workspace_id is not None:
        await require_workspace_member(
            db, workspace_id, current_user.id, required_permission="reviews:read"
        )
        stmt = (
            select(Review, func.count(ReviewFinding.id))
            .join(Repository, Review.repository_id == Repository.id)
            .outerjoin(ReviewFinding, ReviewFinding.review_id == Review.id)
            .where(Repository.workspace_id == workspace_id)
            .group_by(Review.id)
            .order_by(desc(Review.created_at))
            .offset(offset)
            .limit(limit)
        )
    else:
        stmt = (
            select(Review, func.count(ReviewFinding.id))
            .join(Repository, Review.repository_id == Repository.id)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Repository.workspace_id)
            .outerjoin(ReviewFinding, ReviewFinding.review_id == Review.id)
            .where(WorkspaceMember.user_id == current_user.id)
            .group_by(Review.id)
            .order_by(desc(Review.created_at))
            .offset(offset)
            .limit(limit)
        )

    rows = (await db.execute(stmt)).all()
    results: List[ReviewListItemOut] = []
    for rev, count_val in rows:
        item = ReviewListItemOut.model_validate(rev)
        item.findings_count = int(count_val or 0)
        results.append(item)
    return results


@router.get("/{review_id}", response_model=ReviewOut)
async def get_review(
    review_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    review, _ = await _load_review_with_access(db, review_id, current_user.id)
    return ReviewOut.model_validate(review)


@router.get("/{review_id}/findings", response_model=List[ReviewFindingOut])
async def get_review_findings(
    review_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ReviewFindingOut]:
    review, _ = await _load_review_with_access(db, review_id, current_user.id)
    return [ReviewFindingOut.model_validate(f) for f in review.findings]


@router.post("/{review_id}/replay", response_model=ReplayComparisonOut, status_code=status.HTTP_201_CREATED)
async def replay_review_comparison(
    review_id: uuid.UUID,
    payload: Optional[ReplayRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReplayComparisonOut:
    review, repo = await _load_review_with_access(
        db, review_id, current_user.id, required_permission="replay:run"
    )
    workspace, _ = await require_workspace_member(
        db, repo.workspace_id, current_user.id, required_permission="replay:run"
    )

    try:
        comparison = await run_memory_replay_comparison(
            db,
            review=review,
            workspace=workspace,
            repository=repo,
            user_id=current_user.id,
            override_code=payload.code if payload else None,
            override_file_name=payload.file_name if payload else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return ReplayComparisonOut.model_validate(comparison)


@router.get("/{review_id}/comparison", response_model=List[ReplayComparisonOut])
async def get_review_comparisons(
    review_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ReplayComparisonOut]:
    await _load_review_with_access(db, review_id, current_user.id)
    stmt = (
        select(ReviewComparison)
        .where(ReviewComparison.review_id == review_id)
        .order_by(desc(ReviewComparison.created_at))
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [ReplayComparisonOut.model_validate(c) for c in rows]
