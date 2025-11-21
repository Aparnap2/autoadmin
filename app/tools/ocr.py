"""PDF OCR and text extraction tools."""
from typing import Optional
import re
from pypdf import PdfReader
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from app.config import settings
from app.models.schemas import InvoiceData

# Initialize LLM for structured extraction
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=settings.openai_api_key,
    temperature=0
)


async def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text from PDF file."""
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text.strip()
    except Exception as e:
        raise Exception(f"PDF extraction failed: {str(e)}")


async def extract_invoice_data(text: str) -> InvoiceData:
    """Extract structured invoice data from text using LLM."""
    
    prompt = f"""Extract invoice information from the following text. Return ONLY a JSON object with these fields:
- vendor_name: string (company name)
- amount: float (total amount due)
- invoice_number: string or null
- invoice_date: string (YYYY-MM-DD format) or null
- due_date: string (YYYY-MM-DD format) or null
- confidence_score: float (0-1, how confident you are in the extraction)

Text:
{text}

JSON:"""

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        
        # Parse JSON from response
        import json
        json_str = response.content.strip()
        
        # Remove markdown code blocks if present
        if json_str.startswith("```"):
            json_str = re.sub(r"```json\n?", "", json_str)
            json_str = re.sub(r"```\n?", "", json_str)
        
        data = json.loads(json_str)
        
        return InvoiceData(**data)
    except Exception as e:
        # Fallback: basic regex extraction
        return await fallback_invoice_extraction(text)


async def fallback_invoice_extraction(text: str) -> InvoiceData:
    """Fallback extraction using regex patterns."""
    
    # Try to find amount
    amount_patterns = [
        r'\$\s*(\d+(?:,\d{3})*(?:\.\d{2})?)',
        r'Total[:\s]+\$?\s*(\d+(?:,\d{3})*(?:\.\d{2})?)',
        r'Amount Due[:\s]+\$?\s*(\d+(?:,\d{3})*(?:\.\d{2})?)'
    ]
    
    amount = 0.0
    for pattern in amount_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            amount_str = match.group(1).replace(',', '')
            amount = float(amount_str)
            break
    
    # Try to find vendor name (usually at the top)
    lines = text.split('\n')
    vendor_name = lines[0].strip() if lines else "Unknown Vendor"
    
    # Try to find invoice number
    invoice_num = None
    inv_match = re.search(r'Invoice\s*#?\s*:?\s*(\w+)', text, re.IGNORECASE)
    if inv_match:
        invoice_num = inv_match.group(1)
    
    return InvoiceData(
        vendor_name=vendor_name,
        amount=amount,
        invoice_number=invoice_num,
        invoice_date=None,
        due_date=None,
        confidence_score=0.5  # Low confidence for fallback
    )


async def process_invoice_pdf(pdf_path: str) -> InvoiceData:
    """Complete pipeline: PDF -> Text -> Structured Data."""
    text = await extract_text_from_pdf(pdf_path)
    invoice_data = await extract_invoice_data(text)
    return invoice_data
