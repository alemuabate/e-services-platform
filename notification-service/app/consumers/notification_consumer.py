import asyncio
import json
import logging
from datetime import datetime, timezone
import aio_pika
from jinja2 import Template
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.notification import NotificationTemplate, NotificationLog
from app.channels.email import send_email
from app.channels.sms import send_sms
from app.channels.push import send_push

logger = logging.getLogger(__name__)


class NotificationConsumer:
    def __init__(self):
        self.connection = None
        self.channel = None
        self.queue = None
        self.loop_task = None

    async def start(self):
        self.loop_task = asyncio.create_task(self._consume_loop())
        logger.info("NotificationConsumer background loop started.")

    async def stop(self):
        if self.loop_task:
            self.loop_task.cancel()
            try:
                await self.loop_task
            except asyncio.CancelledError:
                pass
        if self.connection and not self.connection.is_closed:
            await self.connection.close()
        logger.info("NotificationConsumer stopped.")

    async def _consume_loop(self):
        while True:
            try:
                logger.info("Connecting to RabbitMQ at %s", settings.RABBITMQ_URL)
                self.connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
                self.channel = await self.connection.channel()
                await self.channel.set_qos(prefetch_count=10)
                
                self.queue = await self.channel.declare_queue(
                    settings.NOTIFICATION_QUEUE,
                    durable=True
                )
                
                logger.info("NotificationConsumer listening on queue '%s'", settings.NOTIFICATION_QUEUE)
                
                async with self.queue.iterator() as queue_iter:
                    async for message in queue_iter:
                        async with message.process():
                            try:
                                await self._process_message(message.body)
                            except Exception as e:
                                logger.error("Failed to process notification message: %s", e)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Error in notification queue consume loop, retrying in 5 seconds: %s", e)
                await asyncio.sleep(5)

    async def _process_message(self, body: bytes):
        payload = json.loads(body.decode())
        recipient = payload.get("recipient")
        channel = payload.get("channel", "").upper()
        template_code = payload.get("template_code")
        template_vars = payload.get("template_vars", {})
        
        subject = payload.get("subject")
        body_content = payload.get("body")

        if not recipient or not channel:
            logger.error("Invalid notification payload: missing recipient or channel: %s", payload)
            return

        logger.info("Processing notification for %s via %s", recipient, channel)

        async with AsyncSessionLocal() as db:
            # 1. Template Rendering (if code is provided)
            if template_code:
                stmt = select(NotificationTemplate).where(NotificationTemplate.code == template_code)
                res = await db.execute(stmt)
                template_obj = res.scalar_one_or_none()
                
                if template_obj:
                    if not subject:
                        subject = template_obj.subject
                    
                    try:
                        template = Template(template_obj.body_template)
                        body_content = template.render(**template_vars)
                    except Exception as te:
                        logger.error("Jinja2 template rendering failed: %s", te)
                        body_content = f"[Template Render Failed] Vars: {template_vars}"
                else:
                    logger.error("Notification template '%s' not found.", template_code)
                    body_content = body_content or f"[Template Missing] Vars: {template_vars}"

            subject = subject or "Notification"
            body_content = body_content or ""

            # 2. Insert PENDING log entry
            log_entry = NotificationLog(
                recipient=recipient,
                channel=channel,
                subject=subject,
                body=body_content,
                status="PENDING"
            )
            db.add(log_entry)
            await db.flush()

            # 3. Deliver notification
            success = False
            error_msg = None
            try:
                if channel == "EMAIL":
                    success = await send_email(recipient, subject, body_content)
                elif channel == "SMS":
                    success = await send_sms(recipient, body_content)
                elif channel == "PUSH":
                    # Title is optionally configured in template subject or vars
                    title = subject or template_vars.get("title", "Update")
                    success = await send_push(recipient, title, body_content)
                else:
                    error_msg = f"Unsupported notification channel: {channel}"
                    logger.error(error_msg)
            except Exception as de:
                error_msg = str(de)
                logger.error("Notification delivery error: %s", de)

            # 4. Update log entry with outcome
            log_entry.status = "SENT" if success else "FAILED"
            log_entry.error_message = error_msg
            log_entry.sent_at = datetime.now(tz=timezone.utc)
            
            await db.commit()
            logger.info("Notification status for %s is now %s", recipient, log_entry.status)


notification_consumer = NotificationConsumer()
