"""
Notification Service — Push Channel
Firebase Cloud Messaging (FCM) push notification adapter.
"""
from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

FCM_ENDPOINT = "https://fcm.googleapis.com/fcm/send"


async def send_push(
    device_token: str,
    title: str,
    body: str,
    data: dict | None = None,
    image_url: str | None = None,
) -> bool:
    """
    Send a push notification via Firebase Cloud Messaging.

    Args:
        device_token: FCM registration token
        title: Notification title
        body: Notification body text
        data: Optional key-value data payload
        image_url: Optional notification image
    """
    if not settings.FCM_SERVER_KEY:
        logger.warning("FCM_SERVER_KEY not configured. Push notification skipped.")
        return False

    payload: dict = {
        "to": device_token,
        "notification": {
            "title": title,
            "body": body,
        },
    }

    if image_url:
        payload["notification"]["image"] = image_url

    if data:
        payload["data"] = data

    headers = {
        "Authorization": f"key={settings.FCM_SERVER_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(FCM_ENDPOINT, json=payload, headers=headers)
            resp.raise_for_status()
            result = resp.json()
            success = result.get("success", 0) > 0
            if success:
                logger.info("Push notification sent: %s", title)
            else:
                logger.warning("FCM push failed: %s", result)
            return success
    except Exception as e:
        logger.error("Push notification error: %s", e)
        return False
