from collections import defaultdict
from typing import Any, Dict, List
import uuid

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    Feedback,
    MemoryEvent,
    Repository,
    Review,
    ReviewFinding,
    TeamConvention,
    Workspace,
)


PREVENTIVE_PRACTICES = {
    "security": "Enforce parameterized queries, input validation schemas, and environment-based secrets.",
    "error_handling": "Use centralized FastAPI exception handlers and explicit typed error boundaries.",
    "team_conventions": "Review Team DNA conventions before opening PRs and enable Memory-Aware Review.",
    "code_quality": "Run Ruff and Bandit locally via pre-commit hooks before pushing changes.",
    "performance": "Avoid N+1 database queries and unbounded synchronous I/O inside request handlers.",
    "maintainability": "Keep API routes thin and extract business rules into dedicated service modules.",
    "readability": "Use clear docstrings, explicit type annotations, and consistent naming.",
}


async def get_workspace_overview(db: AsyncSession, workspace_id: uuid.UUID) -> Dict[str, Any]:
    stmt_repos = select(Repository).where(Repository.workspace_id == workspace_id)
    repos = list((await db.execute(stmt_repos)).scalars().all())
    repo_map = {r.id: r for r in repos}
    repo_ids = list(repo_map.keys())

    reviews: List[Review] = []
    findings: List[ReviewFinding] = []
    feedback_list: List[Feedback] = []

    if repo_ids:
        stmt_rev = (
            select(Review)
            .where(Review.repository_id.in_(repo_ids))
            .order_by(desc(Review.created_at))
        )
        reviews = list((await db.execute(stmt_rev)).scalars().all())
        review_ids = [r.id for r in reviews]
        if review_ids:
            stmt_f = select(ReviewFinding).where(ReviewFinding.review_id.in_(review_ids))
            findings = list((await db.execute(stmt_f)).scalars().all())
            finding_ids = [f.id for f in findings]
            if finding_ids:
                stmt_fb = select(Feedback).where(Feedback.finding_id.in_(finding_ids))
                feedback_list = list((await db.execute(stmt_fb)).scalars().all())

    stmt_conv = select(TeamConvention).where(TeamConvention.workspace_id == workspace_id)
    conventions = list((await db.execute(stmt_conv)).scalars().all())

    stmt_mem = (
        select(MemoryEvent)
        .where(MemoryEvent.workspace_id == workspace_id)
        .order_by(desc(MemoryEvent.created_at))
        .limit(30)
    )
    memory_events = list((await db.execute(stmt_mem)).scalars().all())

    severity_counts = defaultdict(int)
    category_counts = defaultdict(int)
    for f in findings:
        severity_counts[f.severity] += 1
        category_counts[f.category] += 1

    feedback_counts = defaultdict(int)
    for fb in feedback_list:
        feedback_counts[fb.decision] += 1

    recurring_sorted = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        "total_reviews": len(reviews),
        "total_repositories": len(repos),
        "total_findings": len(findings),
        "team_conventions_count": len([c for c in conventions if c.status == "active"]),
        "total_conventions_all_statuses": len(conventions),
        "accepted_feedback_count": feedback_counts["accepted"],
        "rejected_feedback_count": feedback_counts["rejected"],
        "corrected_feedback_count": feedback_counts["corrected"],
        "findings_by_severity": [
            {"severity": sev, "count": severity_counts.get(sev, 0)}
            for sev in ["critical", "high", "medium", "low", "informational"]
        ],
        "recurring_issues": [
            {"category": cat, "count": cnt} for cat, cnt in recurring_sorted
        ],
        "recent_reviews": [
            {
                "id": str(r.id),
                "repository_name": repo_map[r.repository_id].name if r.repository_id in repo_map else "unknown",
                "file_name": r.file_name,
                "review_status": r.review_status,
                "memory_status": r.memory_status,
                "llm_status": r.llm_status,
                "is_demo": r.is_demo,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews[:8]
        ],
        "memory_learning_activity": [
            {
                "id": str(m.id),
                "event_type": m.event_type,
                "status": m.status,
                "hindsight_reference": m.hindsight_reference,
                "error_message": m.error_message,
                "payload_summary": m.payload_summary,
                "created_at": m.created_at.isoformat(),
            }
            for m in memory_events[:15]
        ],
    }


