# Testing Guide

## Manual Testing

### 1. Test Dispatcher

```bash
# Start the server
uvicorn app.main:app --reload

# In another terminal, test the dispatcher
curl -X POST http://localhost:8000/webhooks/sms \
  -d "From=+1234567890" \
  -d "Body=I need a plumber for a leaking sink" \
  -d "MessageSid=test123"
```

Expected: Should classify as NEW_JOB_REQUEST and route to receptionist

### 2. Test Bookkeeper (Manual Invoice)

```python
# Create a test script: test_invoice.py
import asyncio
from app.agents.bookkeeper import process_invoice

async def test():
    result = await process_invoice("path/to/test_invoice.pdf")
    print(result)

asyncio.run(test())
```

Or use the manual endpoint:
```bash
curl -X POST http://localhost:8000/webhooks/email/manual \
  -H "Content-Type: application/json" \
  -d '{"pdf_path": "/path/to/invoice.pdf"}'
```

### 3. Test Receptionist

```bash
# Simulate SMS conversation
curl -X POST http://localhost:8000/webhooks/sms \
  -d "From=+1234567890" \
  -d "Body=I need my AC fixed at 123 Main St" \
  -d "MessageSid=test456"
```

### 4. Test Voice Webhook

```bash
curl -X POST http://localhost:8000/webhooks/voice \
  -d "CallSid=test789" \
  -d "From=+1234567890" \
  -d "CallStatus=ringing"
```

Expected: Should return TwiML with IVR menu

## Integration Testing with Twilio

### Set up ngrok:
```bash
ngrok http 8000
```

### Configure Twilio:
1. Go to Twilio Console
2. Select your phone number
3. Set SMS webhook: `https://your-ngrok-url.ngrok.io/webhooks/sms`
4. Set Voice webhook: `https://your-ngrok-url.ngrok.io/webhooks/voice`

### Test SMS:
Send a text to your Twilio number:
```
"I need a plumber for a leaking sink at 123 Main St"
```

### Test Voice:
Call your Twilio number and follow the IVR prompts

## Unit Tests

Create `tests/test_dispatcher.py`:
```python
import pytest
from app.agents.dispatcher import dispatch_message
from app.models.schemas import DispatcherInput

@pytest.mark.asyncio
async def test_job_request_classification():
    input_data = DispatcherInput(
        text="I need a plumber",
        channel="sms",
        from_number="+1234567890"
    )
    
    result = await dispatch_message(input_data)
    
    assert result.intent == "NEW_JOB_REQUEST"
    assert result.next_agent == "receptionist"
    assert result.confidence > 0.7

@pytest.mark.asyncio
async def test_spam_classification():
    input_data = DispatcherInput(
        text="Buy cheap viagra now!",
        channel="sms",
        from_number="+1234567890"
    )
    
    result = await dispatch_message(input_data)
    
    assert result.intent == "SPAM"
    assert result.next_agent == "none"
```

Run tests:
```bash
pip install pytest pytest-asyncio
pytest tests/
```

## Load Testing

Create `locustfile.py`:
```python
from locust import HttpUser, task, between

class AutoAdminUser(HttpUser):
    wait_time = between(1, 3)
    
    @task
    def test_sms_webhook(self):
        self.client.post("/webhooks/sms", data={
            "From": "+1234567890",
            "Body": "I need a plumber",
            "MessageSid": "test123"
        })
    
    @task
    def test_health(self):
        self.client.get("/health")
```

Run load test:
```bash
pip install locust
locust -f locustfile.py
```

## Sample Test Data

### Sample Invoice Text:
```
ACME SUPPLY CO.
123 Vendor Street
City, ST 12345

INVOICE

Invoice #: INV-2024-001
Date: 2024-01-15
Due Date: 2024-02-15

Bill To:
Joe's Plumbing
456 Business Ave

Description                 Amount
---------------------------------
Pipe fittings              $150.00
Copper pipes               $200.00
Labor                       $50.00
---------------------------------
TOTAL DUE:                 $400.00

Please remit payment by due date.
```

### Sample SMS Conversations:

**Booking Flow:**
```
Customer: "I need my sink fixed"
Bot: "Hi! Thanks for contacting Joe's Plumbing. What can I help you with today?"
Customer: "Leaking sink at 123 Main St"
Bot: "Great! I have these times available:
1. Tuesday, January 16 at 02:00 PM
2. Wednesday, January 17 at 10:00 AM
3. Thursday, January 18 at 03:00 PM
Which works best for you?"
Customer: "2"
Bot: "Perfect! You're all set for Wednesday, January 17 at 10:00 AM..."
```

**Invoice Flow:**
```
[Email arrives with PDF attachment]
Bot → Owner: "📄 New Invoice Received
Vendor: ACME Supply Co.
Amount: $400.00
Invoice #: INV-2024-001
Due: 2024-02-15
Reply PAID to mark as paid."

Owner: "PAID"
Bot: "✅ Marked invoice from ACME Supply Co. as paid."
```

## Debugging Tips

### Enable debug logging:
```python
# In .env
DEBUG=true
LOG_LEVEL=DEBUG
```

### Check Twilio logs:
- Go to Twilio Console → Monitor → Logs
- Look for webhook errors

### Check Supabase logs:
- Go to Supabase Dashboard → Logs
- Filter by table operations

### Common Issues:

1. **"Module not found" errors**:
   - Make sure you're in the venv: `source venv/bin/activate`
   - Reinstall: `pip install -r requirements.txt`

2. **Twilio webhook timeout**:
   - Webhooks must respond in <10s
   - Use background tasks for long operations

3. **LLM API errors**:
   - Check API key in .env
   - Verify rate limits
   - Check OpenAI status page

4. **Database connection errors**:
   - Verify Supabase URL and keys
   - Check if tables exist
   - Test connection: `supabase.table("contacts").select("*").limit(1).execute()`

## Monitoring in Production

### Key endpoints to monitor:
- `GET /health` - Should return 200
- `POST /webhooks/sms` - Track response time
- `POST /webhooks/voice` - Track response time

### Alerts to set up:
- Response time > 5s
- Error rate > 5%
- Database connection failures
- LLM API failures
- SMS delivery failures

### Logs to watch:
```bash
# Railway
railway logs

# Render
render logs

# Local
tail -f logs/autoadmin.log
```
