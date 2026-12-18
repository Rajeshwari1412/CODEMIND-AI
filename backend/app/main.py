import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes import (
    admin_users,
    analytics,
    auth,
    feedback,
    invitations,
    memory,
    repositories,
    reviews,
    team_dna,
    workspaces,
)
from app.core.config import get_settings
from app.core.logging_config import configure_logging, safe_error_message
from app.core.rate_limit import limiter
from app.db.session import AsyncSessionLocal, get_db
from app.services.rbac_service import ensure_rbac_seeded

settings = get_settings()
configure_logging(debug=settings.DEBUG)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s (%s)", settings.APP_NAME, settings.APP_ENV)
    if settings.APP_ENV.lower() == "production" and (
        settings.SECRET_KEY.startswith("change-me") or len(settings.SECRET_KEY.strip()) < 32
    ):
        raise RuntimeError(
            "SECRET_KEY must be set to at least 32 random characters when APP_ENV=production."
        )
    try:
        async with AsyncSessionLocal() as db:
            await ensure_rbac_seeded(db)
            await db.commit()
    except Exception as exc:
        logger.warning("Startup RBAC seed skipped: %s", safe_error_message(exc))
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Persistent-Memory-Powered Intelligent Code Review Agent backed by Hindsight & FastAPI",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    safe_msg = safe_error_message(exc, "Internal server error")
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, safe_msg)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected internal error occurred."},
    )


@app.get("/api/health", tags=["Health"])
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    db_ok = False
    try:
        await asyncio.wait_for(db.execute(text("SELECT 1")), timeout=2.0)
        db_ok = True
    except Exception as exc:
        logger.warning("Health check DB probe failed: %s", safe_error_message(exc))

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "database_connected": db_ok,
        "hindsight_configured": settings.is_hindsight_configured,
        "hindsight_base_url": settings.HINDSIGHT_BASE_URL,
        "llm_configured": settings.is_llm_configured,
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.LLM_MODEL,
    }


app.include_router(auth.router, prefix="/api")
app.include_router(admin_users.router, prefix="/api")
app.include_router(invitations.router, prefix="/api")
app.include_router(workspaces.router, prefix="/api")
app.include_router(repositories.router, prefix="/api")
app.include_router(reviews.router, prefix="/api")
app.include_router(feedback.router, prefix="/api")
app.include_router(memory.router, prefix="/api")
app.include_router(team_dna.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
