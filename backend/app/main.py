import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.auth_routes import auth_router
from app.api.routes import router
from app.core.config import get_settings
from app.core.limiter import configure_limiter, limiter
from app.services.ml_service import ml_service
from app.services.token_cleanup import periodic_token_cleanup_loop

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    # Strictly enforce Redis rate-limit storage in production (no silent fallback)
    configure_limiter(limiter, settings, verify_connection=True)

    ml_service._artifact_filename = settings.model_artifact
    ml_service._expected_version = settings.expected_model_version
    ml_service.load()

    cleanup_task: asyncio.Task | None = None
    if settings.token_cleanup_enabled:
        cleanup_task = asyncio.create_task(
            periodic_token_cleanup_loop(settings.token_cleanup_interval_minutes)
        )
    try:
        yield
    finally:
        if cleanup_task is not None:
            cleanup_task.cancel()
            try:
                await cleanup_task
            except asyncio.CancelledError:
                pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "CYVORA Sprint 3 API — PostgreSQL persistence, bcrypt/JWT authentication, "
            "and trained TF-IDF + Logistic Regression scam detection."
        ),
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    app.include_router(auth_router)
    app.include_router(router)

    @app.get("/", tags=["System"])
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "tagline": "Think Smart. Stay Secure.",
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
