from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional
import uuid

from hindsight_client import Hindsight
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging_config import safe_error_message
from app.models.entities import MemoryEvent
from app.services.memory_policy import build_bank_mission, build_retain_payload

logger = logging.getLogger(__name__)


@dataclass
class HindsightOperationResult:
    success: bool
    status: str  # success, failed, unavailable
    reference: Optional[str] = None
    warning: Optional[str] = None
    error: Optional[str] = None
    items: List[Dict[str, Any]] = field(default_factory=list)
    reflection_text: Optional[str] = None
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


class HindsightService:
    """Wrapper around the official hindsight-client SDK with isolation and graceful fallback."""

    def _create_client(self) -> Hindsight:
        settings = get_settings()
        api_key = settings.HINDSIGHT_API_KEY if settings.HINDSIGHT_API_KEY else None
        return Hindsight(
            base_url=settings.HINDSIGHT_BASE_URL,
            api_key=api_key,
            timeout=float(settings.HINDSIGHT_TIMEOUT_SECONDS),
        )

    async def _log_event(
        self,
        db: Optional[AsyncSession],
        *,
        workspace_id: Optional[uuid.UUID],
        review_id: Optional[uuid.UUID],
        event_type: str,
        status: str,
        reference: Optional[str] = None,
        error_message: Optional[str] = None,
        payload_summary: Optional[Dict[str, Any]] = None,
    ) -> None:
        if db is None or workspace_id is None:
            return
        event = MemoryEvent(
            workspace_id=workspace_id,
            review_id=review_id,
            event_type=event_type,
            hindsight_reference=reference,
            status=status,
            error_message=error_message,
            payload_summary=payload_summary,
        )
        db.add(event)
        await db.flush()

    async def ensure_bank(
        self,
        *,
        bank_id: str,
        workspace_name: str,
        workspace_id: Optional[uuid.UUID] = None,
        db: Optional[AsyncSession] = None,
    ) -> HindsightOperationResult:
        settings = get_settings()
        if not settings.is_hindsight_configured:
            warning = (
                "Hindsight API key is not configured. Bank creation skipped; "
                "set HINDSIGHT_API_KEY or run self-hosted Hindsight to enable persistent memory."
            )
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=None,
                event_type="bank_create",
                status="skipped",
                error_message=warning,
                payload_summary={"bank_id": bank_id},
            )
            return HindsightOperationResult(success=False, status="unavailable", warning=warning)

        client = self._create_client()
        try:
            profile = await client.acreate_bank(
                bank_id=bank_id,
                name=f"CodeMind: {workspace_name}",
                mission=build_bank_mission(workspace_name),
                disposition_skepticism=4,
                disposition_literalism=4,
                disposition_empathy=3,
                enable_observations=True,
                retain_mission=(
                    "Extract team coding conventions, accepted code-review rules, "
                    "developer corrections, rejected suggestions with reasons, and verified fixes."
                ),
                reflect_mission=(
                    "Synthesize recurring engineering mistakes, active team conventions, "
                    "and conflicting patterns grounded strictly in recorded team memories."
                ),
            )
            ref = getattr(profile, "bank_id", bank_id)
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=None,
                event_type="bank_create",
                status="success",
                reference=ref,
                payload_summary={"bank_id": ref, "workspace_name": workspace_name},
            )
            return HindsightOperationResult(success=True, status="success", reference=ref)
        except Exception as exc:
            err = safe_error_message(exc, "Failed to provision Hindsight bank")
            logger.warning("Hindsight ensure_bank failed for %s: %s", bank_id, err)
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=None,
                event_type="bank_create",
                status="failed",
                error_message=err,
                payload_summary={"bank_id": bank_id},
            )
            return HindsightOperationResult(
                success=False,
                status="failed",
                error=err,
                warning=f"Hindsight bank creation failed: {err}",
            )
        finally:
            await client.aclose()

    async def retain_experience(
        self,
        *,
        bank_id: str,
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
        db: Optional[AsyncSession] = None,
    ) -> HindsightOperationResult:
        settings = get_settings()
        payload = build_retain_payload(
            workspace_id=workspace_id,
            workspace_name=workspace_name,
            repository_name=repository_name,
            topic=topic,
            content=content,
            source=source,
            verification_status=verification_status,
            feedback_decision=feedback_decision,
            review_id=review_id,
            finding_id=finding_id,
            extra_tags=extra_tags,
        )

        if not settings.is_hindsight_configured:
            warning = "Hindsight not configured; experience saved in PostgreSQL only (not retained in Hindsight)."
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=review_id,
                event_type="retain",
                status="skipped",
                error_message=warning,
                payload_summary={"topic": topic, "repository": repository_name, "preview": payload["content"][:160]},
            )
            return HindsightOperationResult(success=False, status="unavailable", warning=warning)

        client = self._create_client()
        try:
            resp = await client.aretain(
                bank_id=bank_id,
                content=payload["content"],
                context=payload["context"],
                metadata=payload["metadata"],
                tags=payload["tags"],
                document_id=f"cm-{finding_id or review_id or uuid.uuid4()}",
            )
            ref = getattr(resp, "operation_id", None) or (
                resp.operation_ids[0] if getattr(resp, "operation_ids", None) else bank_id
            )
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=review_id,
                event_type="retain",
                status="success",
                reference=str(ref),
                payload_summary={
                    "topic": topic,
                    "repository": repository_name,
                    "items_count": getattr(resp, "items_count", 1),
                    "preview": payload["content"][:180],
                },
            )
            return HindsightOperationResult(
                success=True,
                status="success",
                reference=str(ref),
                raw_metadata={"items_count": getattr(resp, "items_count", 1)},
            )
        except Exception as exc:
            err = safe_error_message(exc, "Hindsight retain failed")
            logger.warning("Hindsight retain failed for %s: %s", bank_id, err)
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=review_id,
                event_type="retain",
                status="failed",
                error_message=err,
                payload_summary={"topic": topic, "repository": repository_name},
            )
            return HindsightOperationResult(
                success=False,
                status="failed",
                error=err,
                warning=f"Hindsight retain failed ({err}); feedback persisted in PostgreSQL.",
            )
        finally:
            await client.aclose()

    async def recall_memories(
        self,
        *,
        bank_id: str,
        workspace_id: uuid.UUID,
        query: str,
        review_id: Optional[uuid.UUID] = None,
        budget: str = "mid",
        max_tokens: int = 1800,
        tags: Optional[List[str]] = None,
        db: Optional[AsyncSession] = None,
    ) -> HindsightOperationResult:
        settings = get_settings()
        if not settings.is_hindsight_configured:
            warning = (
                "Hindsight is not configured. Running memory-free review without historical team context."
            )
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=review_id,
                event_type="recall",
                status="skipped",
                error_message=warning,
                payload_summary={"query": query[:180]},
            )
            return HindsightOperationResult(success=False, status="unavailable", warning=warning, items=[])

        client = self._create_client()
        try:
            resp = await client.arecall(
                bank_id=bank_id,
                query=query,
                budget=budget,
                max_tokens=max_tokens,
                tags=tags,
                include_entities=False,
            )
            items: List[Dict[str, Any]] = []
            for r in getattr(resp, "results", []) or []:
                items.append(
                    {
                        "id": str(getattr(r, "id", "")),
                        "text": getattr(r, "text", ""),
                        "type": getattr(r, "type", "experience"),
                        "context": getattr(r, "context", None),
                        "metadata": getattr(r, "metadata", None) or {},
                        "tags": getattr(r, "tags", None) or [],
                        "mentioned_at": str(getattr(r, "mentioned_at", "")) if getattr(r, "mentioned_at", None) else None,
                    }
                )
            ref = f"recall:{bank_id}:{len(items)}"
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=review_id,
                event_type="recall",
                status="success",
                reference=ref,
                payload_summary={"query": query[:180], "results_count": len(items)},
            )
            return HindsightOperationResult(
                success=True,
                status="success",
                reference=ref,
                items=items,
            )
        except Exception as exc:
            err = safe_error_message(exc, "Hindsight recall failed")
            logger.warning("Hindsight recall failed for %s: %s", bank_id, err)
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=review_id,
                event_type="recall",
                status="failed",
                error_message=err,
                payload_summary={"query": query[:180]},
            )
            return HindsightOperationResult(
                success=False,
                status="failed",
                error=err,
                warning=f"Hindsight recall failed ({err}). Continuing with memory-free review.",
                items=[],
            )
        finally:
            await client.aclose()

    async def reflect_insights(
        self,
        *,
        bank_id: str,
        workspace_id: uuid.UUID,
        query: str,
        db: Optional[AsyncSession] = None,
    ) -> HindsightOperationResult:
        settings = get_settings()
        if not settings.is_hindsight_configured:
            warning = "Hindsight is not configured; cannot run reflect synthesis."
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=None,
                event_type="reflect",
                status="skipped",
                error_message=warning,
                payload_summary={"query": query[:180]},
            )
            return HindsightOperationResult(success=False, status="unavailable", warning=warning)

        client = self._create_client()
        try:
            resp = await client.areflect(
                bank_id=bank_id,
                query=query,
                budget="low",
                include_facts=True,
            )
            text = getattr(resp, "text", "") or ""
            ref = f"reflect:{bank_id}"
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=None,
                event_type="reflect",
                status="success",
                reference=ref,
                payload_summary={"query": query[:180], "response_chars": len(text)},
            )
            return HindsightOperationResult(
                success=True,
                status="success",
                reference=ref,
                reflection_text=text,
            )
        except Exception as exc:
            err = safe_error_message(exc, "Hindsight reflect failed")
            logger.warning("Hindsight reflect failed for %s: %s", bank_id, err)
            await self._log_event(
                db,
                workspace_id=workspace_id,
                review_id=None,
                event_type="reflect",
                status="failed",
                error_message=err,
                payload_summary={"query": query[:180]},
            )
            return HindsightOperationResult(
                success=False,
                status="failed",
                error=err,
                warning=f"Hindsight reflect failed: {err}",
            )
        finally:
            await client.aclose()

    async def list_memories(
        self,
        *,
        bank_id: str,
        limit: int = 50,
        search_query: Optional[str] = None,
    ) -> HindsightOperationResult:
        settings = get_settings()
        if not settings.is_hindsight_configured:
            return HindsightOperationResult(
                success=False,
                status="unavailable",
                warning="Hindsight is not configured; showing PostgreSQL memory events only.",
                items=[],
            )
        client = self._create_client()
        try:
            resp = await client.alist_memories(
                bank_id=bank_id,
                search_query=search_query,
                limit=limit,
            )
            raw_items = getattr(resp, "items", None) or getattr(resp, "memories", None) or getattr(resp, "results", None) or []
            items: List[Dict[str, Any]] = []
            for m in raw_items:
                items.append(
                    {
                        "id": str(getattr(m, "id", "")),
                        "text": getattr(m, "text", str(m)),
                        "type": getattr(m, "fact_type", None) or getattr(m, "type", "memory"),
                        "metadata": getattr(m, "metadata", None) or {},
                        "tags": getattr(m, "tags", None) or [],
                        "created_at": str(getattr(m, "created_at", "")) if getattr(m, "created_at", None) else None,
                    }
                )
            return HindsightOperationResult(success=True, status="success", items=items)
        except Exception as exc:
            err = safe_error_message(exc, "Hindsight list_memories failed")
            return HindsightOperationResult(success=False, status="failed", error=err, warning=err, items=[])
        finally:
            await client.aclose()


hindsight_service = HindsightService()
