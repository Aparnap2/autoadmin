"""Dispatcher Agent - Routes incoming messages to appropriate sub-agents."""
from typing import TypedDict, Literal
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from app.config import settings
from app.models.schemas import DispatcherInput, DispatcherOutput
import json

# Initialize LLM for intent classification
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=settings.openai_api_key,
    temperature=0
)


class DispatcherState(TypedDict):
    """State for dispatcher workflow."""
    input_text: str
    channel: str
    from_number: str
    from_email: str
    intent: str
    confidence: float
    next_agent: str
    extracted_data: dict


async def classify_intent(state: DispatcherState) -> DispatcherState:
    """Classify the intent of incoming message."""
    
    system_prompt = f"""You are an intent classifier for {settings.business_name}, a blue-collar service business.

Classify the intent into ONE of these categories:
- NEW_JOB_REQUEST: Customer wants to book a service/appointment
- RESCHEDULE: Customer wants to change an existing appointment
- INVOICE_RECEIVED: This is an invoice/bill from a vendor (usually via email)
- SPAM: Spam, marketing, or irrelevant message
- UNKNOWN: Cannot determine intent

Return ONLY a JSON object with:
{{
    "intent": "NEW_JOB_REQUEST|RESCHEDULE|INVOICE_RECEIVED|SPAM|UNKNOWN",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}"""

    user_message = f"""Channel: {state['channel']}
From: {state.get('from_number') or state.get('from_email')}
Message: {state['input_text']}"""

    try:
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ])
        
        # Parse JSON response
        result = json.loads(response.content.strip().replace("```json", "").replace("```", ""))
        
        state["intent"] = result["intent"]
        state["confidence"] = result["confidence"]
        
    except Exception as e:
        # Fallback to UNKNOWN
        state["intent"] = "UNKNOWN"
        state["confidence"] = 0.0
    
    return state


async def route_to_agent(state: DispatcherState) -> DispatcherState:
    """Determine which agent should handle this."""
    
    intent_to_agent = {
        "NEW_JOB_REQUEST": "receptionist",
        "RESCHEDULE": "receptionist",
        "INVOICE_RECEIVED": "bookkeeper",
        "SPAM": "none",
        "UNKNOWN": "none"
    }
    
    state["next_agent"] = intent_to_agent.get(state["intent"], "none")
    return state


# Build the dispatcher graph
def create_dispatcher_graph():
    """Create the dispatcher state graph."""
    
    workflow = StateGraph(DispatcherState)
    
    # Add nodes
    workflow.add_node("classify", classify_intent)
    workflow.add_node("route", route_to_agent)
    
    # Add edges
    workflow.add_edge(START, "classify")
    workflow.add_edge("classify", "route")
    workflow.add_edge("route", END)
    
    return workflow.compile()


# Global dispatcher instance
dispatcher_graph = create_dispatcher_graph()


async def dispatch_message(input_data: DispatcherInput) -> DispatcherOutput:
    """Main entry point for dispatcher."""
    
    state = {
        "input_text": input_data.text,
        "channel": input_data.channel,
        "from_number": input_data.from_number or "",
        "from_email": input_data.from_email or "",
        "intent": "",
        "confidence": 0.0,
        "next_agent": "",
        "extracted_data": {}
    }
    
    result = await dispatcher_graph.ainvoke(state)
    
    return DispatcherOutput(
        intent=result["intent"],
        confidence=result["confidence"],
        next_agent=result["next_agent"],
        extracted_data=result.get("extracted_data")
    )
