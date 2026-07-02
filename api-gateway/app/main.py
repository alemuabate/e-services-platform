"""
API Gateway — FastAPI Sidecar
Forward-auth validation, rate limiting, request logging, and service health aggregation.
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.core.config import settings
from app.middleware.rate_limiter import RateLimitMiddleware
from app.middleware.request_logger import RequestLoggerMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware

logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger(__name__)

_redis: Redis | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _redis
    _redis = Redis.from_url(settings.GATEWAY_REDIS_URL, decode_responses=True)
    await _redis.ping()
    logger.info("API Gateway started. Redis connected.")
    yield
    if _redis:
        await _redis.aclose()


app = FastAPI(
    title="E-Services API Gateway",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/gateway/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/gateway/redoc" if settings.ENVIRONMENT != "production" else None,
)

# ── Security Middleware (order matters) ──────────────────────────────────────
# 1. Security headers on all responses
app.add_middleware(SecurityHeadersMiddleware)

# 2. Rate limiting per user/IP
app.add_middleware(
    RateLimitMiddleware,
    redis_url=settings.GATEWAY_REDIS_URL,
    max_requests=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
)

# 3. Request logging for audit trail
app.add_middleware(RequestLoggerMiddleware)

# 4. CORS (explicit origins and methods only)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=settings.ALLOWED_HEADERS,
    expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
    max_age=3600,
)


@app.get("/health", tags=["Health"])
async def health():
    """Liveness probe — accessible internally only (configure firewall)."""
    return {"status": "ok", "service": "api-gateway"}


@app.get("/gateway/health/services", tags=["Health"])
async def services_health():
    """Aggregate health check across all downstream services."""
    import httpx

    service_map = {
        "identity-service": f"http://identity-service:{settings.IDENTITY_SERVICE_PORT}/health",
        "audit-service": f"http://audit-service:{settings.AUDIT_SERVICE_PORT}/health",
        "service-registry": f"http://service-registry:{settings.REGISTRY_SERVICE_PORT}/health",
        "application-engine": f"http://application-engine:{settings.APPLICATION_ENGINE_PORT}/health",
        "notification-service": f"http://notification-service:{settings.NOTIFICATION_SERVICE_PORT}/health",
        "document-service": f"http://document-service:{settings.DOCUMENT_SERVICE_PORT}/health",
    }

    results = {}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, url in service_map.items():
            try:
                resp = await client.get(url)
                results[name] = "healthy" if resp.status_code == 200 else "degraded"
            except Exception:
                results[name] = "unreachable"

    overall = "healthy" if all(v == "healthy" for v in results.values()) else "degraded"
    return {"overall": overall, "services": results}


@app.post("/gateway/auth/verify", tags=["Forward Auth"])
async def verify_token(request: Request):
    """
    Forward-auth endpoint used by Traefik to validate JWT on every request.
    Returns 200 if valid, 401 otherwise.
    """
    from app.middleware.auth_verify import verify_bearer_token

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"error": "Missing Bearer token"})

    token = auth_header[7:]
    result = await verify_bearer_token(token)

    if not result["valid"]:
        return JSONResponse(status_code=401, content={"error": result.get("error", "Invalid token")})

    return JSONResponse(
        status_code=200,
        content={"user_id": result["user_id"], "roles": result["roles"]},
    )
