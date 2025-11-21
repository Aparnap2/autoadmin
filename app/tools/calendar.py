"""Google Calendar integration."""
from datetime import datetime, timedelta
from typing import List, Optional
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from app.config import settings
from app.models.schemas import CalendarSlot
import os.path
import pickle

SCOPES = ['https://www.googleapis.com/auth/calendar']


def get_calendar_service():
    """Get authenticated Google Calendar service."""
    creds = None
    
    # Token file stores user's access and refresh tokens
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    
    # If no valid credentials, let user log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                settings.google_calendar_credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next run
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    
    return build('calendar', 'v3', credentials=creds)


async def get_available_slots(
    start_date: Optional[datetime] = None,
    days_ahead: int = 7,
    slot_duration_minutes: int = 120
) -> List[CalendarSlot]:
    """Get available calendar slots."""
    service = get_calendar_service()
    
    if not start_date:
        start_date = datetime.now()
    
    # Business hours: 8 AM - 5 PM, Monday-Friday
    available_slots = []
    
    for day_offset in range(days_ahead):
        check_date = start_date + timedelta(days=day_offset)
        
        # Skip weekends
        if check_date.weekday() >= 5:
            continue
        
        # Check each hour from 8 AM to 5 PM
        for hour in range(8, 17):
            slot_start = check_date.replace(hour=hour, minute=0, second=0, microsecond=0)
            slot_end = slot_start + timedelta(minutes=slot_duration_minutes)
            
            # Check if slot is free
            if await is_slot_free(service, slot_start, slot_end):
                available_slots.append(CalendarSlot(
                    start_time=slot_start,
                    end_time=slot_end,
                    formatted=slot_start.strftime("%A, %B %d at %I:%M %p")
                ))
                
                if len(available_slots) >= 5:  # Return first 5 slots
                    return available_slots
    
    return available_slots


async def is_slot_free(service, start_time: datetime, end_time: datetime) -> bool:
    """Check if a calendar slot is free."""
    try:
        events_result = service.events().list(
            calendarId=settings.google_calendar_id,
            timeMin=start_time.isoformat() + 'Z',
            timeMax=end_time.isoformat() + 'Z',
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        return len(events) == 0
    except Exception:
        return False


async def create_calendar_event(
    summary: str,
    description: str,
    start_time: datetime,
    duration_minutes: int = 120,
    attendee_email: Optional[str] = None
) -> dict:
    """Create a calendar event."""
    service = get_calendar_service()
    
    end_time = start_time + timedelta(minutes=duration_minutes)
    
    event = {
        'summary': summary,
        'description': description,
        'start': {
            'dateTime': start_time.isoformat(),
            'timeZone': 'America/New_York',
        },
        'end': {
            'dateTime': end_time.isoformat(),
            'timeZone': 'America/New_York',
        },
    }
    
    if attendee_email:
        event['attendees'] = [{'email': attendee_email}]
    
    try:
        created_event = service.events().insert(
            calendarId=settings.google_calendar_id,
            body=event
        ).execute()
        
        return {
            "success": True,
            "event_id": created_event['id'],
            "link": created_event.get('htmlLink')
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
