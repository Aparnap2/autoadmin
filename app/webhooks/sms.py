"""Twilio SMS webhook handler with security and rate limiting."""
from fastapi import APIRouter, Form, Response, Request, HTTPException
from app.models.schemas import DispatcherInput
from app.agents.dispatcher import dispatch_message
from app.agents.receptionist import handle_customer_message
from app.database import update_invoice_status, get_recent_invoices
from app.redis_client import rate_limit_check
from app.config import settings
from twilio.request_validator import RequestValidator
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

# Initialize Twilio request validator
validator = RequestValidator(settings.twilio_auth_token)


def verify_twilio_signature(request: Request, form_data: dict) -> bool:
    """Verify Twilio request signature."""
    signature = request.headers.get('X-Twilio-Signature', '')
    url = str(request.url)
    
    return validator.validate(url, form_data, signature)


@router.post("/webhooks/sms")
async def handle_sms_webhook(
    request: Request,
    From: str = Form(...),
    Body: str = Form(...),
    MessageSid: str = Form(...)
):
    """Handle incoming SMS from Twilio with security and rate limiting."""
    
    # Verify Twilio signature
    form_data = {
        "From": From,
        "Body": Body,
        "MessageSid": MessageSid
    }
    
    if not settings.debug and not verify_twilio_signature(request, form_data):
        logger.warning(f"Invalid Twilio signature from {From}")
        raise HTTPException(status_code=403, detail="Invalid signature")
    
    # Rate limiting (10 messages per minute per number)
    if not await rate_limit_check(From, max_requests=10, window=60):
        logger.warning(f"Rate limit exceeded for {From}")
        return Response(
            content="<?xml version='1.0' encoding='UTF-8'?><Response><Message>Too many requests. Please wait a moment.</Message></Response>",
            media_type="application/xml"
        )
    
    try:
        # First, dispatch to determine intent
        dispatch_input = DispatcherInput(
            text=Body,
            channel="sms",
            from_number=From
        )
        
        dispatch_result = await dispatch_message(dispatch_input)
        
        # Route to appropriate agent
        if dispatch_result.next_agent == "receptionist":
            # Handle booking/scheduling
            response = await handle_customer_message(From, Body)
            return Response(
                content=f"<?xml version='1.0' encoding='UTF-8'?><Response><Message>{response}</Message></Response>",
                media_type="application/xml"
            )
        
        elif dispatch_result.next_agent == "bookkeeper":
            # Handle invoice status updates (e.g., "PAID")
            if "PAID" in Body.upper():
                # Find recent invoice and mark as paid
                invoices = await get_recent_invoices(limit=1)
                
                if invoices:
                    invoice = invoices[0]
                    await update_invoice_status(invoice["id"], "paid")
                    response_text = f"✅ Marked invoice from {invoice['vendor_name']} as paid."
                else:
                    response_text = "No pending invoices found."
                
                return Response(
                    content=f"<?xml version='1.0' encoding='UTF-8'?><Response><Message>{response_text}</Message></Response>",
                    media_type="application/xml"
                )
        
        # Default: no response needed
        return Response(
            content="<?xml version='1.0' encoding='UTF-8'?><Response></Response>",
            media_type="application/xml"
        )
    
    except Exception as e:
        logger.error(f"SMS webhook error: {e}")
        return Response(
            content="<?xml version='1.0' encoding='UTF-8'?><Response><Message>Sorry, something went wrong. Please try again.</Message></Response>",
            media_type="application/xml"
        )
