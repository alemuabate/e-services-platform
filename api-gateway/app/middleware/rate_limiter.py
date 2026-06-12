"""
Sliding-window rate limiter middleware backed by Redis.
Limits requests per IP address per minute.
"""
from __future__ import annotations

import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from redis.asyncio import Redis


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, redis_url: str, max_requests: int = 120):
        super().__init__(app)
        self._redis_url = redis_url
        self._max = max_requests
        self._redis: Redis | None = None

    async def _get_redis(self) -> Redis:
        if self._redis is None:
            self._redis = Redis.from_url(self._redis_url, decode_responses=True)
        return self._redis

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip rate-limiting for health checks
        if request.url.path in ("/health", "/gateway/health/services"):
            return await call_next(request)

        ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:{ip}"
        now = int(time.time())
        window_start = now - 60  # 1-minute window

        redis = await self._get_redis()
        pipe = redis.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zadd(key, {str(now): now})
        pipe.zcard(key)
        pipe.expire(key, 60)
        _, _, count, _ = await pipe.execute()

        if count > self._max:
            return JSONResponse(
                status_code=429,
                content={"error": "RATE_LIMIT_EXCEEDED", "message": "Too many requests. Slow down."},
                headers={"Retry-After": "60", "X-RateLimit-Limit": str(self._max)},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self._max)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self._max - count))
        return response
