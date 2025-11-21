"""Supabase database client and schema."""
import httpx
from app.config import settings
from typing import Optional, List, Dict, Any

# Async HTTP client for Supabase
class AsyncSupabaseClient:
    """Async Supabase client using httpx."""
    
    def __init__(self, url: str, key: str):
        self.url = url
        self.headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation"
        }
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
    
    async def select(self, table: str, filters: Optional[Dict[str, Any]] = None, limit: Optional[int] = None) -> List[Dict]:
        """Select records from table."""
        url = f"{self.url}/rest/v1/{table}"
        params = {}
        
        if filters:
            for key, value in filters.items():
                params[key] = f"eq.{value}"
        
        if limit:
            params["limit"] = limit
        
        params["select"] = "*"
        
        response = await self.client.get(url, headers=self.headers, params=params)
        response.raise_for_status()
        return response.json()
    
    async def insert(self, table: str, data: Dict[str, Any]) -> Dict:
        """Insert record into table."""
        url = f"{self.url}/rest/v1/{table}"
        response = await self.client.post(url, headers=self.headers, json=data)
        response.raise_for_status()
        result = response.json()
        return result[0] if result else {}
    
    async def update(self, table: str, data: Dict[str, Any], filters: Dict[str, Any]) -> Dict:
        """Update records in table."""
        url = f"{self.url}/rest/v1/{table}"
        params = {}
        
        for key, value in filters.items():
            params[key] = f"eq.{value}"
        
        response = await self.client.patch(url, headers=self.headers, params=params, json=data)
        response.raise_for_status()
        result = response.json()
        return result[0] if result else {}

# Initialize async Supabase client
supabase = AsyncSupabaseClient(settings.supabase_url, settings.supabase_key)

# SQL Schema for Supabase (Run this in Supabase SQL Editor)
SCHEMA_SQL = """
-- 1. CONTACTS (People who call/email)
CREATE TABLE IF NOT EXISTS contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_number TEXT UNIQUE,
    email TEXT,
    name TEXT,
    address TEXT,
    type TEXT CHECK (type IN ('customer', 'vendor', 'spam')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 2. JOBS (Booked appointments)
CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contact_id UUID REFERENCES contacts(id),
    status TEXT CHECK (status IN ('pending', 'scheduled', 'completed', 'cancelled')) DEFAULT 'pending',
    scheduled_time TIMESTAMP WITH TIME ZONE,
    job_details TEXT,
    job_type TEXT,
    gcal_event_id TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 3. INVOICES (Money out - bills to pay)
CREATE TABLE IF NOT EXISTS invoices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_name TEXT NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    invoice_number TEXT,
    invoice_date DATE,
    due_date DATE,
    status TEXT CHECK (status IN ('received', 'approved', 'paid')) DEFAULT 'received',
    file_url TEXT,
    raw_text TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 4. CONVERSATIONS (Track conversation state)
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contact_id UUID REFERENCES contacts(id),
    channel TEXT CHECK (channel IN ('sms', 'voice', 'email')),
    state TEXT,
    context JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_contacts_phone ON contacts(phone_number);
CREATE INDEX IF NOT EXISTS idx_contacts_email ON contacts(email);
CREATE INDEX IF NOT EXISTS idx_jobs_contact ON jobs(contact_id);
CREATE INDEX IF NOT EXISTS idx_jobs_scheduled ON jobs(scheduled_time);
CREATE INDEX IF NOT EXISTS idx_conversations_contact ON conversations(contact_id);
"""


async def get_or_create_contact(phone: str = None, email: str = None, name: str = None) -> dict:
    """Get existing contact or create new one."""
    if phone:
        result = await supabase.select("contacts", filters={"phone_number": phone})
    elif email:
        result = await supabase.select("contacts", filters={"email": email})
    else:
        raise ValueError("Must provide phone or email")
    
    if result:
        return result[0]
    
    # Create new contact
    new_contact = {
        "phone_number": phone,
        "email": email,
        "name": name,
        "type": "customer"
    }
    return await supabase.insert("contacts", new_contact)


async def create_job(contact_id: str, job_details: str, scheduled_time: str = None, gcal_event_id: str = None) -> dict:
    """Create a new job."""
    job = {
        "contact_id": contact_id,
        "job_details": job_details,
        "scheduled_time": scheduled_time,
        "gcal_event_id": gcal_event_id,
        "status": "scheduled" if scheduled_time else "pending"
    }
    return await supabase.insert("jobs", job)


async def create_invoice(vendor_name: str, amount: float, invoice_data: dict) -> dict:
    """Create a new invoice record."""
    invoice = {
        "vendor_name": vendor_name,
        "amount": amount,
        "invoice_number": invoice_data.get("invoice_number"),
        "invoice_date": invoice_data.get("invoice_date"),
        "due_date": invoice_data.get("due_date"),
        "file_url": invoice_data.get("file_url"),
        "raw_text": invoice_data.get("raw_text"),
        "status": "received"
    }
    return await supabase.insert("invoices", invoice)


async def update_invoice_status(invoice_id: str, status: str) -> dict:
    """Update invoice status."""
    return await supabase.update("invoices", {"status": status}, filters={"id": invoice_id})


async def get_recent_invoices(limit: int = 5) -> List[dict]:
    """Get recent invoices."""
    return await supabase.select("invoices", limit=limit)
