"""Twilio Voice webhook handler with LiveKit integration."""
from fastapi import APIRouter, Form, Response
from app.config import settings
from livekit import api
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/webhooks/voice")
async def handle_voice_webhook(
    CallSid: str = Form(...),
    From: str = Form(...),
    CallStatus: str = Form(...)
):
    """Handle incoming voice call from Twilio.
    
    Creates a LiveKit room and connects the call to our voice agent.
    """
    
    try:
        # Create LiveKit room for this call
        livekit_api = api.LiveKitAPI(
            settings.livekit_url,
            settings.livekit_api_key,
            settings.livekit_api_secret
        )
        
        # Create room
        room_name = f"call-{CallSid}"
        room = await livekit_api.room.create_room(
            api.CreateRoomRequest(name=room_name)
        )
        
        # Generate token for participant
        token = api.AccessToken(
            settings.livekit_api_key,
            settings.livekit_api_secret
        )
        token.with_identity(From).with_name(From).with_metadata(From)
        token.with_grants(api.VideoGrants(
            room_join=True,
            room=room_name,
        ))
        
        participant_token = token.to_jwt()
        
        # TwiML to connect call to LiveKit via WebSocket
        # Note: This requires LiveKit SIP integration or custom bridge
        # For now, fallback to IVR with option to connect to AI agent
        
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say voice="alice">
        Thank you for calling {settings.business_name}. 
        Press 1 to speak with our AI assistant, or press 2 for emergency service.
    </Say>
    <Gather numDigits="1" action="/webhooks/voice/menu?room={room_name}&token={participant_token}" method="POST">
        <Say>Press 1 for AI assistant, 2 for emergency, or hang up to text us.</Say>
    </Gather>
</Response>"""
        
        return Response(content=twiml, media_type="application/xml")
    
    except Exception as e:
        logger.error(f"Voice webhook error: {e}")
        
        # Fallback IVR
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say voice="alice">
        Thank you for calling {settings.business_name}. 
        Please text us at {settings.twilio_phone_number} to book an appointment.
        For emergencies, press 1.
    </Say>
    <Gather numDigits="1" action="/webhooks/voice/menu" method="POST">
        <Say>Press 1 for emergency service.</Say>
    </Gather>
</Response>"""
        
        return Response(content=twiml, media_type="application/xml")


@router.post("/webhooks/voice/menu")
async def handle_voice_menu(
    Digits: str = Form(...),
    room: str = Form(None),
    token: str = Form(None)
):
    """Handle IVR menu selection."""
    
    if Digits == "1" and room and token:
        # Connect to LiveKit AI agent
        # This requires LiveKit SIP bridge or custom WebSocket bridge
        # For production, use LiveKit SIP: https://docs.livekit.io/sip/
        
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>Connecting you to our AI assistant.</Say>
    <Pause length="1"/>
    <Say>I'm sorry, AI voice is being set up. Please text us instead.</Say>
    <Hangup/>
</Response>"""
    
    elif Digits == "2" or Digits == "1":
        # Emergency - forward to owner
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>Connecting you to our emergency line.</Say>
    <Dial>{settings.business_owner_phone}</Dial>
</Response>"""
    
    else:
        twiml = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>Thank you. Please text us to schedule. Goodbye.</Say>
    <Hangup/>
</Response>"""
    
    return Response(content=twiml, media_type="application/xml")


# Note: Full LiveKit voice integration requires:
# 1. LiveKit SIP bridge (https://docs.livekit.io/sip/)
# 2. Or custom WebSocket bridge between Twilio Media Streams and LiveKit
# 3. Running the voice agent worker (app/agents/voice_agent.py)
#
# For v1, we provide the infrastructure but use IVR fallback
# To enable full voice AI:
# 1. Set up LiveKit SIP
# 2. Run: python -m app.agents.voice_agent
# 3. Configure Twilio to use SIP endpoint
