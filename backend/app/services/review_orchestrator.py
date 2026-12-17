import logging
import time
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import redact_secrets
from app.models.entities import (
    Repository,
    Review,
    ReviewComparison,
    ReviewFinding,
    TeamConvention,
    Workspace,
)
from app.services.audit_service import record_audit
from app.services.code_analyzer import StaticAnalysisReport, run_static_analysis
from app.services.diff_parser import parse_code_submission, validate_submission_content
from app.services.hindsight_service import HindsightOperationResult, hindsight_service
from app.services.llm_service import LLMReviewResult, llm_service

logger = logging.getLogger(__name__)


def _build_recall_query(
    *,
    repository_name: str,
    file_name: str,
    code: str,
    static_report: StaticAnalysisReport,
) -> str:
    static_topics = ", ".join(sorted({f"{f.category}:{f.rule_id}" for f in static_report.findings}))
    code_preview = redact_secrets(code[:800]).replace("\n", " ")
    return (
        f"Code review context for repository '{repository_name}', file '{file_name}'. "
        f"Static signals: [{static_topics or 'none'}]. "
        f"Retrieve team coding conventions, accepted review lessons, rejected suggestions, "
        f"corrected recommendations, and verified fixes relevant to: {code_preview}"
    )


def _static_findings_to_dicts(report: StaticAnalysisReport) -> List[Dict[str, Any]]:
    return [
        {
            "tool": f.tool,
            "rule_id": f.rule_id,
            "title": f.title,
            "severity": f.severity,
            "category": f.category,
            "file_name": f.file_name,
            "line_number": f.line_number,
            "message": f.message,
            "evidence": f.evidence,
        }
        for f in report.findings
    ]


def _ensure_static_coverage(
    llm_findings: List[Dict[str, Any]],
    static_report: StaticAnalysisReport,
    file_name: str,
) -> List[Dict[str, Any]]:
    """Ensure every Ruff/Bandit finding appears in final findings with verified evidence."""
    merged = list(llm_findings)
    existing_keys = {
        (f.get("line_number"), (f.get("evidence") or "").lower()[:32])
        for f in merged
    }

    for sf in static_report.findings:
        already_covered = any(
            (m.get("line_number") == sf.line_number and sf.rule_id.lower() in (m.get("evidence") or "").lower())
            or (m.get("line_number") == sf.line_number and m.get("category") == sf.category and m.get("is_static_verified"))
            for m in merged
        )
        if not already_covered and (sf.line_number, sf.evidence.lower()[:32]) not in existing_keys:
            merged.append(
                {
                    "title": sf.title,
                    "severity": sf.severity,
                    "category": sf.category,
                    "file_name": file_name,
                    "line_number": sf.line_number,
                    "explanation": sf.message,
                    "suggested_fix": f"Resolve {sf.tool.upper()} rule {sf.rule_id} on line {sf.line_number or 'N/A'}.",
                    "evidence": sf.evidence,
                    "relevant_convention": None,
                    "memory_reference": None,
                    "source_type": "static_analysis",
                    "confidence": 0.95,
                    "is_static_verified": True,
                }
            )
    return merged


def _match_conventions_to_static(
    findings: List[Dict[str, Any]],
    conventions: List[Dict[str, Any]],
    recalled_memories: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """When LLM is unavailable, attach exact keyword-matched team conventions/memories transparently."""
    if not conventions and not recalled_memories:
        return findings

    enriched: List[Dict[str, Any]] = []
    for f in findings:
        item = dict(f)
        haystack = f"{item.get('title', '')} {item.get('explanation', '')} {item.get('category', '')}".lower()
        for conv in conventions:
            words = [w for w in conv["title"].lower().split() if len(w) > 3]
            if any(w in haystack for w in words):
                item["relevant_convention"] = conv["title"]
                if item["source_type"] == "static_analysis":
                    item["source_type"] = "hybrid"
                break
        for mem in recalled_memories:
            mem_text = (mem.get("text") or "").lower()
            words = [w for w in item.get("category", "").split("_") if len(w) > 3]
            if any(w in mem_text for w in words):
                item["memory_reference"] = (mem.get("text") or "")[:200]
                if item["source_type"] == "static_analysis":
                    item["source_type"] = "hybrid"
                break
        enriched.append(item)
    return enriched


async def _load_active_conventions(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    repository_id: uuid.UUID,
) -> List[Dict[str, Any]]:
    stmt = select(TeamConvention).where(
        TeamConvention.workspace_id == workspace_id,
        TeamConvention.status == "active",
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()
    filtered = [
        r for r in rows if r.repository_id is None or r.repository_id == repository_id
    ]
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "description": c.description,
            "topic": c.topic,
            "source": c.source,
        }
        for c in filtered
    ]


