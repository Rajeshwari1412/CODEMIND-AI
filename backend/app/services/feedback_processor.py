from typing import Optional, Tuple
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    ConventionVersion,
    Feedback,
    Repository,
    Review,
    ReviewFinding,
    TeamConvention,
    Workspace,
)
from app.schemas.feedback import FeedbackCreate, FeedbackUpdate
from app.services.audit_service import record_audit
from app.services.hindsight_service import hindsight_service
from app.services.memory_policy import can_rejection_override_static_security


async def submit_finding_feedback(
    db: AsyncSession,
    *,
    finding: ReviewFinding,
    review: Review,
    repository: Repository,
    workspace: Workspace,
    user_id: uuid.UUID,
    user_role: str,
    payload: FeedbackCreate,
) -> Tuple[Feedback, bool, Optional[str], Optional[str]]:
    """
    Record developer/reviewer feedback in PostgreSQL, enforce memory reliability rules,
    retain lesson in Hindsight, and optionally promote verified acceptance to TeamConvention.
    """
    can_verify = user_role in ("admin", "team_lead", "reviewer")
    is_verified = bool(payload.mark_verified and can_verify)
    confirmation_requested = bool(payload.request_confirmation or (payload.mark_verified and not can_verify))

    security_override_blocked = False
    if payload.decision == "rejected" and not can_rejection_override_static_security(
        finding.is_static_verified, finding.category, finding.severity
    ):
        security_override_blocked = True
        confirmation_requested = True

    feedback = Feedback(
        finding_id=finding.id,
        user_id=user_id,
        decision=payload.decision,
        reason=payload.reason,
        corrected_content=payload.corrected_content,
        is_verified=is_verified,
        confirmation_requested=confirmation_requested,
        verified_by=user_id if is_verified else None,
    )
    db.add(feedback)
    await db.flush()

    # Build authentic engineering experience text for Hindsight retain
    if payload.decision == "accepted":
        verification_status = "verified" if is_verified else "accepted"
        content = (
            f"Accepted code-review lesson in repository '{repository.name}' ({finding.file_name}): "
            f"{finding.title} [{finding.category}/{finding.severity}]. "
            f"Explanation: {finding.explanation}. "
            f"Recommended practice: {finding.suggested_fix or 'Follow rule carefully'}. "
            f"Developer note: {payload.reason or 'Confirmed valid by team'}."
        )
        source = "developer_accepted"
    elif payload.decision == "rejected":
        verification_status = "rejected"
        guard_note = (
            " NOTE: Finding was confirmed by static security analysis; rejection recorded as context "
            "and flagged for reviewer confirmation without disabling security checks."
            if security_override_blocked
            else ""
        )
        content = (
            f"Rejected code-review suggestion in repository '{repository.name}' ({finding.file_name}): "
            f"{finding.title} [{finding.category}/{finding.severity}]. "
            f"Rejection reason: {payload.reason or 'Not applicable to team style'}.{guard_note}"
        )
        source = "developer_rejected"
    elif payload.decision == "corrected":
        verification_status = "verified" if is_verified else "corrected"
        content = (
            f"Developer-corrected review lesson in repository '{repository.name}' ({finding.file_name}): "
            f"Original finding '{finding.title}' ({finding.explanation}). "
            f"Corrected team guidance: {payload.corrected_content or payload.reason or 'See updated recommendation'}. "
            f"Reason: {payload.reason or 'Refined to match team standards'}."
        )
        source = "developer_corrected"
    else:
        verification_status = "pending_confirmation"
        content = (
            f"Reviewer confirmation requested for finding '{finding.title}' in '{repository.name}': "
            f"{payload.reason or 'Needs team reviewer sign-off'}."
        )
        source = "confirmation_requested"

    retain_res = await hindsight_service.retain_experience(
        bank_id=workspace.hindsight_bank_id,
        workspace_id=workspace.id,
        workspace_name=workspace.name,
        repository_name=repository.name,
        topic=finding.category,
        content=content,
        source=source,
        verification_status=verification_status,
        feedback_decision=payload.decision,
        review_id=review.id,
        finding_id=finding.id,
        db=db,
    )

    if payload.promote_to_convention and payload.decision in ("accepted", "corrected"):
        conv_title = finding.title[:240]
        conv_desc = (
            payload.corrected_content
            if payload.decision == "corrected" and payload.corrected_content
            else (finding.suggested_fix or finding.explanation)
        )
        convention = TeamConvention(
            workspace_id=workspace.id,
            repository_id=repository.id,
            title=conv_title,
            description=conv_desc,
            topic=finding.category,
            language=repository.language,
            status="active" if can_verify else "proposed",
            source=f"feedback_{payload.decision}",
            approved_by=user_id if can_verify else None,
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
                change_reason=payload.reason or f"Promoted from {payload.decision} finding",
                status=convention.status,
            )
        )

    await record_audit(
        db,
        action=f"feedback.{payload.decision}",
        resource_type="feedback",
        resource_id=str(feedback.id),
        workspace_id=workspace.id,
        user_id=user_id,
        details={
            "finding_id": str(finding.id),
            "is_verified": is_verified,
            "memory_retained": retain_res.success,
            "security_override_blocked": security_override_blocked,
        },
    )
    await db.commit()
    await db.refresh(feedback)

    warning = retain_res.warning
    if security_override_blocked:
        sec_msg = (
            "Rejection recorded with reason, but confirmed static security findings "
            "cannot be silently suppressed without reviewer confirmation."
        )
        warning = f"{sec_msg} {warning}" if warning else sec_msg

    return feedback, retain_res.success, retain_res.reference, warning


async def update_feedback_entry(
    db: AsyncSession,
    *,
    feedback: Feedback,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    user_role: str,
    payload: FeedbackUpdate,
) -> Feedback:
    if payload.decision is not None:
        feedback.decision = payload.decision
    if payload.reason is not None:
        feedback.reason = payload.reason
    if payload.corrected_content is not None:
        feedback.corrected_content = payload.corrected_content
    if payload.confirmation_requested is not None:
        feedback.confirmation_requested = payload.confirmation_requested
    if payload.is_verified is not None:
        if payload.is_verified and user_role not in ("admin", "team_lead", "reviewer"):
            raise PermissionError("Only admins or team leads can mark feedback as verified.")
        feedback.is_verified = payload.is_verified
        feedback.verified_by = user_id if payload.is_verified else None
        if payload.is_verified:
            feedback.confirmation_requested = False

    await record_audit(
        db,
        action="feedback.updated",
        resource_type="feedback",
        resource_id=str(feedback.id),
        workspace_id=workspace_id,
        user_id=user_id,
        details={"decision": feedback.decision, "is_verified": feedback.is_verified},
    )
    await db.commit()
    await db.refresh(feedback)
    return feedback
