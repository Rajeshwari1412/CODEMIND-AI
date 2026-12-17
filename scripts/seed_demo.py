"""
Seed demonstration workspace ('Payments Engineering Team') for CodeMind AI.
All generated records are explicitly flagged as demonstration data (is_demo=True).

Usage:
    cd backend
    .venv/Scripts/python.exe ../scripts/seed_demo.py
"""

import asyncio
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
SAMPLE_DIR = ROOT / "sample_data"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.entities import (  # noqa: E402
    Repository,
    ReviewFinding,
    TeamConvention,
    User,
    Workspace,
    WorkspaceMember,
)
from app.schemas.feedback import FeedbackCreate  # noqa: E402
from app.schemas.memory import TeamConventionCreate  # noqa: E402
from app.services.convention_service import create_convention  # noqa: E402
from app.services.feedback_processor import submit_finding_feedback  # noqa: E402
from app.services.hindsight_service import hindsight_service  # noqa: E402
from app.services.memory_policy import build_workspace_bank_id  # noqa: E402
from app.services.review_orchestrator import (  # noqa: E402
    execute_review_pipeline,
    run_memory_replay_comparison,
)


DEMO_CONVENTIONS = [
    (
        "Always use parameterized SQL",
        "Never build SQL queries via string concatenation or f-strings. Use parameterized SQLAlchemy or DB-API placeholders.",
        "security",
    ),
    (
        "Validate API inputs",
        "All FastAPI endpoints must validate request payloads with Pydantic v2 schemas instead of raw dicts.",
        "security",
    ),
    (
        "Never hardcode secrets",
        "Store API keys, webhook secrets, and tokens in environment variables loaded via Settings, never in Python source files.",
        "security",
    ),
    (
        "Use centralized exception handling",
        "Wrap external HTTP or database calls with explicit timeouts and structured error boundaries handled centrally.",
        "error_handling",
    ),
    (
        "Keep business logic separate from API routes",
        "API route handlers should only parse validated inputs and invoke dedicated service modules.",
        "maintainability",
    ),
]


async def get_or_create_user(session, name: str, email: str, password: str) -> User:
    existing = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing:
        return existing
    user = User(name=name, email=email, password_hash=hash_password(password))
    session.add(user)
    await session.flush()
    return user


async def seed() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        admin = await get_or_create_user(
            session, "Maya Chen (Demo Admin)", "admin@payments-demo.com", "DemoPass123!"
        )
        reviewer = await get_or_create_user(
            session, "Liam Patel (Demo Reviewer)", "reviewer@payments-demo.com", "DemoPass123!"
        )
        dev = await get_or_create_user(
            session, "Jordan Brooks (Demo Developer)", "dev@payments-demo.com", "DemoPass123!"
        )

        ws = (
            await session.execute(
                select(Workspace).where(Workspace.name == "Payments Engineering Team")
            )
        ).scalar_one_or_none()

        if ws is None:
            ws_id = uuid.uuid4()
            bank_id = build_workspace_bank_id(ws_id)
            ws = Workspace(
                id=ws_id,
                name="Payments Engineering Team",
                description="[DEMO WORKSPACE] Demonstration workspace showcasing Hindsight persistent code-review memory.",
                hindsight_bank_id=bank_id,
            )
            session.add(ws)
            await session.flush()

            session.add_all(
                [
                    WorkspaceMember(workspace_id=ws.id, user_id=admin.id, role="admin"),
                    WorkspaceMember(workspace_id=ws.id, user_id=reviewer.id, role="reviewer"),
                    WorkspaceMember(workspace_id=ws.id, user_id=dev.id, role="developer"),
                ]
            )
            await session.flush()
            await hindsight_service.ensure_bank(
                bank_id=ws.hindsight_bank_id,
                workspace_name=ws.name,
                workspace_id=ws.id,
                db=session,
            )

        repo = (
            await session.execute(
                select(Repository).where(
                    Repository.workspace_id == ws.id, Repository.name == "payments-api"
                )
            )
        ).scalar_one_or_none()

        if repo is None:
            repo = Repository(
                workspace_id=ws.id,
                name="payments-api",
                language="python",
                repository_url="https://github.com/example-demo/payments-api",
            )
            session.add(repo)
            await session.flush()

        existing_convs = (
            await session.execute(
                select(TeamConvention).where(TeamConvention.workspace_id == ws.id)
            )
        ).scalars().all()
        if not existing_convs:
            for title, desc_text, topic in DEMO_CONVENTIONS:
                await create_convention(
                    session,
                    workspace=ws,
                    user_id=admin.id,
                    user_role="admin",
                    payload=TeamConventionCreate(
                        workspace_id=ws.id,
                        repository_id=repo.id,
                        title=title,
                        description=desc_text,
                        topic=topic,
                        language="python",
                        status="active",
                        source="seeded_demo",
                    ),
                    is_demo=True,
                )

        # 1. First Review (SQL concatenation)
        sql_code = (SAMPLE_DIR / "payments_sql_concat.py").read_text(encoding="utf-8")
        review_1 = await execute_review_pipeline(
            session,
            workspace=ws,
            repository=repo,
            user_id=dev.id,
            code=sql_code,
            file_name="payments_sql_concat.py",
            submission_type="snippet",
            use_memory=True,
            is_demo=True,
        )

        findings_1 = (
            await session.execute(
                select(ReviewFinding).where(ReviewFinding.review_id == review_1.id)
            )
        ).scalars().all()
        if findings_1:
            await submit_finding_feedback(
                session,
                finding=findings_1[0],
                review=review_1,
                repository=repo,
                workspace=ws,
                user_id=reviewer.id,
                user_role="reviewer",
                payload=FeedbackCreate(
                    finding_id=findings_1[0].id,
                    decision="accepted",
                    reason="DEMO: Confirmed — payments-api strictly requires parameterized SQL queries.",
                    mark_verified=True,
                ),
            )

        # 2. Fresh Review Request (missing validation) + Replay Lab comparison
        val_code = (SAMPLE_DIR / "payments_missing_validation.py").read_text(encoding="utf-8")
        review_2 = await execute_review_pipeline(
            session,
            workspace=ws,
            repository=repo,
            user_id=dev.id,
            code=val_code,
            file_name="payments_missing_validation.py",
            submission_type="snippet",
            use_memory=True,
            is_demo=True,
        )
        await run_memory_replay_comparison(
            session,
            review=review_2,
            workspace=ws,
            repository=repo,
            user_id=reviewer.id,
        )

        await session.commit()
        print("=== CodeMind AI Demo Workspace Seeded ===")
        print(f"Workspace: {ws.name} (ID: {ws.id})")
        print(f"Hindsight Bank ID: {ws.hindsight_bank_id}")
        print(f"Repository: {repo.name} (ID: {repo.id})")
        print("Demo Accounts (Password: DemoPass123!):")
        print("  Admin:     admin@payments-demo.com")
        print("  Reviewer:  reviewer@payments-demo.com")
        print("  Developer: dev@payments-demo.com")
        print(f"Seeded Reviews: {review_1.id}, {review_2.id}")


if __name__ == "__main__":
    asyncio.run(seed())
