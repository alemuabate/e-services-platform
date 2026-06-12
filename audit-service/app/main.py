"""
Audit Service — Application Entry Point
Consumes audit events from RabbitMQ and exposes a search API.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.api.router import router
from app.consumers.event_consumer import start_consumer

logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    import asyncio
    consumer_task = asyncio.create_task(start_consumer())
    logger.info("Audit Service started. Consuming from queue: %s", settings.AUDIT_QUEUE)
    yield
    consumer_task.cancel()


app = FastAPI(title="Audit Logging Service", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "audit-service"}
