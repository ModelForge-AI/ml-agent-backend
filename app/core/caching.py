"""
Redis caching utilities
"""
import json
import redis
from typing import Any, Optional
from functools import wraps
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Redis client
redis_client = None

def get_redis_client():
    """Get or create Redis client"""
    global redis_client
    if redis_client is None:
        try:
            redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
            # Test connection
            redis_client.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.warning(f"Redis not available: {e}. Caching will be disabled.")
            redis_client = None
    return redis_client


def cache_key(prefix: str, *args, **kwargs) -> str:
    """Generate cache key from prefix and arguments"""
    key_parts = [prefix]
    if args:
        key_parts.extend(str(arg) for arg in args)
    if kwargs:
        key_parts.extend(f"{k}:{v}" for k, v in sorted(kwargs.items()))
    return ":".join(key_parts)


def get_cache(key: str, default: Any = None) -> Optional[Any]:
    """Get value from cache"""
    try:
        client = get_redis_client()
        if client is None:
            return default
        
        value = client.get(key)
        if value is None:
            return default
        
        return json.loads(value)
    except Exception as e:
        logger.warning(f"Cache get failed for key {key}: {e}")
        return default


def set_cache(key: str, value: Any, expire: int = 3600) -> bool:
    """Set value in cache with expiration (default 1 hour)"""
    try:
        client = get_redis_client()
        if client is None:
            return False
        
        client.setex(key, expire, json.dumps(value, default=str))
        return True
    except Exception as e:
        logger.warning(f"Cache set failed for key {key}: {e}")
        return False


def delete_cache(key: str) -> bool:
    """Delete key from cache"""
    try:
        client = get_redis_client()
        if client is None:
            return False
        
        client.delete(key)
        return True
    except Exception as e:
        logger.warning(f"Cache delete failed for key {key}: {e}")
        return False


def invalidate_pattern(pattern: str) -> int:
    """Invalidate all keys matching pattern"""
    try:
        client = get_redis_client()
        if client is None:
            return 0
        
        keys = client.keys(pattern)
        if keys:
            return client.delete(*keys)
        return 0
    except Exception as e:
        logger.warning(f"Cache invalidation failed for pattern {pattern}: {e}")
        return 0


def cached(expire: int = 3600, key_prefix: str = None):
    """
    Decorator to cache function results
    
    Usage:
        @cached(expire=1800, key_prefix="model")
        async def get_model(model_id: str):
            ...
    """
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Generate cache key
            prefix = key_prefix or func.__name__
            cache_key_str = cache_key(prefix, *args, **kwargs)
            
            # Try to get from cache
            cached_value = get_cache(cache_key_str)
            if cached_value is not None:
                return cached_value
            
            # Execute function
            result = await func(*args, **kwargs)
            
            # Store in cache
            set_cache(cache_key_str, result, expire)
            
            return result
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # Generate cache key
            prefix = key_prefix or func.__name__
            cache_key_str = cache_key(prefix, *args, **kwargs)
            
            # Try to get from cache
            cached_value = get_cache(cache_key_str)
            if cached_value is not None:
                return cached_value
            
            # Execute function
            result = func(*args, **kwargs)
            
            # Store in cache
            set_cache(cache_key_str, result, expire)
            
            return result
        
        # Return appropriate wrapper based on function type
        import inspect
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

