"""Pydantic models for request/response validation."""
from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


class TwilioSMSWebhook(BaseModel):
    """Twilio SMS webhook payload."""
    MessageSid: str
    From: str = Field(alias="From")
    To: str
    Body: str
    
    class Config:
        populate_by_name = True


class TwilioVoiceWebhook(BaseModel):
    """Twilio Voice webhook payload."""
    CallSid: str
    From: str = Field(alias="From")
    To: str
    CallStatus: str
    
    class Config:
        populate_by_name = True


class GmailPushNotification(BaseModel):
    """Gmail push notification payload."""
    message: dict
    subscription: str


class DispatcherInput(BaseModel):
    """Input for the dispatcher agent."""
    text: str
    channel: Literal["sms", "voice", "email"]
    from_number: Optional[str] = None
    from_email: Optional[str] = None
    metadata: Optional[dict] = None


class DispatcherOutput(BaseModel):
    """Output from the dispatcher agent."""
    intent: Literal["NEW_JOB_REQUEST", "RESCHEDULE", "INVOICE_RECEIVED", "SPAM", "UNKNOWN"]
    confidence: float
    next_agent: Literal["receptionist", "bookkeeper", "none"]
    extracted_data: Optional[dict] = None


class InvoiceData(BaseModel):
    """Extracted invoice data."""
    vendor_name: str
    amount: float
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    confidence_score: float


class JobRequest(BaseModel):
    """Job request data."""
    customer_name: Optional[str] = None
    phone_number: str
    address: Optional[str] = None
    job_description: str
    preferred_time: Optional[str] = None
    job_type: Optional[str] = None


class CalendarSlot(BaseModel):
    """Available calendar slot."""
    start_time: datetime
    end_time: datetime
    formatted: str
