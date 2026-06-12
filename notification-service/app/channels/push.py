import logging
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_push(token: str, title: str, body: str, data: dict | None = None) -> bool:
    """
    Sends a push notification via Firebase Cloud Messaging (FCM) legacy HTTP API.
    """
    if settings.FCM_SERVER_KEY == "CHANGE_ME" or not settings.FCM_SERVER_KEY:
        logger.warning("Push not sent: FCM_SERVER_KEY is not configured. Mocking Push: %s -> %s: %s", token, title, body)
        return True  # Mock success in development

    url = "https://fcm.googleapis.com/fcm/send"
    headers = {
        "Authorization": f"key={settings.FCM_SERVER_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "to": token,
        "notification": {
            "title": title,
            "body": body,
            "sound": "default"
        },
        "data": data or {}
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                resp_json = resp.json()
                if resp_json.get("success", 0) > 0:
                    logger.info("Push notification sent successfully to %s", token)
                    return True
                else:
                    logger.error("FCM returned failure: %s", resp.text)
                    return False
            else:
                logger.error("FCM API error: status %d body %s", resp.status_code, resp.text)
                return False
    except Exception as e:
        logger.error("Failed to send push notification to %s: %s", token, e)
        return False
