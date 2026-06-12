import asyncio
import json
import logging
import aio_pika
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.audit_log import AuditLog

logger = logging.getLogger(__name__)


class AuditEventConsumer:
    def __init__(self):
        self.connection = None
        self.channel = None
        self.queue = None
        self.loop_task = None

    async def start(self):
        """Start the background consumer task."""
        self.loop_task = asyncio.create_task(self._consume_loop())
        logger.info("AuditEventConsumer loop task created.")

    async def stop(self):
        """Stop consumption and close connections."""
        if self.loop_task:
            self.loop_task.cancel()
            try:
                await self.loop_task
            except asyncio.CancelledError:
                pass
        if self.connection and not self.connection.is_closed:
            await self.connection.close()
        logger.info("AuditEventConsumer stopped.")

    async def _consume_loop(self):
        while True:
            try:
                logger.info("Connecting to RabbitMQ at %s", settings.RABBITMQ_URL)
                self.connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
                self.channel = await self.connection.channel()
                
                # Prefetch count for fair dispatch
                await self.channel.set_qos(prefetch_count=10)
                
                # Declare the queue (durable, matching publisher settings)
                self.queue = await self.channel.declare_queue(
                    settings.AUDIT_QUEUE,
                    durable=True
                )
                
                logger.info("AuditEventConsumer connected and listening on queue '%s'", settings.AUDIT_QUEUE)
                
                async with self.queue.iterator() as queue_iter:
                    async for message in queue_iter:
                        async with message.process():
                            try:
                                await self._process_message(message.body)
                            except Exception as e:
                                logger.error("Failed to process message: %s", e)
                                # Message is automatically rejected and not re-queued because we exited block
                                # Or we can manually reject it without requeuing if it's a corrupted payload
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Error in RabbitMQ consume loop, retrying in 5 seconds: %s", e)
                await asyncio.sleep(5)

    async def _process_message(self, body: bytes):
        payload = json.loads(body.decode())
        logger.info("Received audit event: %s", payload.get("action"))

        # Map fields to AuditLog model
        # The payload timestamp can be parsed if needed, or we use datetime.utcnow()
        timestamp = datetime_from_iso(payload.get("timestamp"))

        async with AsyncSessionLocal() as db:
            log_entry = AuditLog(
                service=payload.get("service", "unknown"),
                actor_id=payload.get("actor_id"),
                actor_type=payload.get("actor_type", "user"),
                action=payload.get("action", "unknown"),
                resource_type=payload.get("resource_type", "unknown"),
                resource_id=payload.get("resource_id"),
                old_value=payload.get("old_value"),
                new_value=payload.get("new_value"),
                ip_address=payload.get("ip_address"),
                user_agent=payload.get("user_agent"),
                status=payload.get("status", "success"),
                metadata_fields=payload.get("metadata", {}),
            )
            if timestamp:
                log_entry.timestamp = timestamp
            
            db.add(log_entry)
            await db.commit()
            logger.debug("Successfully saved audit log for %s", log_entry.action)


def datetime_from_iso(iso_str: str | None) -> datetime | None:
    if not iso_str:
        return None
    try:
        # standard python iso parsing handles Z and offset
        # replacing Z with +00:00 to support fromisoformat in Python 3.10/3.11
        if iso_str.endswith("Z"):
            iso_str = iso_str[:-1] + "+00:00"
        return datetime.fromisoformat(iso_str)
    except Exception:
        return None


audit_consumer = AuditEventConsumer()