async def get_recurring_issues_dna(db: AsyncSession, workspace_id: uuid.UUID) -> Dict[str, Any]:
    """
    Developer Mistake DNA: aggregate recurring patterns from real findings & feedback.
    Never ranks or scores individual developers.
    """
    stmt = (
        select(ReviewFinding, Review, Repository)
        .join(Review, ReviewFinding.review_id == Review.id)
        .join(Repository, Review.repository_id == Repository.id)
        .where(Repository.workspace_id == workspace_id)
        .order_by(desc(ReviewFinding.created_at))
    )
    rows = (await db.execute(stmt)).all()
    if not rows:
        return {"patterns": [], "total_findings_analyzed": 0}

    finding_ids = [r[0].id for r in rows]
    stmt_fb = select(Feedback).where(Feedback.finding_id.in_(finding_ids))
    fb_rows = (await db.execute(stmt_fb)).scalars().all()
    fb_by_finding: Dict[uuid.UUID, List[Feedback]] = defaultdict(list)
    for fb in fb_rows:
        fb_by_finding[fb.finding_id].append(fb)

    grouped: Dict[str, Dict[str, Any]] = {}
    for finding, review, repo in rows:
        cat = finding.category
        if cat not in grouped:
            grouped[cat] = {
                "category": cat,
                "total_occurrences": 0,
                "verified_occurrences": 0,
                "affected_repositories": set(),
                "recent_history": [],
                "previous_solutions": [],
                "preventive_practice": PREVENTIVE_PRACTICES.get(
                    cat, "Follow workspace coding standards and run static checks."
                ),
            }
        entry = grouped[cat]
        entry["total_occurrences"] += 1
        fbs = fb_by_finding.get(finding.id, [])
        is_verified = finding.is_static_verified or any(
            fb.is_verified or fb.decision == "accepted" for fb in fbs
        )
        if is_verified:
            entry["verified_occurrences"] += 1
        entry["affected_repositories"].add(repo.name)
        if len(entry["recent_history"]) < 5:
            entry["recent_history"].append(
                {
                    "review_id": str(review.id),
                    "finding_id": str(finding.id),
                    "title": finding.title,
                    "severity": finding.severity,
                    "file_name": finding.file_name,
                    "line_number": finding.line_number,
                    "repository": repo.name,
                    "created_at": finding.created_at.isoformat(),
                }
            )
        for fb in fbs:
            if fb.decision in ("accepted", "corrected") and len(entry["previous_solutions"]) < 4:
                sol = fb.corrected_content or finding.suggested_fix or fb.reason
                if sol and sol not in entry["previous_solutions"]:
                    entry["previous_solutions"].append(sol)

    patterns = []
    for entry in sorted(grouped.values(), key=lambda x: x["total_occurrences"], reverse=True):
        patterns.append(
            {
                "category": entry["category"],
                "total_occurrences": entry["total_occurrences"],
                "verified_occurrences": entry["verified_occurrences"],
                "affected_repositories": sorted(entry["affected_repositories"]),
                "recent_history": entry["recent_history"],
                "previous_solutions": entry["previous_solutions"],
                "preventive_practice": entry["preventive_practice"],
            }
        )

    return {
        "total_findings_analyzed": len(rows),
        "patterns": patterns,
    }


async def get_review_trends(db: AsyncSession, workspace_id: uuid.UUID) -> Dict[str, Any]:
    stmt = (
        select(Review, Repository)
        .join(Repository, Review.repository_id == Repository.id)
        .where(Repository.workspace_id == workspace_id)
        .order_by(Review.created_at)
    )
    rows = (await db.execute(stmt)).all()

    by_date: Dict[str, Dict[str, Any]] = {}
    for review, _repo in rows:
        day = review.created_at.strftime("%Y-%m-%d")
        if day not in by_date:
            by_date[day] = {
                "date": day,
                "reviews": 0,
                "memory_active": 0,
                "avg_latency_ms": 0,
                "_latencies": [],
            }
        by_date[day]["reviews"] += 1
        if review.memory_status == "active":
            by_date[day]["memory_active"] += 1
        if review.latency_ms is not None:
            by_date[day]["_latencies"].append(review.latency_ms)

    trends = []
    for item in by_date.values():
        lats = item.pop("_latencies")
        item["avg_latency_ms"] = int(sum(lats) / len(lats)) if lats else 0
        trends.append(item)

    return {"trends": trends}


