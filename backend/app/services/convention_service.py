from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import (
    ConventionVersion,
    Feedback,
    Repository,
    Review,
    ReviewFinding,
    TeamConvention,
    Workspace,
)
from app.schemas.memory import TeamConventionCreate, TeamConventionUpdate
from app.services.audit_service import record_audit
from app.services.hindsight_service import hindsight_service


OPPOSING_PAIRS = [
    ({"always", "require", "enforce", "use", "must"}, {"never", "avoid", "forbid", "prohibit", "disable", "skip"}),
    ({"parameterized", "prepared"}, {"concatenation", "f-string", "raw sql", "format"}),
    ({"centralized", "shared"}, {"inline", "ad-hoc", "per-route"}),
    ({"pydantic", "schema", "validate"}, {"skip validation", "unvalidated", "raw dict"}),
]


STOP_DIRECTIVE_WORDS = {
    "always", "never", "require", "enforce", "use", "must", "avoid",
    "forbid", "prohibit", "disable", "skip", "and", "the", "for", "with", "all",
}


def _text_tokens(text: str) -> set[str]:
    return {
        w.strip(".,:;()[]{}\"'").lower()
        for w in text.split()
        if len(w.strip(".,:;()[]{}\"'")) >= 3
        and w.strip(".,:;()[]{}\"'").lower() not in STOP_DIRECTIVE_WORDS
    }


def _detect_rule_contradiction(conv_a: TeamConvention, conv_b: TeamConvention) -> Optional[str]:
    text_a = f"{conv_a.title} {conv_a.description}".lower()
    text_b = f"{conv_b.title} {conv_b.description}".lower()
    tokens_a = _text_tokens(text_a)
    tokens_b = _text_tokens(text_b)

    overlap = tokens_a & tokens_b
    if len(overlap) < 2:
        return None

    for pos_words, neg_words in OPPOSING_PAIRS:
        a_pos = any(w in text_a for w in pos_words)
        a_neg = any(w in text_a for w in neg_words)
        b_pos = any(w in text_b for w in pos_words)
        b_neg = any(w in text_b for w in neg_words)
        if (a_pos and b_neg) or (a_neg and b_pos):
            return (
                f"Potential directional conflict on topic '{conv_a.topic}': "
                f"'{conv_a.title}' vs '{conv_b.title}'."
            )
    return None


