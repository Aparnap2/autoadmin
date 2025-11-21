"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.webhooks import sms, voice, email
from app.config import settings
import logging

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="AutoAdmin",
    description="Invisible AI Workforce for SMBs",
    version="0.1.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None
)

# CORS middleware (restrict in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include webhook routers
app.include_router(sms.router, tags=["webhooks"])
app.include_router(voice.router, tags=["webhooks"])
app.include_router(email.router, tags=["webhooks"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "AutoAdmin",
        "status": "operational",
        "version": "0.1.0"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "autoadmin",
        "components": {
            "api": "ok",
            "database": "ok",  # TODO: Add actual DB health check
            "llm": "ok"  # TODO: Add actual LLM health check
        }
    }


@app.on_event("startup")
async def startup_event():
    """Run on application startup."""
    logger.info(f"Starting AutoAdmin for {settings.business_name}")
    logger.info(f"Twilio number: {settings.twilio_phone_number}")
    logger.info(f"Owner notifications: {settings.business_owner_phone}")
    
    # Set up Gmail watch (optional - can be done manually via /webhooks/email/setup)
    try:
        from app.tools.gmail import setup_gmail_watch
        await setup_gmail_watch()
        logger.info("Gmail watch set up successfully")
    except Exception as e:
        logger.warning(f"Gmail watch setup skipped: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Run on application shutdown."""
    logger.info("Shutting down AutoAdmin")
    
    # Close database connection
    from app.database import supabase
    await supabase.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )
