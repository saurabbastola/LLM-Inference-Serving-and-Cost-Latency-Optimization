"""
Cache manager for request-level and embedding caching.
Supports Redis and in-memory caching.
"""

import hashlib
import json
from typing import Any, Dict, Optional

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None


class CacheManager:
    """
    Manages request-level caching for LLM inference.
    Supports Redis (distributed) and in-memory (local) caching.
    """
    
    def __init__(
        self,
        redis_url: Optional[str] = None,
        ttl: int = 86400,  # 24 hours default
        use_memory_cache: bool = True,
    ):
        """
        Initialize cache manager.
        
        Args:
            redis_url: Redis connection URL (e.g., redis://localhost:6379)
            ttl: Time-to-live for cached entries in seconds
            use_memory_cache: Fallback to in-memory cache if Redis unavailable
        """
        self.redis_client = None
        self.memory_cache: Dict[str, Dict[str, Any]] = {}
        self.ttl = ttl
        self.use_memory_cache = use_memory_cache
        
        # Initialize Redis if available
        if redis_url and REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis.from_url(redis_url)
                self.redis_client.ping()  # Test connection
            except Exception as e:
                print(f"Warning: Redis connection failed: {e}")
                if not use_memory_cache:
                    raise
    
    def _hash_key(self, text: str) -> str:
        """Generate cache key from text."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    
    def get(self, prompt: str) -> Optional[Dict[str, Any]]:
        """
        Get cached result for a prompt.
        
        Args:
            prompt: Input prompt text
        
        Returns:
            Cached result dict or None if not found
        """
        key = self._hash_key(prompt)
        
        # Try Redis first
        if self.redis_client:
            try:
                cached = self.redis_client.get(key)
                if cached:
                    return json.loads(cached)
            except Exception:
                pass  # Fall back to memory cache
        
        # Try memory cache
        if self.use_memory_cache and key in self.memory_cache:
            return self.memory_cache[key]
        
        return None
    
    def set(
        self,
        prompt: str,
        result: Dict[str, Any],
    ) -> None:
        """
        Cache a result for a prompt.
        
        Args:
            prompt: Input prompt text
            result: Result dictionary to cache
        """
        key = self._hash_key(prompt)
        value = json.dumps(result)
        
        # Store in Redis
        if self.redis_client:
            try:
                self.redis_client.setex(key, self.ttl, value)
            except Exception:
                pass  # Fall back to memory cache
        
        # Store in memory cache
        if self.use_memory_cache:
            self.memory_cache[key] = result
    
    def clear(self) -> None:
        """Clear all cached entries."""
        if self.redis_client:
            try:
                self.redis_client.flushdb()
            except Exception:
                pass
        
        self.memory_cache.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = {
            "redis_enabled": self.redis_client is not None,
            "memory_cache_size": len(self.memory_cache),
            "ttl_seconds": self.ttl,
        }
        
        if self.redis_client:
            try:
                stats["redis_keys"] = self.redis_client.dbsize()
            except Exception:
                stats["redis_keys"] = "unknown"
        
        return stats

