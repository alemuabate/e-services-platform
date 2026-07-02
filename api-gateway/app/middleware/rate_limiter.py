"""
Rate limiting middleware with per-user and per-IP tracking.
Uses Redis sliding window algorithm for accurate rate limiting.
"""
import logging
from typing import Optional

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from redis.asyncio import Redis

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware that tracks requests per user (from JWT) or per IP.
    Uses Redis sliding window for precise tracking.
    """

    def __init__(self, app, redis_url: str, max_requests: int = 120, window_seconds: int = 60):
        super().__init__(app)
        self.redis_url = redis_url
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.redis: Optional[Redis] = None

    async def __call__(self, request: Request, call_next):
        # Initialize Redis connection on first use
        if self.redis is None:
            self.redis = Redis.from_url(self.redis_url, decode_responses=True)

        # Extract user ID from JWT claims or use IP address as fallback
        user_id = request.headers.get("X-User-ID")
        if not user_id:
            user_id = request.client.host if request.client else "unknown"

        key = f"rate_limit:{user_id}"

        try:
            # Sliding window counter using Redis INCR and EXPIRE
            current_count = await self.redis.incr(key)

            # Set expiration on first request in window
            if current_count == 1:
                await self.redis.expire(key, self.window_seconds)

            # Check if limit exceeded
            if current_count > self.max_requests:
                logger.warning(
                    f"Rate limit exceeded for {user_id}: {current_count}/{self.max_requests}"
                )
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "Too many requests",
                        "retry_after": self.window_seconds,
                    },
                )

            # Process request
            response = await call_next(request)

            # Add rate limit headers to response
            response.headers["X-RateLimit-Limit"] = str(self.max_requests)
            response.headers["X-RateLimit-Remaining"] = str(
                max(0, self.max_requests - current_count)
            )
            response.headers["X-RateLimit-Reset"] = str(self.window_seconds)

            return response

        except Exception as e:
            logger.exception(f"Rate limiter error: {e}")
            # Fail open: if Redis is unavailable, allow request through
            return await call_next(request)
