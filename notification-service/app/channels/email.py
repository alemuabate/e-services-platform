"""
Notification Service — Email Channel
Async SMTP email sender with Jinja2 HTML templates.
"""
from __future__ import annotations

import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib
from jinja2 import Environment, PackageLoader, select_autoescape

from app.core.config import settings

logger = logging.getLogger(__name__)

# Jinja2 template environment
try:
    jinja_env = Environment(
        loader=PackageLoader("app", "templates"),
        autoescape=select_autoescape(["html", "xml"]),
    )
except Exception:
    from jinja2 import DictLoader
    jinja_env = Environment(loader=DictLoader({}))


async def send_email(
    to_email: str,
    subject: str,
    template_name: str | None = None,
    template_vars: dict | None = None,
    html_body: str | None = None,
    text_body: str | None = None,
) -> bool:
    """
    Send an email via SMTP.

    Args:
        to_email: Recipient email address
        subject: Email subject
        template_name: Jinja2 template name (e.g. "welcome.html")
        template_vars: Variables to render into the template
        html_body: Raw HTML (used if template_name not given)
        text_body: Plain text fallback
    """
    if template_name:
        try:
            tmpl = jinja_env.get_template(template_name)
            html_body = tmpl.render(**(template_vars or {}))
        except Exception as e:
            logger.warning("Template '%s' not found: %s", template_name, e)
            html_body = html_body or f"<p>{text_body or subject}</p>"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_USERNAME}>"
    msg["To"] = to_email

    if text_body:
        msg.attach(MIMEText(text_body, "plain"))
    if html_body:
        msg.attach(MIMEText(html_body, "html"))

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USERNAME,
            password=settings.SMTP_PASSWORD,
            use_tls=settings.SMTP_USE_TLS,
            start_tls=not settings.SMTP_USE_TLS,
        )
        logger.info("Email sent to %s: %s", to_email, subject)
        return True
    except Exception as e:
        logger.error("Email send failed to %s: %s", to_email, e)
        return False
