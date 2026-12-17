from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models.entities import MemoryEvent, User
from app.schemas.memory import (
    MemoryEventOut,
    MemoryRecallRequest,
    MemoryReflectRequest,
    MemoryRetainRequest,
)
from app.services.audit_service import record_audit
from app.services.hindsight_service import hindsight_service

router = APIRouter(prefix="/memory", tags=["Hindsight Memory"])


@router.post("/retain")
async def manual_retain(
    payload: MemoryRetainRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    workspace, _ = await require_workspace_member(
        db, payload.workspace_id, current_user.id, required_permission="memory:manage"
    )
    res = await hindsight_service.retain_experience(
        bank_id=workspace.hindsight_bank_id,
        workspace_id=workspace.id,
        workspace_name=workspace.name,
        repository_name=payload.repository_name or "workspace-wide",
        topic=payload.topic,
        content=payload.content,
        source="manual_memory_entry",
        verification_status=payload.verification_status,
        extra_tags=payload.tags,
        db=db,
    )
    await record_audit(
        db,
        action="memory.manual_retain",
        resource_type="memory",
        resource_id=res.reference,
        workspace_id=workspace.id,
        user_id=current_user.id,
        details={"status": res.status, "topic": payload.topic},
    )
    await db.commit()
    return {
        "success": res.success,
        "status": res.status,
        "bank_id": workspace.hindsight_bank_id,
        "reference": res.reference,
        "warning": res.warning,
        "error": res.error,
    }


@router.post("/recall")
async def manual_recall(
    payload: MemoryRecallRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    workspace, _ = await require_workspace_member(
        db, payload.workspace_id, current_user.id, required_permission="memory:read"
    )
    res = await hindsight_service.recall_memories(
        bank_id=workspace.hindsight_bank_id,
        workspace_id=workspace.id,
        query=payload.query,
        budget=payload.budget,
        max_tokens=payload.max_tokens,
        db=db,
    )
    await db.commit()
    return {
        "success": res.success,
        "status": res.status,
        "bank_id": workspace.hindsight_bank_id,
        "warning": res.warning,
        "error": res.error,
        "results": res.items,
    }


@router.post("/reflect")
async def manual_reflect(
    payload: MemoryReflectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    workspace, _ = await require_workspace_member(
        db, payload.workspace_id, current_user.id, required_permission="memory:manage"
    )
    res = await hindsight_service.reflect_insights(
        bank_id=workspace.hindsight_bank_id,
        workspace_id=workspace.id,
        query=payload.query,
        db=db,
    )
    await db.commit()
    return {
        "success": res.success,
        "status": res.status,
        "bank_id": workspace.hindsight_bank_id,
        "reflection": res.reflection_text,
        "warning": res.warning,
        "error": res.error,
    }


@router.get("/events", response_model=List[MemoryEventOut])
async def list_memory_events(
    workspace_id: uuid.UUID = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[MemoryEventOut]:
    await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="memory:read"
    )
    stmt = (
        select(MemoryEvent)
        .where(MemoryEvent.workspace_id == workspace_id)
        .order_by(desc(MemoryEvent.created_at))
        .limit(limit)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [MemoryEventOut.model_validate(e) for e in rows]


@router.get("/list")
async def list_hindsight_memories(
    workspace_id: uuid.UUID = Query(...),
    search_query: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    workspace, _ = await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="memory:read"
    )
    res = await hindsight_service.list_memories(
        bank_id=workspace.hindsight_bank_id,
        limit=limit,
        search_query=search_query,
    )
    return {
        "success": res.success,
        "status": res.status,
        "bank_id": workspace.hindsight_bank_id,
        "warning": res.warning,
        "memories": res.items,
    }


@router.get("/insights")
async def get_memory_insights(
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Synthesize workspace engineering memory insights via Hindsight reflect."""
    workspace, _ = await require_workspace_member(
        db, workspace_id, current_user.id, required_permission="memory:read"
    )
    prompt = (
        "Synthesize this engineering team's accumulated code-review memories into: "
        "(1) most recurring coding issues, (2) accepted team conventions, "
        "(3) rejected recommendations and why, and (4) emerging engineering patterns."
    )
    res = await hindsight_service.reflect_insights(
        bank_id=workspace.hindsight_bank_id,
        workspace_id=workspace.id,
        query=prompt,
        db=db,
    )
    await db.commit()
    return {
        "success": res.success,
        "status": res.status,
        "bank_id": workspace.hindsight_bank_id,
        "insight": res.reflection_text,
        "warning": res.warning,
        "note": "Reflect insights complement — never replace — factual review and feedback records.",
    }
