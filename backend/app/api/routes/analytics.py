import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models.entities import AuditLog, User
from app.services.analytics_service import (
    get_decision_memory_graph,
    get_recurring_issues_dna,
    get_review_risk_radar,
    get_review_trends,
    get_workspace_overview,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Intelligence"])


@router.get("/overview")
async def analytics_overview(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="reports:read"
    )
    return await get_workspace_overview(db, workspace_id)


@router.get("/recurring-issues")
async def analytics_recurring_issues(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="reports:read"
    )
    return await get_recurring_issues_dna(db, workspace_id)


@router.get("/review-trends")
async def analytics_review_trends(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="reports:read"
    )
    return await get_review_trends(db, workspace_id)


@router.get("/decision-graph")
async def analytics_decision_graph(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="reports:read"
    )
    return await get_decision_memory_graph(db, workspace_id)


@router.get("/risk-radar")
async def analytics_risk_radar(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="reports:read"
    )
    return await get_review_risk_radar(db, workspace_id)


@router.get("/audit-logs")
async def analytics_audit_logs(
    workspace_id: uuid.UUID = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="team_activity:read"
    )
    stmt = (
        select(AuditLog)
        .where(AuditLog.workspace_id == workspace_id)
        .order_by(desc(AuditLog.created_at))
        .limit(limit)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id),
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
