"""Gmail push notification webhook handler."""
from fastapi import APIRouter, Request, BackgroundTasks
from app.models.schemas import DispatcherInput
from app.agents.dispatcher import dispatch_message
from app.agents.bookkeeper import process_invoice
from app.tools.gmail import (
    get_message,
    get_message_attachments,
    download_attachment,
    get_message_sender,
    get_message_subject,
    mark_as_read,
    get_history
)
from app.config import settings
import base64
import json
import os
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/webhooks/email")
async def handle_email_webhook(request: Request, background_tasks: BackgroundTasks):
    """Handle Gmail push notification.
    
    Gmail sends push notifications when new emails arrive.
    We fetch the email, check for attachments, and process invoices.
    """
    
    try:
        body = await request.json()
        
        # Decode the message
        if "message" in body:
            message_data = body["message"]["data"]
            decoded = base64.b64decode(message_data).decode("utf-8")
            notification = json.loads(decoded)
            
            # Extract history ID
            history_id = notification.get("historyId")
            
            # Process in background to avoid timeout
            background_tasks.add_task(process_email_notification, history_id)
            
            return {"status": "processing"}
    
    except Exception as e:
        logger.error(f"Email webhook error: {e}")
        return {"status": "error", "message": str(e)}


async def process_email_notification(history_id: str):
    """Process email notification in background."""
    
    try:
        # Get history to find new messages
        history = await get_history(history_id)
        
        for history_item in history:
            if 'messagesAdded' in history_item:
                for msg_added in history_item['messagesAdded']:
                    message_id = msg_added['message']['id']
                    
                    # Get full message
                    message = await get_message(message_id)
                    if not message:
                        continue
                    
                    # Get sender and subject
                    sender = await get_message_sender(message)
                    subject = await get_message_subject(message)
                    
                    logger.info(f"Processing email from {sender}: {subject}")
                    
                    # Check if this is sent to bills@ alias
                    # (You can check the 'To' header or use Gmail filters)
                    
                    # Get attachments
                    attachments = await get_message_attachments(message_id)
                    
                    if not attachments:
                        logger.info(f"No PDF attachments in message {message_id}")
                        continue
                    
                    # Process each PDF attachment
                    for attachment in attachments:
                        if attachment['filename'].lower().endswith('.pdf'):
                            # Download attachment
                            filepath = await download_attachment(
                                attachment['data'],
                                attachment['filename']
                            )
                            
                            if filepath:
                                # Process invoice
                                result = await process_invoice(filepath)
                                
                                if result.get('success'):
                                    logger.info(f"Successfully processed invoice: {attachment['filename']}")
                                    # Mark email as read
                                    await mark_as_read(message_id)
                                else:
                                    logger.error(f"Failed to process invoice: {result.get('error')}")
                                
                                # Clean up temp file
                                try:
                                    os.remove(filepath)
                                except:
                                    pass
    
    except Exception as e:
        logger.error(f"Error processing email notification: {e}")


@router.post("/webhooks/email/manual")
async def manual_invoice_upload(pdf_path: str):
    """Manual endpoint for testing invoice processing.
    
    Usage: POST with {"pdf_path": "/path/to/invoice.pdf"}
    """
    
    if not os.path.exists(pdf_path):
        return {"error": "File not found"}
    
    result = await process_invoice(pdf_path)
    return result


@router.get("/webhooks/email/setup")
async def setup_gmail_watch_endpoint():
    """Set up Gmail push notifications (call this once or every 7 days)."""
    from app.tools.gmail import setup_gmail_watch
    
    result = await setup_gmail_watch()
    
    if result:
        return {"status": "success", "data": result}
    else:
        return {"status": "error", "message": "Failed to set up Gmail watch"}
