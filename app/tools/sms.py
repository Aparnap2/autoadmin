"""Twilio SMS sending tool."""
from twilio.rest import Client
from app.config import settings

# Initialize Twilio client
twilio_client = Client(settings.twilio_account_sid, settings.twilio_auth_token)


async def send_sms(to: str, message: str) -> dict:
    """Send SMS via Twilio."""
    try:
        msg = twilio_client.messages.create(
            body=message,
            from_=settings.twilio_phone_number,
            to=to
        )
        return {
            "success": True,
            "message_sid": msg.sid,
            "status": msg.status
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


async def send_owner_notification(message: str) -> dict:
    """Send notification to business owner."""
    return await send_sms(settings.business_owner_phone, message)
