from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from app.core.logging_config import redact_secrets


def build_workspace_bank_id(workspace_id: uuid.UUID) -> str:
    """Generate an isolated, deterministic Hindsight bank ID for a workspace."""
    return f"codemind-ws-{workspace_id.hex[:16]}"


def build_bank_mission(workspace_name: str) -> str:
    """Mission prompt configuring how Hindsight extracts and consolidates engineering memory."""
    return (
        f"You are the engineering memory bank for the '{workspace_name}' software team. "
        "Preserve verified coding conventions, architectural decisions, accepted code-review "
        "lessons, developer-corrected recommendations, rejected suggestions with reasons, "
        "recurring mistakes, and verified fixes. Distinguish confirmed team rules from "
        "rejected preferences, and preserve rule supersession history."
    )


def build_retain_payload(
    *,
    workspace_id: uuid.UUID,
    workspace_name: str,
    repository_name: str,
    topic: str,
    content: str,
    source: str,
    verification_status: str,
    feedback_decision: Optional[str] = None,
    review_id: Optional[uuid.UUID] = None,
    finding_id: Optional[uuid.UUID] = None,
    extra_tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Normalize content, string metadata, and tags for Hindsight retain."""
    timestamp = datetime.now(timezone.utc).isoformat()
    safe_content = redact_secrets(content).strip()

    metadata: Dict[str, str] = {
        "workspace_id": str(workspace_id),
        "workspace_name": workspace_name[:120],
        "repository": repository_name[:120],
        "topic": topic[:80],
        "source": source[:80],
        "verification_status": verification_status[:40],
        "timestamp": timestamp,
    }
    if feedback_decision:
        metadata["feedback_decision"] = feedback_decision[:40]
    if review_id:
        metadata["review_id"] = str(review_id)
    if finding_id:
        metadata["finding_id"] = str(finding_id)

    tags = [
        f"repo:{repository_name.lower().replace(' ', '-')}",
        f"topic:{topic.lower().replace(' ', '_')}",
        f"status:{verification_status.lower()}",
    ]
    if feedback_decision:
        tags.append(f"decision:{feedback_decision.lower()}")
    if extra_tags:
        for t in extra_tags:
            cleaned = t.strip().lower()
            if cleaned and cleaned not in tags:
                tags.append(cleaned)

    return {
        "content": safe_content,
        "context": f"Workspace: {workspace_name} | Repository: {repository_name} | Topic: {topic}",
        "metadata": metadata,
        "tags": tags,
        "timestamp": timestamp,
    }


def can_rejection_override_static_security(
    is_static_verified: bool,
    category: str,
    severity: str,
) -> bool:
    """
    A developer rejection preserves the reason, but must not automatically invalidate
    an objectively confirmed static-analysis security vulnerability (high/critical).
    """
    if is_static_verified and category == "security" and severity in ("critical", "high"):
        return False
    return True
