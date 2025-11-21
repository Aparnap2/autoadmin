"""Bookkeeper Agent - Processes invoices from email."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.tools.ocr import process_invoice_pdf
from app.tools.sms import send_owner_notification
from app.database import create_invoice
from app.config import settings


class BookkeeperState(TypedDict):
    """State for bookkeeper workflow."""
    pdf_path: str
    raw_text: str
    invoice_data: dict
    db_record: dict
    notification_sent: bool
    error: str


async def extract_invoice(state: BookkeeperState) -> BookkeeperState:
    """Extract invoice data from PDF."""
    try:
        invoice_data = await process_invoice_pdf(state["pdf_path"])
        state["invoice_data"] = invoice_data.model_dump()
        state["raw_text"] = ""  # Could store full text if needed
    except Exception as e:
        state["error"] = str(e)
    
    return state


async def validate_extraction(state: BookkeeperState) -> BookkeeperState:
    """Validate the extracted data meets confidence threshold."""
    if state.get("error"):
        return state
    
    confidence = state["invoice_data"].get("confidence_score", 0)
    
    if confidence < 0.7:
        state["error"] = f"Low confidence extraction: {confidence}"
    
    return state


async def save_to_database(state: BookkeeperState) -> BookkeeperState:
    """Save invoice to Supabase."""
    if state.get("error"):
        return state
    
    try:
        invoice_data = state["invoice_data"]
        db_record = await create_invoice(
            vendor_name=invoice_data["vendor_name"],
            amount=invoice_data["amount"],
            invoice_data={
                "invoice_number": invoice_data.get("invoice_number"),
                "invoice_date": invoice_data.get("invoice_date"),
                "due_date": invoice_data.get("due_date"),
                "file_url": state["pdf_path"],
                "raw_text": state.get("raw_text", "")
            }
        )
        state["db_record"] = db_record
    except Exception as e:
        state["error"] = str(e)
    
    return state


async def notify_owner(state: BookkeeperState) -> BookkeeperState:
    """Send SMS notification to business owner."""
    if state.get("error"):
        # Notify about error
        await send_owner_notification(
            f"⚠️ Invoice processing failed: {state['error']}"
        )
        state["notification_sent"] = True
        return state
    
    invoice = state["invoice_data"]
    message = f"""📄 New Invoice Received

Vendor: {invoice['vendor_name']}
Amount: ${invoice['amount']:.2f}
Invoice #: {invoice.get('invoice_number', 'N/A')}
Due: {invoice.get('due_date', 'N/A')}

Reply PAID to mark as paid."""
    
    result = await send_owner_notification(message)
    state["notification_sent"] = result["success"]
    
    return state


# Build the bookkeeper graph
def create_bookkeeper_graph():
    """Create the bookkeeper state graph."""
    
    workflow = StateGraph(BookkeeperState)
    
    # Add nodes
    workflow.add_node("extract", extract_invoice)
    workflow.add_node("validate", validate_extraction)
    workflow.add_node("save", save_to_database)
    workflow.add_node("notify", notify_owner)
    
    # Add edges
    workflow.add_edge(START, "extract")
    workflow.add_edge("extract", "validate")
    workflow.add_edge("validate", "save")
    workflow.add_edge("save", "notify")
    workflow.add_edge("notify", END)
    
    return workflow.compile()


# Global bookkeeper instance
bookkeeper_graph = create_bookkeeper_graph()


async def process_invoice(pdf_path: str) -> dict:
    """Main entry point for bookkeeper agent."""
    
    state = {
        "pdf_path": pdf_path,
        "raw_text": "",
        "invoice_data": {},
        "db_record": {},
        "notification_sent": False,
        "error": ""
    }
    
    result = await bookkeeper_graph.ainvoke(state)
    
    return {
        "success": not result.get("error"),
        "invoice_data": result.get("invoice_data"),
        "db_record": result.get("db_record"),
        "error": result.get("error")
    }
