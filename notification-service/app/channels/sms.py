"""
Notification Service — SMS Channel
Africa's Talking SMS adapter for Ethiopian mobile networks.
"""
from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

AT_API_BASE = "https://api.africastalking.com/version1"
AT_SANDBOX_BASE = "https://api.sandbox.africastalking.com/version1"


async def send_sms(
    to_phone: str,
    message: str,
    sender_id: str | None = None,
) -> bool:
    """
    Send an SMS via Africa's Talking API.

    Args:
        to_phone: Recipient phone number in E.164 format (e.g. +251912345678)
        message: SMS body text (max 160 chars per segment)
        sender_id: Override the default sender ID
    """
    base = AT_SANDBOX_BASE if settings.AT_USERNAME == "sandbox" else AT_API_BASE

    payload = {
        "username": settings.AT_USERNAME,
        "to": to_phone,
        "message": message,
        "from": sender_id or settings.AT_SENDER_ID,
    }

    headers = {
        "apiKey": settings.AT_API_KEY,
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(f"{base}/messaging", data=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            recipients = data.get("SMSMessageData", {}).get("Recipients", [])
            success = any(r.get("status") == "Success" for r in recipients)
            if success:
                logger.info("SMS sent to %s", to_phone[-4:] + "****")
            else:
                logger.warning("SMS delivery uncertain for %s: %s", to_phone, data)
            return success
    except Exception as e:
        logger.error("SMS send failed to %s: %s", to_phone, e)
        return False
