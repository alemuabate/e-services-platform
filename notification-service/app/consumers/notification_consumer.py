"""
Notification Service — RabbitMQ Consumer
Routes incoming notification events to the correct channel (email/SMS/push).
"""
from __future__ import annotations

import json
import logging

import aio_pika

from app.channels.email import send_email
from app.channels.sms import send_sms
from app.channels.push import send_push
from app.core.config import settings

logger = logging.getLogger(__name__)


async def start_notification_consumer() -> None:
    """Connect to RabbitMQ and start processing notification events."""
    while True:
        try:
            connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
            async with connection:
                channel = await connection.channel()
                await channel.set_qos(prefetch_count=5)

                queue = await channel.declare_queue(settings.NOTIFICATION_QUEUE, durable=True)
                logger.info("Notification consumer ready on queue: %s", settings.NOTIFICATION_QUEUE)

                async with queue.iterator() as messages:
                    async for message in messages:
                        async with message.process():
                            try:
                                await _route_notification(json.loads(message.body))
                            except Exception as e:
                                logger.error("Notification processing error: %s", e)
        except Exception as e:
            logger.error("Notification consumer error: %s. Retrying...", e)
            import asyncio
            await asyncio.sleep(5)


async def _route_notification(data: dict) -> None:
    """Route a notification payload to the correct channel(s)."""
    channel = data.get("channel", "email")
    channels = data.get("channels", [channel])

    for ch in channels:
        if ch == "email" and data.get("email"):
            await send_email(
                to_email=data["email"],
                subject=data.get("subject", "E-Services Notification"),
                template_name=data.get("template"),
                template_vars=data.get("template_vars", {}),
                html_body=data.get("html_body"),
                text_body=data.get("text_body"),
            )
        elif ch == "sms" and data.get("phone"):
            await send_sms(
                to_phone=data["phone"],
                message=data.get("message", data.get("text_body", "")),
            )
        elif ch == "push" and data.get("device_token"):
            await send_push(
                device_token=data["device_token"],
                title=data.get("subject", "E-Services"),
                body=data.get("message", data.get("text_body", "")),
                data=data.get("push_data"),
            )
        else:
            logger.warning("Unknown notification channel or missing target: %s", ch)
