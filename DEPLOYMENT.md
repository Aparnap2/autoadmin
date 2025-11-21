# Deployment Guide

## Local Development

1. **Install dependencies**:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Set up environment**:
```bash
cp .env.example .env
# Edit .env with your credentials
```

3. **Set up Supabase**:
- Create a Supabase project at https://supabase.com
- Run the SQL schema from `app/database.py` in the SQL Editor
- Copy your project URL and keys to `.env`

4. **Set up Google Calendar** (optional for Phase 1):
- Go to Google Cloud Console
- Enable Google Calendar API
- Create OAuth 2.0 credentials
- Download as `credentials.json`
- Run the app once to authenticate

5. **Run locally**:
```bash
uvicorn app.main:app --reload
```

6. **Expose with ngrok**:
```bash
ngrok http 8000
```

7. **Configure Twilio webhooks**:
- SMS: `https://your-ngrok-url.ngrok.io/webhooks/sms`
- Voice: `https://your-ngrok-url.ngrok.io/webhooks/voice`

## Production Deployment

### Option 1: Railway

1. **Install Railway CLI**:
```bash
npm install -g @railway/cli
```

2. **Deploy**:
```bash
railway login
railway init
railway up
```

3. **Set environment variables** in Railway dashboard

4. **Update Twilio webhooks** to Railway URL

### Option 2: Render

1. **Create `render.yaml`**:
```yaml
services:
  - type: web
    name: autoadmin
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: PYTHON_VERSION
        value: 3.11.0
```

2. **Connect GitHub repo** to Render

3. **Set environment variables** in Render dashboard

### Option 3: Docker

1. **Create Dockerfile**:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

2. **Build and run**:
```bash
docker build -t autoadmin .
docker run -p 8000:8000 --env-file .env autoadmin
```

## Post-Deployment Checklist

- [ ] Verify health endpoint: `GET /health`
- [ ] Test SMS webhook with a test message
- [ ] Test voice webhook by calling the number
- [ ] Verify Supabase connection
- [ ] Check logs for errors
- [ ] Set up monitoring (Sentry, LogRocket, etc.)
- [ ] Configure backup strategy for database
- [ ] Set up SSL certificate (handled by Railway/Render)

## Monitoring

### Key Metrics to Track:
- Response time for webhooks (<2s)
- LLM API latency
- Database query performance
- SMS delivery rate
- Error rate by endpoint

### Recommended Tools:
- **Logging**: Railway/Render built-in logs
- **Error Tracking**: Sentry
- **Uptime Monitoring**: UptimeRobot
- **Analytics**: PostHog (for usage patterns)

## Scaling Considerations

### Phase 1 (MVP):
- Single instance
- In-memory state (no Redis needed yet)
- ~100 requests/day capacity

### Phase 2 (Growth):
- Add Redis for conversation state
- Implement rate limiting
- Add queue system (Celery + Redis) for background tasks
- Scale to 2-3 instances

### Phase 3 (Scale):
- Implement proper multi-tenancy
- Add caching layer
- Use managed services (AWS Lambda, Google Cloud Run)
- Implement proper monitoring and alerting
