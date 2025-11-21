# AutoAdmin - Invisible Workforce for SMBs

An AI-powered, headless operating system that automates scheduling, intake, and invoicing for blue-collar businesses via SMS/Voice/Email.

## Architecture

- **Runtime**: Python 3.11+
- **API Framework**: FastAPI (Async)
- **Orchestrator**: LangGraph (State Machine)
- **LLM**: GPT-4o-mini (Routing/OCR), Groq (Voice)
- **Database**: Supabase (PostgreSQL)
- **Telephony**: Twilio (SMS/Voice)

## Project Structure

```
autoadmin/
├── app/
│   ├── main.py              # FastAPI app entry point
│   ├── config.py            # Environment configuration
│   ├── database.py          # Supabase client setup
│   ├── webhooks/            # Webhook endpoints
│   │   ├── voice.py         # Twilio voice handler
│   │   ├── sms.py           # Twilio SMS handler
│   │   └── email.py         # Gmail push handler
│   ├── agents/              # LangGraph agents
│   │   ├── dispatcher.py    # Intent router
│   │   ├── receptionist.py  # Voice/SMS booking agent
│   │   └── bookkeeper.py    # Invoice processing agent
│   ├── tools/               # Agent tools
│   │   ├── calendar.py      # Google Calendar API
│   │   ├── ocr.py           # PDF extraction
│   │   └── sms.py           # Twilio SMS sender
│   └── models/              # Pydantic models
│       └── schemas.py       # Request/Response models
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Copy `.env.example` to `.env` and fill in your credentials

3. Set up Supabase tables (see SQL in `app/database.py`)

4. Run locally with ngrok:
```bash
uvicorn app.main:app --reload
ngrok http 8000
```

5. Configure Twilio webhooks to point to your ngrok URL

## TODO

- [ ] Phase 1: Dispatcher + Database
- [ ] Phase 2: Bookkeeper Agent
- [ ] Phase 3: Receptionist Agent
- [ ] Phase 4: Deploy to Railway/Render
