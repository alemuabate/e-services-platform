"""
Identity Service — Application Entry Point
Full production setup: lifespan, middleware, exception handlers, OpenAPI metadata.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.api.router import router
from app.core.config import settings
from app.core.exceptions import AppException
from app.core.jwt import set_redis_client
from app.services.pki.pki_service import pki_service

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    logger.info("Starting %s (env=%s)", settings.APP_NAME, settings.ENVIRONMENT)

    # ── Redis ──────────────────────────────────────────────────
    redis = Redis.from_url(settings.IDENTITY_REDIS_URL, decode_responses=True)
    await redis.ping()
    set_redis_client(redis)
    logger.info("Redis connected: %s", settings.IDENTITY_REDIS_URL)

    # ── PKI initialisation ────────────────────────────────────
    pki_service.initialize()

    # ── Database tables (dev only — use Alembic in prod) ─────
    if settings.ENVIRONMENT == "development":
        from app.core.database import init_db
        await init_db()
        logger.info("Database tables created (development mode)")

    yield  # ── Application running ─────────────────────────────

    # ── Cleanup ───────────────────────────────────────────────
    await redis.aclose()
    logger.info("Shutdown complete.")


# ── FastAPI Application ───────────────────────────────────────────────────────

app = FastAPI(
    title="E-Services Identity Platform API",
    description="""
## National Identity & Authentication Platform

Production-grade identity service for the Ethiopian E-Services Platform.

### Features
- **JWT Authentication** (RS256) with refresh token rotation
- **Multi-Factor Authentication** (TOTP/HOTP)
- **Role-Based Access Control** (RBAC)
- **Fayda/eID Integration** (OIDC + PKCE)
- **PKI Certificate Authority** (X.509 v3)
- **Digital Signatures** (RSA-PSS, ECDSA, PAdES PDF)
- **Trust Service Provider** (RFC 3161 timestamps)
""",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
)


# ── Middleware ────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    import uuid
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# ── Exception Handlers ────────────────────────────────────────────────────────

@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred.",
            },
        },
    )


# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(router)


@app.get("/health", tags=["Health"], summary="Service health check")
async def health():
    """Liveness probe endpoint."""
    return {
        "status": "ok",
        "service": settings.SERVICE_NAME,
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0",
    }


@app.get("/", include_in_schema=False)
async def root():
    return {"service": settings.APP_NAME, "docs": "/docs"}