async def get_decision_memory_graph(db: AsyncSession, workspace_id: uuid.UUID) -> Dict[str, Any]:
    """
    Build real nodes and edges strictly from actual PostgreSQL & Hindsight records:
    Workspace -> Repository -> Review -> Finding -> Feedback / MemoryEvent / TeamConvention.
    """
    ws = (await db.execute(select(Workspace).where(Workspace.id == workspace_id))).scalar_one()
    repos = list((await db.execute(select(Repository).where(Repository.workspace_id == workspace_id))).scalars().all())
    conventions = list(
        (await db.execute(select(TeamConvention).where(TeamConvention.workspace_id == workspace_id))).scalars().all()
    )

    nodes: List[Dict[str, Any]] = [
        {
            "id": f"ws:{ws.id}",
            "type": "workspace",
            "label": ws.name,
            "metadata": {"hindsight_bank_id": ws.hindsight_bank_id, "created_at": ws.created_at.isoformat()},
        }
    ]
    edges: List[Dict[str, Any]] = []

    for repo in repos:
        nodes.append(
            {
                "id": f"repo:{repo.id}",
                "type": "repository",
                "label": repo.name,
                "metadata": {"language": repo.language, "url": repo.repository_url},
            }
        )
        edges.append({"source": f"ws:{ws.id}", "target": f"repo:{repo.id}", "label": "owns_repo"})

    for conv in conventions:
        nodes.append(
            {
                "id": f"conv:{conv.id}",
                "type": "convention",
                "label": conv.title,
                "metadata": {
                    "topic": conv.topic,
                    "status": conv.status,
                    "source": conv.source,
                    "description": conv.description,
                },
            }
        )
        target_parent = f"repo:{conv.repository_id}" if conv.repository_id else f"ws:{ws.id}"
        edges.append({"source": target_parent, "target": f"conv:{conv.id}", "label": "governs"})

    repo_ids = [r.id for r in repos]
    if repo_ids:
        reviews = list(
            (
                await db.execute(
                    select(Review)
                    .where(Review.repository_id.in_(repo_ids))
                    .order_by(desc(Review.created_at))
                    .limit(12)
                )
            )
            .scalars()
            .all()
        )
        review_ids = [r.id for r in reviews]
        for rev in reviews:
            nodes.append(
                {
                    "id": f"rev:{rev.id}",
                    "type": "review",
                    "label": f"{rev.file_name} ({rev.review_status})",
                    "metadata": {
                        "memory_status": rev.memory_status,
                        "llm_status": rev.llm_status,
                        "created_at": rev.created_at.isoformat(),
                    },
                }
            )
            edges.append({"source": f"repo:{rev.repository_id}", "target": f"rev:{rev.id}", "label": "reviewed_in"})

        if review_ids:
            findings = list(
                (
                    await db.execute(
                        select(ReviewFinding).where(ReviewFinding.review_id.in_(review_ids)).limit(40)
                    )
                )
                .scalars()
                .all()
            )
            finding_ids = [f.id for f in findings]
            for f in findings:
                nodes.append(
                    {
                        "id": f"finding:{f.id}",
                        "type": "finding",
                        "label": f.title,
                        "metadata": {
                            "severity": f.severity,
                            "category": f.category,
                            "line_number": f.line_number,
                            "evidence": f.evidence,
                            "memory_reference": f.memory_reference,
                            "relevant_convention": f.relevant_convention,
                        },
                    }
                )
                edges.append({"source": f"rev:{f.review_id}", "target": f"finding:{f.id}", "label": "detected"})
                if f.relevant_convention:
                    matched_conv = next(
                        (c for c in conventions if c.title.lower() in f.relevant_convention.lower() or f.relevant_convention.lower() in c.title.lower()),
                        None,
                    )
                    if matched_conv:
                        edges.append(
                            {"source": f"conv:{matched_conv.id}", "target": f"finding:{f.id}", "label": "guided_by"}
                        )

            if finding_ids:
                fbs = list(
                    (await db.execute(select(Feedback).where(Feedback.finding_id.in_(finding_ids))))
                    .scalars()
                    .all()
                )
                for fb in fbs:
                    nodes.append(
                        {
                            "id": f"fb:{fb.id}",
                            "type": "feedback",
                            "label": f"{fb.decision.upper()} ({'verified' if fb.is_verified else 'unverified'})",
                            "metadata": {
                                "decision": fb.decision,
                                "reason": fb.reason,
                                "corrected_content": fb.corrected_content,
                                "created_at": fb.created_at.isoformat(),
                            },
                        }
                    )
                    edges.append({"source": f"finding:{fb.finding_id}", "target": f"fb:{fb.id}", "label": "developer_feedback"})

    mem_events = list(
        (
            await db.execute(
                select(MemoryEvent)
                .where(MemoryEvent.workspace_id == workspace_id, MemoryEvent.status == "success")
                .order_by(desc(MemoryEvent.created_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    for me in mem_events:
        nodes.append(
            {
                "id": f"mem:{me.id}",
                "type": "memory_event",
                "label": f"Hindsight {me.event_type}",
                "metadata": {
                    "hindsight_reference": me.hindsight_reference,
                    "payload_summary": me.payload_summary,
                    "created_at": me.created_at.isoformat(),
                },
            }
        )
        if me.review_id:
            edges.append({"source": f"rev:{me.review_id}", "target": f"mem:{me.id}", "label": me.event_type})
        else:
            edges.append({"source": f"ws:{ws.id}", "target": f"mem:{me.id}", "label": me.event_type})

    return {"nodes": nodes, "edges": edges}


async def get_review_risk_radar(db: AsyncSession, workspace_id: uuid.UUID) -> Dict[str, Any]:
    """
    Repository-level risk radar distinguishing verified static-analysis findings
    from AI-generated suggestions. Not a security certification.
    """
    repos = list(
        (await db.execute(select(Repository).where(Repository.workspace_id == workspace_id))).scalars().all()
    )
    conventions = list(
        (await db.execute(select(TeamConvention).where(TeamConvention.workspace_id == workspace_id, TeamConvention.status == "active"))).scalars().all()
    )

    repo_radars: List[Dict[str, Any]] = []
    for repo in repos:
        stmt = (
            select(ReviewFinding)
            .join(Review, ReviewFinding.review_id == Review.id)
            .where(Review.repository_id == repo.id)
        )
        findings = list((await db.execute(stmt)).scalars().all())
        static_counts = defaultdict(int)
        ai_counts = defaultdict(int)
        category_breakdown = defaultdict(lambda: {"static_verified": 0, "ai_suggested": 0})

        for f in findings:
            if f.is_static_verified:
                static_counts[f.severity] += 1
                category_breakdown[f.category]["static_verified"] += 1
            else:
                ai_counts[f.severity] += 1
                category_breakdown[f.category]["ai_suggested"] += 1

        repo_radars.append(
            {
                "repository_id": str(repo.id),
                "repository_name": repo.name,
                "language": repo.language,
                "total_findings": len(findings),
                "static_verified_by_severity": dict(static_counts),
                "ai_suggested_by_severity": dict(ai_counts),
                "by_category": [
                    {"category": k, **v} for k, v in sorted(category_breakdown.items())
                ],
                "applicable_conventions_count": len(
                    [c for c in conventions if c.repository_id is None or c.repository_id == repo.id]
                ),
            }
        )

    return {
        "disclaimer": (
            "Risk overview summarizes static-analysis findings (Ruff/Bandit) separately from AI-generated "
            "recommendations. It is an engineering triage aid and NOT a security certification or guarantee."
        ),
        "repositories": repo_radars,
    }
