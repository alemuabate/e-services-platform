import logging
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_sms(phone_number: str, message: str) -> bool:
    """
    Sends an SMS using Africa's Talking REST API via httpx.
    """
    if settings.AT_API_KEY == "CHANGE_ME" or not settings.AT_API_KEY:
        logger.warning("SMS not sent: AT_API_KEY is not configured. Mocking SMS send: %s -> %s", phone_number, message)
        return True  # Mock success in development if not configured

    url = "https://api.africastalking.com/version1/messaging"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
        "apiKey": settings.AT_API_KEY
    }
    data = {
        "username": settings.AT_USERNAME,
        "to": phone_number,
        "message": message
    }
    if settings.AT_SENDER_ID and settings.AT_SENDER_ID != "CHANGE_ME":
        data["from"] = settings.AT_SENDER_ID

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, headers=headers, data=data)
            
            if resp.status_code in (200, 201):
                resp_json = resp.json()
                recipients = resp_json.get("SMSMessageData", {}).get("Recipients", [])
                for r in recipients:
                    if r.get("status") in ("Success", "Sent"):
                        logger.info("SMS successfully sent to %s via Africa's Talking.", phone_number)
                        return True
                    else:
                        logger.error("SMS failed for %s: %s", phone_number, r.get("status"))
                return False
            else:
                logger.error("Africa's Talking API error: status %d body %s", resp.status_code, resp.text)
                return False
    except Exception as e:
        logger.error("Failed to send SMS to %s: %s", phone_number, e)
        return False
