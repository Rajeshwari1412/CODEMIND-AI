import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_repository_access
from app.db.session import get_db
from app.models.entities import Feedback, Review, ReviewFinding, User
from app.schemas.feedback import FeedbackCreate, FeedbackOut, FeedbackUpdate
from app.services.feedback_processor import submit_finding_feedback, update_feedback_entry

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post("", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
async def create_feedback(
    payload: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeedbackOut:
    finding = (
        await db.execute(select(ReviewFinding).where(ReviewFinding.id == payload.finding_id))
    ).scalar_one_or_none()
    if finding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")

    review = (await db.execute(select(Review).where(Review.id == finding.review_id))).scalar_one()
    repo, workspace, member = await require_repository_access(
        db, review.repository_id, current_user.id, required_permission="reviews:submit"
    )

    fb, retained, mem_ref, mem_warn = await submit_finding_feedback(
        db,
        finding=finding,
        review=review,
        repository=repo,
        workspace=workspace,
        user_id=current_user.id,
        user_role=member.role,
        payload=payload,
    )

    out = FeedbackOut.model_validate(fb)
    out.memory_retained = retained
    out.memory_reference = mem_ref
    out.memory_warning = mem_warn
    return out


@router.patch("/{feedback_id}", response_model=FeedbackOut)
async def patch_feedback(
    feedback_id: uuid.UUID,
    payload: FeedbackUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeedbackOut:
    fb = (await db.execute(select(Feedback).where(Feedback.id == feedback_id))).scalar_one_or_none()
    if fb is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback not found")

    finding = (await db.execute(select(ReviewFinding).where(ReviewFinding.id == fb.finding_id))).scalar_one()
    review = (await db.execute(select(Review).where(Review.id == finding.review_id))).scalar_one()
    _, workspace, member = await require_repository_access(
        db, review.repository_id, current_user.id, required_permission="reviews:submit"
    )

    try:
        updated = await update_feedback_entry(
            db,
            feedback=fb,
            workspace_id=workspace.id,
            user_id=current_user.id,
            user_role=member.role,
            payload=payload,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    return FeedbackOut.model_validate(updated)
