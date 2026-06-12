import asyncio
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.core.config import settings

logger = logging.getLogger(__name__)


def _send_email_sync(to_email: str, subject: str, body: str, is_html: bool = True):
    msg = MIMEMultipart()
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_USERNAME}>"
    msg["To"] = to_email
    msg["Subject"] = subject

    msg.attach(MIMEText(body, "html" if is_html else "plain"))

    try:
        # Connect to SMTP server
        if settings.SMTP_USE_TLS:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
            server.starttls()
        else:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)

        # Login and send
        if settings.SMTP_PASSWORD and settings.SMTP_PASSWORD != "CHANGE_ME":
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            
        server.send_message(msg)
        server.quit()
        logger.info("Email sent to %s successfully.", to_email)
        return True
    except Exception as e:
        logger.error("Failed to send email to %s: %s", to_email, e)
        raise e


async def send_email(to_email: str, subject: str, body: str, is_html: bool = True) -> bool:
    """Send an email asynchronously by offloading to a thread executor."""
    loop = asyncio.get_running_loop()
    try:
        await loop.run_in_executor(None, _send_email_sync, to_email, subject, body, is_html)
        return True
    except Exception:
        return False
