"""
Audit Service — RabbitMQ Event Consumer
Listens on the audit queue and persists events to the database.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

import aio_pika

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.audit_log import AuditLog

logger = logging.getLogger(__name__)


async def start_consumer() -> None:
    """Connect to RabbitMQ and start consuming audit events."""
    while True:
        try:
            connection = await aio_pika.connect_robust(settings.AUDIT_RABBITMQ_URL)
            async with connection:
                channel = await connection.channel()
                await channel.set_qos(prefetch_count=10)

                queue = await channel.declare_queue(
                    settings.AUDIT_QUEUE,
                    durable=True,
                )

                logger.info("Audit consumer ready. Listening on queue: %s", settings.AUDIT_QUEUE)

                async with queue.iterator() as messages:
                    async for message in messages:
                        async with message.process():
                            try:
                                await _process_message(message.body)
                            except Exception as e:
                                logger.error("Failed to process audit message: %s", e)

        except Exception as e:
            logger.error("Audit consumer connection error: %s. Retrying in 5s...", e)
            import asyncio
            await asyncio.sleep(5)


async def _process_message(body: bytes) -> None:
    """Deserialise and persist an audit event."""
    data = json.loads(body)

    log = AuditLog(
        service=data.get("service", "unknown"),
        actor_id=data.get("actor_id"),
        actor_type=data.get("actor_type", "user"),
        action=data.get("action", ""),
        resource_type=data.get("resource_type", ""),
        resource_id=data.get("resource_id"),
        old_value=data.get("old_value"),
        new_value=data.get("new_value"),
        ip_address=data.get("ip_address"),
        user_agent=data.get("user_agent"),
        status=data.get("status", "success"),
        metadata_=data.get("metadata"),
        timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow(),
    )

    async with AsyncSessionLocal() as db:
        db.add(log)
        await db.commit()

    logger.debug("Persisted audit event: %s / %s", log.action, log.resource_type)
