"""
Request logging middleware for audit trail and monitoring.
Logs all HTTP requests with timing and status information.
"""
import json
import logging
import time
from datetime import datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger(__name__)


class RequestLoggerMiddleware(BaseHTTPMiddleware):
    """
    Logs all incoming requests with response status and latency.
    Used for monitoring, debugging, and audit trails.
    """

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()

        # Get request info
        request_id = request.headers.get("X-Request-ID", "unknown")
        user_id = request.headers.get("X-User-ID", "anonymous")
        method = request.method
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"

        # Process request
        response = await call_next(request)

        # Calculate latency
        process_time = time.time() - start_time

        # Log as structured JSON
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": request_id,
            "user_id": user_id,
            "method": method,
            "path": path,
            "status": response.status_code,
            "latency_ms": round(process_time * 1000, 2),
            "client_ip": client_ip,
        }

        # Log at appropriate level based on status
        if response.status_code >= 500:
            logger.error(json.dumps(log_data))
        elif response.status_code >= 400:
            logger.warning(json.dumps(log_data))
        else:
            logger.info(json.dumps(log_data))

        return response
