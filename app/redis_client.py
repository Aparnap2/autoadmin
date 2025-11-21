"""Upstash Redis client for conversation state management."""
from upstash_redis.asyncio import Redis
from app.config import settings
from typing import Optional, Any
import json

# Initialize async Redis client
redis_client = Redis(
    url=settings.upstash_redis_rest_url,
    token=settings.upstash_redis_rest_token
)


async def set_conversation_state(phone: str, state: dict, ttl: int = 3600) -> bool:
    """Store conversation state with TTL (default 1 hour)."""
    try:
        key = f"conv:{phone}"
        await redis_client.setex(key, ttl, json.dumps(state))
        return True
    except Exception as e:
        print(f"Redis set error: {e}")
        return False


async def get_conversation_state(phone: str) -> Optional[dict]:
    """Retrieve conversation state."""
    try:
        key = f"conv:{phone}"
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        print(f"Redis get error: {e}")
        return None


async def delete_conversation_state(phone: str) -> bool:
    """Delete conversation state."""
    try:
        key = f"conv:{phone}"
        await redis_client.delete(key)
        return True
    except Exception as e:
        print(f"Redis delete error: {e}")
        return False


async def extend_conversation_ttl(phone: str, ttl: int = 3600) -> bool:
    """Extend conversation TTL."""
    try:
        key = f"conv:{phone}"
        await redis_client.expire(key, ttl)
        return True
    except Exception as e:
        print(f"Redis expire error: {e}")
        return False


async def cache_calendar_slots(slots: list, ttl: int = 300) -> bool:
    """Cache available calendar slots (5 min TTL)."""
    try:
        key = "calendar:slots"
        await redis_client.setex(key, ttl, json.dumps(slots))
        return True
    except Exception as e:
        print(f"Redis cache error: {e}")
        return False


async def get_cached_calendar_slots() -> Optional[list]:
    """Get cached calendar slots."""
    try:
        key = "calendar:slots"
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        print(f"Redis get cache error: {e}")
        return None


async def rate_limit_check(identifier: str, max_requests: int = 10, window: int = 60) -> bool:
    """Check rate limit. Returns True if allowed, False if exceeded."""
    try:
        key = f"ratelimit:{identifier}"
        count = await redis_client.incr(key)
        
        if count == 1:
            await redis_client.expire(key, window)
        
        return count <= max_requests
    except Exception as e:
        print(f"Redis rate limit error: {e}")
        return True  # Allow on error
