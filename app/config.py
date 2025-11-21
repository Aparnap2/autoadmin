"""Configuration management using Pydantic Settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # OpenAI
    openai_api_key: str
    
    # Groq
    groq_api_key: str
    
    # Supabase
    supabase_url: str
    supabase_key: str
    supabase_service_key: str
    
    # Upstash Redis
    upstash_redis_rest_url: str
    upstash_redis_rest_token: str
    
    # Twilio
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str
    
    # LiveKit
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str
    
    # Google
    google_credentials_file: str = "credentials.json"
    google_calendar_id: str = "primary"
    google_gmail_topic: str
    google_gmail_subscription: str
    
    # Business Config
    business_owner_phone: str
    business_name: str
    business_email: str
    
    # App Config
    debug: bool = False
    log_level: str = "INFO"


# Global settings instance
settings = Settings()