async def execute_review_pipeline(
    db: AsyncSession,
    *,
    workspace: Workspace,
    repository: Repository,
    user_id: uuid.UUID,
    code: str,
    file_name: str,
    submission_type: str,
    commit_hash: Optional[str] = None,
    use_memory: bool = True,
    is_demo: bool = False,
) -> Review:
    """Run the complete code intake -> static analysis -> Hindsight recall -> LLM review pipeline."""
    start = time.perf_counter()
    validate_submission_content(code, file_name, submission_type)
    parsed = parse_code_submission(code, file_name, submission_type)

    static_report = run_static_analysis(parsed.analyzable_code, parsed.file_name)
    if parsed.submission_type == "diff" and parsed.target_line_map:
        for sf in static_report.findings:
            if sf.line_number and sf.line_number in parsed.target_line_map:
                sf.line_number = parsed.target_line_map[sf.line_number]
                sf.evidence = f"{sf.evidence} (target file line {sf.line_number})"

    static_dicts = _static_findings_to_dicts(static_report)
    raw_sa_payload = static_report.to_dict()
    raw_sa_payload["changed_lines"] = sorted(parsed.changed_lines)

    # Create the review shell first so memory_events can link to review_id
    review = Review(
        repository_id=repository.id,
        submitted_by=user_id,
        code_hash=parsed.code_hash,
        commit_hash=commit_hash,
        file_name=parsed.file_name,
        submission_type=parsed.submission_type,
        source_code=redact_secrets(parsed.raw_input),
        review_status="pending",
        memory_status="memory_free" if not use_memory else "unavailable",
        llm_status="pending",
        static_analysis_raw=raw_sa_payload,
        is_demo=is_demo,
    )
    db.add(review)
    await db.flush()

    recalled_items: List[Dict[str, Any]] = []
    conventions: List[Dict[str, Any]] = []
    memory_status = "memory_free"
    memory_warning: Optional[str] = None

    if use_memory:
        conventions = await _load_active_conventions(db, workspace.id, repository.id)
        recall_query = _build_recall_query(
            repository_name=repository.name,
            file_name=parsed.file_name,
            code=parsed.analyzable_code,
            static_report=static_report,
        )
        recall_res: HindsightOperationResult = await hindsight_service.recall_memories(
            bank_id=workspace.hindsight_bank_id,
            workspace_id=workspace.id,
            query=recall_query,
            review_id=review.id,
            db=db,
        )
        if recall_res.success:
            memory_status = "active"
            recalled_items = recall_res.items
        else:
            memory_status = "unavailable"
            memory_warning = recall_res.warning

    llm_res: LLMReviewResult = await llm_service.generate_review(
        file_name=parsed.file_name,
        repository_name=repository.name,
        code=parsed.analyzable_code,
        static_findings=static_dicts,
        recalled_memories=recalled_items,
        team_conventions=conventions,
        use_memory=use_memory,
    )

    if llm_res.success:
        final_findings = _ensure_static_coverage(llm_res.findings, static_report, parsed.file_name)
        summary = llm_res.summary
        review_status = "completed" if memory_status != "unavailable" or not use_memory else "completed_degraded"
    else:
        base_static = _ensure_static_coverage([], static_report, parsed.file_name)
        if use_memory:
            final_findings = _match_conventions_to_static(base_static, conventions, recalled_items)
        else:
            final_findings = base_static
        summary = (
            f"Static analysis completed ({len(final_findings)} Ruff/Bandit finding(s)). "
            f"{llm_res.warning or 'LLM review unavailable.'}"
        )
        review_status = "completed_degraded"
        if llm_res.warning:
            memory_warning = (
                f"{memory_warning} | {llm_res.warning}" if memory_warning else llm_res.warning
            )

    for item in final_findings:
        finding = ReviewFinding(
            review_id=review.id,
            title=item["title"],
            severity=item["severity"],
            category=item["category"],
            file_name=item["file_name"],
            line_number=item.get("line_number"),
            explanation=item["explanation"],
            suggested_fix=item.get("suggested_fix"),
            evidence=item.get("evidence"),
            relevant_convention=item.get("relevant_convention"),
            memory_reference=item.get("memory_reference"),
            source_type=item.get("source_type", "general_ai"),
            confidence=float(item.get("confidence", 0.5)),
            is_static_verified=bool(item.get("is_static_verified", False)),
        )
        db.add(finding)

    review.review_status = review_status
    review.summary = summary
    review.memory_status = memory_status
    review.memory_warning = memory_warning
    review.llm_status = llm_res.status
    review.recalled_memories = recalled_items
    review.latency_ms = int((time.perf_counter() - start) * 1000)

    await record_audit(
        db,
        action="review.created",
        resource_type="review",
        resource_id=str(review.id),
        workspace_id=workspace.id,
        user_id=user_id,
        details={
            "repository": repository.name,
            "file_name": parsed.file_name,
            "memory_status": memory_status,
            "llm_status": llm_res.status,
            "findings_count": len(final_findings),
        },
    )
    await db.commit()
    await db.refresh(review)
    return review


def _compute_replay_diff(
    baseline_findings: List[Dict[str, Any]],
    memory_findings: List[Dict[str, Any]],
    recalled_memories: List[Dict[str, Any]],
    conventions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute real differences between baseline (no-memory) and memory-aware review outputs."""
    baseline_titles = {f["title"].strip().lower(): f for f in baseline_findings}
    memory_titles = {f["title"].strip().lower(): f for f in memory_findings}

    added: List[Dict[str, Any]] = []
    changed: List[Dict[str, Any]] = []
    unchanged: List[Dict[str, Any]] = []

    for key, mf in memory_titles.items():
        if key not in baseline_titles:
            added.append(
                {
                    "title": mf["title"],
                    "severity": mf["severity"],
                    "category": mf["category"],
                    "line_number": mf.get("line_number"),
                    "relevant_convention": mf.get("relevant_convention"),
                    "memory_reference": mf.get("memory_reference"),
                    "why_changed": (
                        f"Added using team memory/convention: {mf.get('relevant_convention') or mf.get('memory_reference') or 'workspace history'}"
                        if (mf.get("relevant_convention") or mf.get("memory_reference") or mf.get("source_type") in ("team_memory", "hybrid"))
                        else "Additional finding surfaced in memory-aware pass"
                    ),
                }
            )
        else:
            bf = baseline_titles[key]
            diff_reasons = []
            if mf.get("relevant_convention") and not bf.get("relevant_convention"):
                diff_reasons.append(f"Linked to team convention '{mf['relevant_convention']}'")
            if mf.get("memory_reference") and not bf.get("memory_reference"):
                diff_reasons.append("Grounded in recalled Hindsight memory")
            if mf.get("severity") != bf.get("severity"):
                diff_reasons.append(f"Severity adjusted from {bf.get('severity')} to {mf.get('severity')}")
            if mf.get("suggested_fix") != bf.get("suggested_fix"):
                diff_reasons.append("Suggested fix tailored to team conventions")

            if diff_reasons:
                changed.append(
                    {
                        "title": mf["title"],
                        "baseline_severity": bf.get("severity"),
                        "memory_severity": mf.get("severity"),
                        "relevant_convention": mf.get("relevant_convention"),
                        "memory_reference": mf.get("memory_reference"),
                        "why_changed": "; ".join(diff_reasons),
                    }
                )
            else:
                unchanged.append({"title": mf["title"], "severity": mf.get("severity")})

    baseline_only = [
        {"title": bf["title"], "severity": bf["severity"]}
        for key, bf in baseline_titles.items()
        if key not in memory_titles
    ]

    team_aligned_count = sum(
        1
        for f in memory_findings
        if f.get("relevant_convention")
        or f.get("memory_reference")
        or f.get("source_type") in ("team_memory", "hybrid")
    )

    return {
        "baseline_findings_count": len(baseline_findings),
        "memory_findings_count": len(memory_findings),
        "recommendations_added_count": len(added),
        "recommendations_changed_count": len(changed),
        "team_aligned_recommendations_count": team_aligned_count,
        "recalled_memories_count": len(recalled_memories),
        "active_conventions_count": len(conventions),
        "recommendations_added": added,
        "recommendations_changed": changed,
        "baseline_only": baseline_only,
        "unchanged_count": len(unchanged),
    }


async def run_memory_replay_comparison(
    db: AsyncSession,
    *,
    review: Review,
    workspace: Workspace,
    repository: Repository,
    user_id: uuid.UUID,
    override_code: Optional[str] = None,
    override_file_name: Optional[str] = None,
) -> ReviewComparison:
    """
    Memory Replay Lab: execute Mode A (without memory) and Mode B (with Hindsight memory)
    using the exact same static analysis, model, and temperature, then diff actual results.
    """
    code = override_code or review.source_code
    file_name = override_file_name or review.file_name
    validate_submission_content(code, file_name, review.submission_type)
    parsed = parse_code_submission(code, file_name, review.submission_type)
    static_report = run_static_analysis(parsed.analyzable_code, parsed.file_name)
    static_dicts = _static_findings_to_dicts(static_report)

    # MODE A: WITHOUT MEMORY
    t0_a = time.perf_counter()
    llm_a = await llm_service.generate_review(
        file_name=parsed.file_name,
        repository_name=repository.name,
        code=parsed.analyzable_code,
        static_findings=static_dicts,
        recalled_memories=[],
        team_conventions=[],
        use_memory=False,
    )
    latency_a = int((time.perf_counter() - t0_a) * 1000)
    findings_a = _ensure_static_coverage(
        llm_a.findings if llm_a.success else [],
        static_report,
        parsed.file_name,
    )

    # MODE B: WITH HINDSIGHT MEMORY
    t0_b = time.perf_counter()
    conventions = await _load_active_conventions(db, workspace.id, repository.id)
    recall_query = _build_recall_query(
        repository_name=repository.name,
        file_name=parsed.file_name,
        code=parsed.analyzable_code,
        static_report=static_report,
    )
    recall_res = await hindsight_service.recall_memories(
        bank_id=workspace.hindsight_bank_id,
        workspace_id=workspace.id,
        query=recall_query,
        review_id=review.id,
        db=db,
    )
    recalled_items = recall_res.items if recall_res.success else []

    llm_b = await llm_service.generate_review(
        file_name=parsed.file_name,
        repository_name=repository.name,
        code=parsed.analyzable_code,
        static_findings=static_dicts,
        recalled_memories=recalled_items,
        team_conventions=conventions,
        use_memory=True,
    )
    latency_b = int((time.perf_counter() - t0_b) * 1000)
    if llm_b.success:
        findings_b = _ensure_static_coverage(llm_b.findings, static_report, parsed.file_name)
    else:
        findings_b = _match_conventions_to_static(
            _ensure_static_coverage([], static_report, parsed.file_name),
            conventions,
            recalled_items,
        )

    baseline_result = {
        "mode": "without_memory",
        "llm_status": llm_a.status,
        "model": llm_a.model_name,
        "warning": llm_a.warning,
        "summary": llm_a.summary or "Static-only baseline (LLM unavailable).",
        "latency_ms": latency_a,
        "findings": findings_a,
    }
    memory_result = {
        "mode": "with_hindsight_memory",
        "memory_status": "active" if recall_res.success else "unavailable",
        "memory_warning": recall_res.warning,
        "llm_status": llm_b.status,
        "model": llm_b.model_name,
        "warning": llm_b.warning,
        "summary": llm_b.summary or "Static + convention fallback (LLM unavailable).",
        "latency_ms": latency_b,
        "recalled_memories": recalled_items,
        "active_conventions_used": conventions,
        "findings": findings_b,
    }
    comparison_summary = _compute_replay_diff(findings_a, findings_b, recalled_items, conventions)

    comparison = ReviewComparison(
        review_id=review.id,
        baseline_result=baseline_result,
        memory_result=memory_result,
        comparison_summary=comparison_summary,
    )
    db.add(comparison)
    await record_audit(
        db,
        action="review.replay_compared",
        resource_type="review_comparison",
        resource_id=str(review.id),
        workspace_id=workspace.id,
        user_id=user_id,
        details={
            "baseline_count": len(findings_a),
            "memory_count": len(findings_b),
            "recalled_count": len(recalled_items),
        },
    )
    await db.commit()
    await db.refresh(comparison)
    return comparison
