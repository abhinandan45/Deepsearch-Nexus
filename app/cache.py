import redis
import json
import hashlib
import os
from typing import Optional, Any
import logging

logger = logging.getLogger(__name__)

# Redis client (optional - falls back to in-memory cache)
_redis_client = None
_memory_cache = {}

def get_redis_client():
    """
    Get Redis client if available
    """
    global _redis_client
    if _redis_client is None:
        try:
            redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
            _redis_client = redis.from_url(redis_url, decode_responses=True)
            _redis_client.ping()  # Test connection
            logger.info("Redis cache connected")
        except Exception as e:
            logger.warning(f"Redis not available, using in-memory cache: {str(e)}")
            _redis_client = None
    return _redis_client

def get_cache_key(query: str) -> str:
    """
    Generate cache key from query
    """
    return hashlib.md5(query.encode()).hexdigest()

def get_cached_result(query: str) -> Optional[Any]:
    """
    Get cached result for query
    """
    try:
        cache_key = get_cache_key(query)
        redis_client = get_redis_client()
        
        if redis_client:
            cached = redis_client.get(cache_key)
            if cached:
                return json.loads(cached)
        else:
            return _memory_cache.get(cache_key)
            
    except Exception as e:
        logger.warning(f"Cache get error: {str(e)}")
    
    return None

def set_cached_result(query: str, result: Any, ttl: int = 3600):
    """
    Cache result for query
    """
    try:
        cache_key = get_cache_key(query)
        redis_client = get_redis_client()
        
        if redis_client:
            redis_client.setex(cache_key, ttl, json.dumps(result))
        else:
            _memory_cache[cache_key] = result
            
    except Exception as e:
        logger.warning(f"Cache set error: {str(e)}")