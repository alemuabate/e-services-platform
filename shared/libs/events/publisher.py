"""
RabbitMQ event publisher — shared async AMQP event publisher
for all microservices to push audit and domain events.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any
from uuid import UUID

import aio_pika

logger = logging.getLogger(__name__)


class EventPublisher:
    """
    Async RabbitMQ publisher.

    Usage:
        publisher = EventPublisher(url="amqp://user:pass@rabbitmq:5672/")
        await publisher.connect()
        await publisher.publish("audit.events", event_data)
        await publisher.close()
    """

    def __init__(self, url: str):
        self._url = url
        self._connection: aio_pika.abc.AbstractConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(self._url)
        self._channel = await self._connection.channel()
        logger.info("EventPublisher connected to RabbitMQ")

    async def close(self) -> None:
        if self._connection:
            await self._connection.close()

    async def publish(
        self,
        routing_key: str,
        payload: dict[str, Any],
        exchange: str = "",
        persistent: bool = True,
    ) -> None:
        """
        Publish a message to the given routing_key.

        Args:
            routing_key: Queue name or routing key
            payload: JSON-serialisable dict
            exchange: Exchange name (default = default exchange)
            persistent: Whether message survives broker restart
        """
        if self._channel is None:
            raise RuntimeError("EventPublisher not connected. Call connect() first.")

        body = json.dumps(payload, default=self._json_serializer).encode()
        delivery_mode = (
            aio_pika.DeliveryMode.PERSISTENT if persistent else aio_pika.DeliveryMode.NOT_PERSISTENT
        )
        message = aio_pika.Message(body=body, delivery_mode=delivery_mode)

        if exchange:
            exch = await self._channel.get_exchange(exchange)
            await exch.publish(message, routing_key=routing_key)
        else:
            await self._channel.default_exchange.publish(message, routing_key=routing_key)

        logger.debug("Published event to '%s': %s", routing_key, payload)

    @staticmethod
    def _json_serializer(obj: Any) -> str:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, UUID):
            return str(obj)
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


class AuditEventPublisher(EventPublisher):
    """Specialised publisher for audit events."""

    AUDIT_QUEUE = "audit.events"

    async def publish_audit(
        self,
        service: str,
        action: str,
        resource_type: str,
        actor_id: str | None = None,
        resource_id: str | None = None,
        old_value: dict | None = None,
        new_value: dict | None = None,
        ip_address: str | None = None,
        status: str = "success",
        metadata: dict | None = None,
    ) -> None:
        payload = {
            "service": service,
            "actor_id": actor_id,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "old_value": old_value,
            "new_value": new_value,
            "ip_address": ip_address,
            "status": status,
            "metadata": metadata or {},
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.publish(self.AUDIT_QUEUE, payload)
