"""Receptionist Agent - Handles voice/SMS booking and scheduling."""
from typing import TypedDict, Literal
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from app.tools.calendar import get_available_slots, create_calendar_event
from app.tools.sms import send_sms
from app.database import get_or_create_contact, create_job
from app.config import settings
import json


# Initialize LLM
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=settings.openai_api_key,
    temperature=0.3
)


class ReceptionistState(TypedDict):
    """State for receptionist workflow."""
    customer_phone: str
    customer_name: str
    conversation_history: list
    current_message: str
    job_type: str
    address: str
    preferred_time: str
    available_slots: list
    selected_slot: dict
    contact_id: str
    job_id: str
    gcal_event_id: str
    stage: Literal["greeting", "qualify", "schedule", "confirm", "complete"]
    response_message: str


async def qualify_lead(state: ReceptionistState) -> ReceptionistState:
    """Extract job details from customer message."""
    
    system_prompt = f"""You are a friendly receptionist for {settings.business_name}.
Extract information from the customer's message:
- job_type: What service they need (plumbing, HVAC, electrical, etc.)
- address: Service location
- preferred_time: When they want service

Return JSON:
{{
    "job_type": "string or null",
    "address": "string or null", 
    "preferred_time": "string or null",
    "has_all_info": boolean
}}"""

    try:
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=state["current_message"])
        ])
        
        data = json.loads(response.content.strip().replace("```json", "").replace("```", ""))
        
        if data.get("job_type"):
            state["job_type"] = data["job_type"]
        if data.get("address"):
            state["address"] = data["address"]
        if data.get("preferred_time"):
            state["preferred_time"] = data["preferred_time"]
        
        # Move to scheduling if we have enough info
        if data.get("has_all_info"):
            state["stage"] = "schedule"
        else:
            state["stage"] = "qualify"
            
    except Exception:
        state["stage"] = "qualify"
    
    return state


async def check_availability(state: ReceptionistState) -> ReceptionistState:
    """Check calendar for available slots."""
    
    try:
        slots = await get_available_slots(days_ahead=7)
        state["available_slots"] = [
            {
                "start": slot.start_time.isoformat(),
                "formatted": slot.formatted
            }
            for slot in slots[:3]  # Show top 3 slots
        ]
        state["stage"] = "schedule"
    except Exception as e:
        state["available_slots"] = []
        state["response_message"] = "I'm having trouble checking the calendar. Let me have someone call you back."
        state["stage"] = "complete"
    
    return state


async def generate_response(state: ReceptionistState) -> ReceptionistState:
    """Generate appropriate response based on stage."""
    
    stage = state["stage"]
    
    if stage == "greeting":
        state["response_message"] = f"Hi! Thanks for contacting {settings.business_name}. What can I help you with today?"
    
    elif stage == "qualify":
        # Ask for missing information
        missing = []
        if not state.get("job_type"):
            missing.append("what type of service you need")
        if not state.get("address"):
            missing.append("your address")
        
        if missing:
            state["response_message"] = f"I'd be happy to help! Can you tell me {' and '.join(missing)}?"
        else:
            state["stage"] = "schedule"
            return await generate_response(state)
    
    elif stage == "schedule":
        if not state.get("available_slots"):
            await check_availability(state)
        
        slots_text = "\n".join([
            f"{i+1}. {slot['formatted']}"
            for i, slot in enumerate(state["available_slots"])
        ])
        
        state["response_message"] = f"""Great! I have these times available:

{slots_text}

Which works best for you? Just reply with the number."""
    
    elif stage == "confirm":
        slot = state.get("selected_slot", {})
        state["response_message"] = f"""Perfect! You're all set for {slot.get('formatted', 'your appointment')}.

Service: {state.get('job_type', 'Service call')}
Address: {state.get('address', 'Your location')}

We'll send a reminder 24 hours before. See you then!"""
    
    return state


async def book_appointment(state: ReceptionistState) -> ReceptionistState:
    """Create calendar event and database record."""
    
    try:
        # Get or create contact
        contact = await get_or_create_contact(
            phone=state["customer_phone"],
            name=state.get("customer_name")
        )
        state["contact_id"] = contact["id"]
        
        # Parse selected slot
        slot = state["selected_slot"]
        from datetime import datetime
        start_time = datetime.fromisoformat(slot["start"])
        
        # Create calendar event
        cal_result = await create_calendar_event(
            summary=f"{settings.business_name} - {state.get('job_type', 'Service')}",
            description=f"Customer: {state.get('customer_name', 'Unknown')}\nPhone: {state['customer_phone']}\nAddress: {state.get('address', 'TBD')}",
            start_time=start_time
        )
        
        if cal_result["success"]:
            state["gcal_event_id"] = cal_result["event_id"]
            
            # Create job record
            job = await create_job(
                contact_id=contact["id"],
                job_details=f"{state.get('job_type', 'Service')} at {state.get('address', 'TBD')}",
                scheduled_time=start_time.isoformat(),
                gcal_event_id=cal_result["event_id"]
            )
            state["job_id"] = job["id"]
            state["stage"] = "confirm"
        else:
            state["response_message"] = "Sorry, I couldn't book that time. Let me have someone call you back."
            state["stage"] = "complete"
            
    except Exception as e:
        state["response_message"] = f"I encountered an error. Please call us directly at {settings.twilio_phone_number}"
        state["stage"] = "complete"
    
    return state


# Build the receptionist graph
def create_receptionist_graph():
    """Create the receptionist state graph."""
    
    workflow = StateGraph(ReceptionistState)
    
    # Add nodes
    workflow.add_node("qualify", qualify_lead)
    workflow.add_node("check_calendar", check_availability)
    workflow.add_node("respond", generate_response)
    workflow.add_node("book", book_appointment)
    
    # Add edges
    workflow.add_edge(START, "qualify")
    workflow.add_edge("qualify", "respond")
    
    # Conditional: if stage is schedule and slot selected, book it
    def should_book(state: ReceptionistState) -> str:
        if state["stage"] == "schedule" and state.get("selected_slot"):
            return "book"
        return "end"
    
    workflow.add_conditional_edges(
        "respond",
        should_book,
        {"book": "book", "end": END}
    )
    workflow.add_edge("book", "respond")
    
    return workflow.compile()


# Global receptionist instance
receptionist_graph = create_receptionist_graph()


async def handle_customer_message(phone: str, message: str, name: str = None) -> str:
    """Main entry point for receptionist agent."""
    from app.redis_client import get_conversation_state, set_conversation_state
    
    # Get existing conversation state or create new
    existing_state = await get_conversation_state(phone)
    
    if existing_state:
        # Resume conversation
        state = existing_state
        state["current_message"] = message
    else:
        # New conversation
        state = {
            "customer_phone": phone,
            "customer_name": name or "Customer",
            "conversation_history": [],
            "current_message": message,
            "job_type": "",
            "address": "",
            "preferred_time": "",
            "available_slots": [],
            "selected_slot": {},
            "contact_id": "",
            "job_id": "",
            "gcal_event_id": "",
            "stage": "greeting",
            "response_message": ""
        }
    
    result = await receptionist_graph.ainvoke(state)
    
    # Save conversation state
    await set_conversation_state(phone, result, ttl=1800)  # 30 min TTL
    
    # Send response via SMS
    if result.get("response_message"):
        await send_sms(phone, result["response_message"])
    
    return result["response_message"]
