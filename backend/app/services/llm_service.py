from dataclasses import dataclass, field
import json
import logging
import re
from typing import Any, Dict, List, Optional

from groq import AsyncGroq
import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.core.logging_config import safe_error_message
from app.prompts.review_prompt import SYSTEM_PROMPT, build_review_user_prompt

logger = logging.getLogger(__name__)

VALID_SEVERITIES = {"critical", "high", "medium", "low", "informational"}
VALID_CATEGORIES = {
    "security",
    "performance",
    "maintainability",
    "readability",
    "error_handling",
    "code_quality",
    "team_conventions",
}
VALID_SOURCE_TYPES = {"static_analysis", "team_memory", "general_ai", "hybrid"}


class LLMFindingSchema(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    severity: str = "medium"
    category: str = "code_quality"
    file_name: str = "submission.py"
    line_number: Optional[int] = None
    explanation: str = Field(min_length=3)
    suggested_fix: Optional[str] = None
    evidence: Optional[str] = None
    relevant_convention: Optional[str] = None
    memory_reference: Optional[str] = None
    source_type: str = "general_ai"
    confidence: float = Field(default=0.7, ge=0.05, le=0.99)
    is_static_verified: bool = False


class LLMReviewPayload(BaseModel):
    summary: str = ""
    findings: List[LLMFindingSchema] = Field(default_factory=list)


@dataclass
class LLMReviewResult:
    success: bool
    status: str  # active, unavailable, error
    model_name: str
    summary: str = ""
    findings: List[Dict[str, Any]] = field(default_factory=list)
    warning: Optional[str] = None
    error: Optional[str] = None


def _extract_json_block(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def _normalize_finding(
    item: LLMFindingSchema,
    *,
    default_file_name: str,
    max_line: int,
    use_memory: bool,
) -> Dict[str, Any]:
    severity = item.severity.strip().lower()
    if severity not in VALID_SEVERITIES:
        severity = "medium"

    category = item.category.strip().lower()
    if category not in VALID_CATEGORIES:
        category = "code_quality"

    source_type = item.source_type.strip().lower()
    if source_type not in VALID_SOURCE_TYPES:
        source_type = "general_ai"

    line_no = item.line_number
    if line_no is not None and (line_no < 1 or line_no > max_line):
        line_no = None

    rel_conv = item.relevant_convention if use_memory else None
    mem_ref = item.memory_reference if use_memory else None
    if not use_memory and source_type == "team_memory":
        source_type = "general_ai"

    return {
        "title": item.title.strip()[:255],
        "severity": severity,
        "category": category,
        "file_name": item.file_name or default_file_name,
        "line_number": line_no,
        "explanation": item.explanation.strip(),
        "suggested_fix": item.suggested_fix.strip() if item.suggested_fix else None,
        "evidence": item.evidence.strip() if item.evidence else None,
        "relevant_convention": rel_conv,
        "memory_reference": mem_ref,
        "source_type": source_type,
        "confidence": round(float(item.confidence), 2),
        "is_static_verified": bool(item.is_static_verified),
    }


class LLMService:
    """Structured LLM code-review client supporting Groq and OpenAI-compatible endpoints."""

    async def _call_provider(self, user_prompt: str) -> str:
        settings = get_settings()
        provider = settings.LLM_PROVIDER.strip().lower()

        if provider == "groq":
            client = AsyncGroq(
                api_key=settings.GROQ_API_KEY,
                timeout=float(settings.LLM_TIMEOUT_SECONDS),
            )
            completion = await client.chat.completions.create(
                model=settings.LLM_MODEL,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
            return completion.choices[0].message.content or "{}"

        if provider == "openai":
            async with httpx.AsyncClient(timeout=float(settings.LLM_TIMEOUT_SECONDS)) as client:
                resp = await client.post(
                    f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.LLM_MODEL,
                        "temperature": settings.LLM_TEMPERATURE,
                        "max_tokens": settings.LLM_MAX_TOKENS,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"] or "{}"

        raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")

    async def generate_review(
        self,
        *,
        file_name: str,
        repository_name: str,
        code: str,
        static_findings: List[Dict[str, Any]],
        recalled_memories: List[Dict[str, Any]],
        team_conventions: List[Dict[str, Any]],
        use_memory: bool,
    ) -> LLMReviewResult:
        settings = get_settings()
        max_line = max(1, len(code.splitlines()))

        if not settings.is_llm_configured:
            return LLMReviewResult(
                success=False,
                status="unavailable",
                model_name=settings.LLM_MODEL,
                warning=(
                    "LLM provider API key is not configured (GROQ_API_KEY / OPENAI_API_KEY). "
                    "Only verified Ruff/Bandit static-analysis findings are shown."
                ),
            )

        user_prompt = build_review_user_prompt(
            file_name=file_name,
            repository_name=repository_name,
            code=code,
            static_findings=static_findings,
            recalled_memories=recalled_memories,
            team_conventions=team_conventions,
            use_memory=use_memory,
        )

        try:
            raw_content = await self._call_provider(user_prompt)
            json_str = _extract_json_block(raw_content)
            parsed_dict = json.loads(json_str)
            validated = LLMReviewPayload.model_validate(parsed_dict)
            normalized = [
                _normalize_finding(
                    item,
                    default_file_name=file_name,
                    max_line=max_line,
                    use_memory=use_memory,
                )
                for item in validated.findings
            ]
            return LLMReviewResult(
                success=True,
                status="active",
                model_name=settings.LLM_MODEL,
                summary=validated.summary or "Code review completed.",
                findings=normalized,
            )
        except (json.JSONDecodeError, ValidationError) as exc:
            err = safe_error_message(exc, "LLM returned invalid structured JSON")
            logger.warning("LLM output validation failed: %s", err)
            return LLMReviewResult(
                success=False,
                status="error",
                model_name=settings.LLM_MODEL,
                error=err,
                warning=f"LLM structured output validation failed ({err}); falling back to static analysis findings.",
            )
        except Exception as exc:
            err = safe_error_message(exc, "LLM provider error")
            logger.warning("LLM invocation failed: %s", err)
            return LLMReviewResult(
                success=False,
                status="error",
                model_name=settings.LLM_MODEL,
                error=err,
                warning=f"LLM provider unavailable ({err}); falling back to static analysis findings.",
            )


llm_service = LLMService()