async def list_workspace_conventions(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    *,
    repository_id: Optional[uuid.UUID] = None,
    language: Optional[str] = None,
    topic: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> List[TeamConvention]:
    stmt = (
        select(TeamConvention)
        .options(selectinload(TeamConvention.versions))
        .where(TeamConvention.workspace_id == workspace_id)
        .order_by(desc(TeamConvention.updated_at))
    )
    if repository_id:
        stmt = stmt.where(TeamConvention.repository_id == repository_id)
    if language:
        stmt = stmt.where(TeamConvention.language == language)
    if topic:
        stmt = stmt.where(TeamConvention.topic == topic)
    if status:
        stmt = stmt.where(TeamConvention.status == status)
    if date_from:
        stmt = stmt.where(TeamConvention.updated_at >= date_from)
    if date_to:
        stmt = stmt.where(TeamConvention.updated_at <= date_to)

    res = await db.execute(stmt)
    return list(res.scalars().all())


async def get_team_dna_feedback_lessons(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    *,
    repository_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """Return real accepted/corrected review lessons and rejected recommendations from PostgreSQL."""
    stmt = (
        select(Feedback, ReviewFinding, Review, Repository)
        .join(ReviewFinding, Feedback.finding_id == ReviewFinding.id)
        .join(Review, ReviewFinding.review_id == Review.id)
        .join(Repository, Review.repository_id == Repository.id)
        .where(Repository.workspace_id == workspace_id)
        .order_by(desc(Feedback.created_at))
        .limit(50)
    )
    if repository_id:
        stmt = stmt.where(Repository.id == repository_id)

    rows = (await db.execute(stmt)).all()
    accepted_lessons: List[Dict[str, Any]] = []
    rejected_recommendations: List[Dict[str, Any]] = []

    for fb, finding, review, repo in rows:
        item = {
            "feedback_id": str(fb.id),
            "finding_id": str(finding.id),
            "review_id": str(review.id),
            "repository_name": repo.name,
            "file_name": finding.file_name,
            "title": finding.title,
            "category": finding.category,
            "severity": finding.severity,
            "decision": fb.decision,
            "reason": fb.reason,
            "corrected_content": fb.corrected_content,
            "is_verified": fb.is_verified,
            "created_at": fb.created_at.isoformat(),
        }
        if fb.decision in ("accepted", "corrected"):
            accepted_lessons.append(item)
        elif fb.decision == "rejected":
            rejected_recommendations.append(item)

    return {
        "accepted_lessons": accepted_lessons,
        "rejected_recommendations": rejected_recommendations,
    }


async def create_convention(
    db: AsyncSession,
    *,
    workspace: Workspace,
    user_id: uuid.UUID,
    user_role: str,
    payload: TeamConventionCreate,
    is_demo: bool = False,
) -> TeamConvention:
    effective_status = payload.status
    if payload.status == "active" and user_role not in ("admin", "team_lead", "reviewer"):
        effective_status = "proposed"

    convention = TeamConvention(
        workspace_id=workspace.id,
        repository_id=payload.repository_id,
        title=payload.title,
        description=payload.description,
        topic=payload.topic,
        language=payload.language,
        status=effective_status,
        source=payload.source,
        approved_by=user_id if effective_status == "active" else None,
        is_demo=is_demo,
    )
    db.add(convention)
    await db.flush()

    db.add(
        ConventionVersion(
            convention_id=convention.id,
            version=1,
            previous_version=None,
            title_snapshot=convention.title,
            description_snapshot=convention.description,
            change_reason="Initial convention creation",
            status=convention.status,
        )
    )

    if effective_status == "active":
        await hindsight_service.retain_experience(
            bank_id=workspace.hindsight_bank_id,
            workspace_id=workspace.id,
            workspace_name=workspace.name,
            repository_name="workspace-wide" if not payload.repository_id else str(payload.repository_id),
            topic=payload.topic,
            content=f"Active team coding convention: {payload.title}. Details: {payload.description}",
            source=payload.source,
            verification_status="verified",
            db=db,
        )

    await record_audit(
        db,
        action="convention.created",
        resource_type="team_convention",
        resource_id=str(convention.id),
        workspace_id=workspace.id,
        user_id=user_id,
        details={"title": convention.title, "status": convention.status},
    )
    await db.commit()
    stmt = (
        select(TeamConvention)
        .options(selectinload(TeamConvention.versions))
        .where(TeamConvention.id == convention.id)
    )
    res = await db.execute(stmt)
    return res.scalar_one()


async def update_convention(
    db: AsyncSession,
    *,
    convention: TeamConvention,
    workspace: Workspace,
    user_id: uuid.UUID,
    user_role: str,
    payload: TeamConventionUpdate,
) -> TeamConvention:
    if payload.status in ("active", "superseded", "archived") and user_role not in ("admin", "team_lead", "reviewer"):
        raise PermissionError("Only admins or team leads can approve, supersede, or archive conventions.")

    if payload.title is not None:
        convention.title = payload.title
    if payload.description is not None:
        convention.description = payload.description
    if payload.topic is not None:
        convention.topic = payload.topic
    if payload.status is not None:
        convention.status = payload.status
        if payload.status == "active":
            convention.approved_by = user_id

    stmt_ver = (
        select(ConventionVersion)
        .where(ConventionVersion.convention_id == convention.id)
        .order_by(desc(ConventionVersion.version))
    )
    res_ver = await db.execute(stmt_ver)
    latest = res_ver.scalars().first()
    next_ver = (latest.version + 1) if latest else 1

    db.add(
        ConventionVersion(
            convention_id=convention.id,
            version=next_ver,
            previous_version=latest.version if latest else None,
            title_snapshot=convention.title,
            description_snapshot=convention.description,
            change_reason=payload.change_reason or f"Updated to status={convention.status}",
            status=convention.status,
        )
    )

    if convention.status in ("active", "superseded"):
        await hindsight_service.retain_experience(
            bank_id=workspace.hindsight_bank_id,
            workspace_id=workspace.id,
            workspace_name=workspace.name,
            repository_name="workspace-wide",
            topic=convention.topic,
            content=(
                f"Team convention {convention.status.upper()} (v{next_ver}): {convention.title}. "
                f"Rule: {convention.description}. Reason: {payload.change_reason or 'Team update'}."
            ),
            source="convention_governance",
            verification_status="verified" if convention.status == "active" else "superseded",
            db=db,
        )

    await record_audit(
        db,
        action="convention.updated",
        resource_type="team_convention",
        resource_id=str(convention.id),
        workspace_id=workspace.id,
        user_id=user_id,
        details={"version": next_ver, "status": convention.status},
    )
    await db.commit()
    stmt = (
        select(TeamConvention)
        .options(selectinload(TeamConvention.versions))
        .where(TeamConvention.id == convention.id)
    )
    res = await db.execute(stmt)
    return res.scalar_one()


async def detect_convention_conflicts(
    db: AsyncSession,
    workspace_id: uuid.UUID,
) -> Dict[str, Any]:
    """
    Detect real convention conflicts from stored rules & recent review findings:
    1. Contradictory active/proposed conventions in the same workspace.
    2. Superseded conventions vs newer active conventions (replacement lineage).
    3. Recent findings or outdated patterns violating active rules.
    """
    conventions = await list_workspace_conventions(db, workspace_id)
    conflicts: List[Dict[str, Any]] = []

    active_and_proposed = [c for c in conventions if c.status in ("active", "proposed", "conflicting")]
    for i, conv_a in enumerate(active_and_proposed):
        for conv_b in active_and_proposed[i + 1 :]:
            reason = _detect_rule_contradiction(conv_a, conv_b)
            if reason:
                conflicts.append(
                    {
                        "id": f"rule-pair-{conv_a.id.hex[:8]}-{conv_b.id.hex[:8]}",
                        "conflict_type": "contradictory_rules",
                        "severity": "high",
                        "summary": reason,
                        "requires_human_confirmation": True,
                        "suggested_resolution": (
                            "Review both conventions in Team DNA and mark the outdated rule as "
                            "'superseded' with an authorized reviewer/admin confirmation."
                        ),
                        "left_decision": {
                            "id": str(conv_a.id),
                            "title": conv_a.title,
                            "status": conv_a.status,
                            "source": conv_a.source,
                            "date": conv_a.updated_at.isoformat(),
                        },
                        "right_decision": {
                            "id": str(conv_b.id),
                            "title": conv_b.title,
                            "status": conv_b.status,
                            "source": conv_b.source,
                            "date": conv_b.updated_at.isoformat(),
                        },
                    }
                )

    superseded = [c for c in conventions if c.status == "superseded"]
    active = [c for c in conventions if c.status == "active"]
    for old_c in superseded:
        matching_new = next((a for a in active if a.topic == old_c.topic), None)
        conflicts.append(
            {
                "id": f"superseded-{old_c.id.hex[:8]}",
                "conflict_type": "superseded_convention",
                "severity": "medium",
                "summary": f"Convention '{old_c.title}' was superseded and should not be enforced as current.",
                "requires_human_confirmation": False,
                "suggested_resolution": (
                    f"Use active convention '{matching_new.title}' instead."
                    if matching_new
                    else "Archive or replace with an active convention."
                ),
                "left_decision": {
                    "id": str(old_c.id),
                    "title": old_c.title,
                    "status": old_c.status,
                    "source": old_c.source,
                    "date": old_c.updated_at.isoformat(),
                },
                "right_decision": (
                    {
                        "id": str(matching_new.id),
                        "title": matching_new.title,
                        "status": matching_new.status,
                        "source": matching_new.source,
                        "date": matching_new.updated_at.isoformat(),
                    }
                    if matching_new
                    else None
                ),
            }
        )

    # Check recent review findings that indicate outdated patterns vs active conventions
    stmt_findings = (
        select(ReviewFinding, Review, Repository)
        .join(Review, ReviewFinding.review_id == Review.id)
        .join(Repository, Review.repository_id == Repository.id)
        .where(Repository.workspace_id == workspace_id)
        .order_by(desc(ReviewFinding.created_at))
        .limit(40)
    )
    res_f = await db.execute(stmt_findings)
    for finding, review, repo in res_f.all():
        if finding.relevant_convention:
            matching_superseded = next(
                (s for s in superseded if s.title.lower() in finding.relevant_convention.lower()),
                None,
            )
            if matching_superseded:
                conflicts.append(
                    {
                        "id": f"outdated-pattern-{finding.id.hex[:8]}",
                        "conflict_type": "outdated_code_pattern",
                        "severity": "medium",
                        "summary": (
                            f"Code in {repo.name}/{finding.file_name} (line {finding.line_number or '?'}) "
                            f"relates to superseded convention '{matching_superseded.title}'."
                        ),
                        "requires_human_confirmation": True,
                        "suggested_resolution": "Migrate code to the newer active convention and confirm update.",
                        "left_decision": {
                            "id": str(finding.id),
                            "title": finding.title,
                            "status": finding.severity,
                            "source": f"review:{review.id.hex[:8]}",
                            "date": finding.created_at.isoformat(),
                        },
                        "right_decision": {
                            "id": str(matching_superseded.id),
                            "title": matching_superseded.title,
                            "status": matching_superseded.status,
                            "source": matching_superseded.source,
                            "date": matching_superseded.updated_at.isoformat(),
                        },
                    }
                )

    return {
        "workspace_id": str(workspace_id),
        "total_conventions": len(conventions),
        "conflicts_count": len(conflicts),
        "conflicts": conflicts,
    }
