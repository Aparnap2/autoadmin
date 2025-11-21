"""Gmail API integration for invoice email processing."""
import base64
import os
import pickle
from typing import List, Optional, Dict
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import asyncio
from concurrent.futures import ThreadPoolExecutor
from app.config import settings
import logging

logger = logging.getLogger(__name__)

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.modify'
]

# Thread pool for blocking Gmail API calls
executor = ThreadPoolExecutor(max_workers=3)


def get_gmail_service():
    """Get authenticated Gmail service."""
    creds = None
    
    # Token file stores user's access and refresh tokens
    if os.path.exists('gmail_token.pickle'):
        with open('gmail_token.pickle', 'rb') as token:
            creds = pickle.load(token)
    
    # If no valid credentials, let user log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                settings.google_credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next run
        with open('gmail_token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    
    return build('gmail', 'v1', credentials=creds)


async def setup_gmail_watch():
    """Set up Gmail push notifications."""
    def _setup():
        try:
            service = get_gmail_service()
            
            request = {
                'labelIds': ['INBOX'],
                'topicName': settings.google_gmail_topic
            }
            
            result = service.users().watch(userId='me', body=request).execute()
            logger.info(f"Gmail watch set up: {result}")
            return result
        except HttpError as error:
            logger.error(f"Gmail watch setup failed: {error}")
            return None
    
    return await asyncio.get_event_loop().run_in_executor(executor, _setup)


async def get_message(message_id: str) -> Optional[Dict]:
    """Get a specific Gmail message."""
    def _get():
        try:
            service = get_gmail_service()
            message = service.users().messages().get(
                userId='me',
                id=message_id,
                format='full'
            ).execute()
            return message
        except HttpError as error:
            logger.error(f"Failed to get message {message_id}: {error}")
            return None
    
    return await asyncio.get_event_loop().run_in_executor(executor, _get)


async def get_message_attachments(message_id: str) -> List[Dict]:
    """Get attachments from a Gmail message."""
    def _get_attachments():
        try:
            service = get_gmail_service()
            message = service.users().messages().get(
                userId='me',
                id=message_id,
                format='full'
            ).execute()
            
            attachments = []
            
            if 'parts' in message['payload']:
                for part in message['payload']['parts']:
                    if part.get('filename') and part['filename'].endswith('.pdf'):
                        attachment_id = part['body'].get('attachmentId')
                        if attachment_id:
                            attachment = service.users().messages().attachments().get(
                                userId='me',
                                messageId=message_id,
                                id=attachment_id
                            ).execute()
                            
                            attachments.append({
                                'filename': part['filename'],
                                'data': attachment['data'],
                                'size': attachment['size']
                            })
            
            return attachments
        except HttpError as error:
            logger.error(f"Failed to get attachments for {message_id}: {error}")
            return []
    
    return await asyncio.get_event_loop().run_in_executor(executor, _get_attachments)


async def download_attachment(attachment_data: str, filename: str, output_dir: str = "/tmp") -> str:
    """Download and save attachment."""
    try:
        # Decode base64 data
        file_data = base64.urlsafe_b64decode(attachment_data)
        
        # Save to file
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'wb') as f:
            f.write(file_data)
        
        logger.info(f"Downloaded attachment: {filepath}")
        return filepath
    except Exception as e:
        logger.error(f"Failed to download attachment: {e}")
        return ""


async def get_message_sender(message: Dict) -> str:
    """Extract sender email from message."""
    try:
        headers = message['payload']['headers']
        for header in headers:
            if header['name'].lower() == 'from':
                return header['value']
        return "unknown"
    except Exception:
        return "unknown"


async def get_message_subject(message: Dict) -> str:
    """Extract subject from message."""
    try:
        headers = message['payload']['headers']
        for header in headers:
            if header['name'].lower() == 'subject':
                return header['value']
        return "No Subject"
    except Exception:
        return "No Subject"


async def mark_as_read(message_id: str) -> bool:
    """Mark message as read."""
    def _mark():
        try:
            service = get_gmail_service()
            service.users().messages().modify(
                userId='me',
                id=message_id,
                body={'removeLabelIds': ['UNREAD']}
            ).execute()
            return True
        except HttpError as error:
            logger.error(f"Failed to mark message as read: {error}")
            return False
    
    return await asyncio.get_event_loop().run_in_executor(executor, _mark)


async def get_history(start_history_id: str) -> List[Dict]:
    """Get Gmail history since a specific history ID."""
    def _get_history():
        try:
            service = get_gmail_service()
            history = service.users().history().list(
                userId='me',
                startHistoryId=start_history_id,
                historyTypes=['messageAdded']
            ).execute()
            
            return history.get('history', [])
        except HttpError as error:
            logger.error(f"Failed to get history: {error}")
            return []
    
    return await asyncio.get_event_loop().run_in_executor(executor, _get_history)
