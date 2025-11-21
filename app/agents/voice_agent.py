"""LiveKit Voice Agent with Groq for real-time conversations."""
import asyncio
from livekit import rtc
from livekit.agents import (
    AutoSubscribe,
    JobContext,
    WorkerOptions,
    cli,
    llm,
)
from livekit.agents.pipeline import VoicePipelineAgent
from livekit.plugins import deepgram, openai, silero
from app.config import settings
from app.agents.receptionist import handle_customer_message
from app.redis_client import set_conversation_state, get_conversation_state
import logging

logger = logging.getLogger(__name__)


async def entrypoint(ctx: JobContext):
    """LiveKit agent entrypoint for voice calls."""
    
    # Initialize components
    initial_ctx = llm.ChatContext().append(
        role="system",
        text=(
            f"You are a friendly receptionist for {settings.business_name}. "
            "Your job is to help customers book appointments. "
            "Ask for: 1) What service they need, 2) Their address, 3) Preferred time. "
            "Keep responses brief and conversational. "
            "Once you have all information, confirm the booking."
        ),
    )
    
    # Connect to room
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    
    # Get participant
    participant = await ctx.wait_for_participant()
    
    # Extract phone number from participant metadata
    phone_number = participant.metadata or participant.identity
    
    logger.info(f"Voice call started for {phone_number}")
    
    # Check conversation state
    conv_state = await get_conversation_state(phone_number)
    if conv_state:
        # Resume conversation
        initial_ctx.append(
            role="system",
            text=f"Previous conversation context: {conv_state.get('summary', '')}"
        )
    
    # Create voice pipeline agent
    agent = VoicePipelineAgent(
        vad=silero.VAD.load(),  # Voice Activity Detection
        stt=deepgram.STT(),  # Speech-to-Text
        llm=openai.LLM(
            model="gpt-4o-mini",
            temperature=0.7,
        ),
        tts=openai.TTS(voice="alloy"),  # Text-to-Speech
        chat_ctx=initial_ctx,
    )
    
    # Handle function calls from LLM
    @agent.on("function_calls_finished")
    async def on_function_calls_finished(called_functions):
        """Handle when LLM calls functions."""
        logger.info(f"Functions called: {[f.function_info.name for f in called_functions]}")
    
    # Track conversation
    @agent.on("user_speech_committed")
    async def on_user_speech(msg: llm.ChatMessage):
        """Save user speech to conversation state."""
        conv_state = await get_conversation_state(phone_number) or {}
        messages = conv_state.get("messages", [])
        messages.append({"role": "user", "content": msg.content})
        conv_state["messages"] = messages[-10:]  # Keep last 10 messages
        await set_conversation_state(phone_number, conv_state, ttl=1800)
    
    @agent.on("agent_speech_committed")
    async def on_agent_speech(msg: llm.ChatMessage):
        """Save agent speech to conversation state."""
        conv_state = await get_conversation_state(phone_number) or {}
        messages = conv_state.get("messages", [])
        messages.append({"role": "assistant", "content": msg.content})
        conv_state["messages"] = messages[-10:]
        await set_conversation_state(phone_number, conv_state, ttl=1800)
    
    # Start the agent
    agent.start(ctx.room, participant)
    
    # Initial greeting
    await agent.say(
        f"Hi! Thanks for calling {settings.business_name}. How can I help you today?",
        allow_interruptions=True
    )
    
    # Keep agent running
    await agent.aclose()


# Worker options for LiveKit
def create_voice_worker():
    """Create LiveKit worker for voice agents."""
    return WorkerOptions(
        entrypoint_fnc=entrypoint,
        api_key=settings.livekit_api_key,
        api_secret=settings.livekit_api_secret,
        ws_url=settings.livekit_url,
    )


# CLI entry point for running the worker
if __name__ == "__main__":
    cli.run_app(create_voice_worker())
