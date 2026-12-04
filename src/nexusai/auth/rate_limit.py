"""Token-bucket and daily window rate limiting backed by Redis with in-memory fallback."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from fastapi import Depends, HTTPException, Request, status

from nexusai.auth.dependencies import get_optional_user
from nexusai.config import get_settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """Multi-tier token-bucket (hourly) and fixed-window (daily) rate limiter."""

    TIER_LIMITS = {
        "user": {"hourly": 60, "daily": 500},
        "free": {"hourly": 60, "daily": 500},
        "pro": {"hourly": 300, "daily": 3000},
        "admin": {"hourly": 1000, "daily": 10000},
    }

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self.settings = get_settings()
        self.redis_url = redis_url or self.settings.redis_url
        self._redis: Any = None
        self._use_redis = False
        self._user_overrides: Dict[str, Dict[str, int]] = {}
        self._memory_buckets: Dict[str, Tuple[float, float]] = {}  # user_id -> (tokens, last_ts)
        self._memory_daily: Dict[str, Tuple[int, str]] = {}  # user_id -> (count, date_str)
        self._lock = threading.Lock()

        if self.redis_url:
            try:
                import redis

                client = redis.from_url(self.redis_url, decode_responses=True, socket_timeout=1.0)
                client.ping()
                self._redis = client
                self._use_redis = True
                logger.info(f"Connected RateLimiter to Redis: {self.redis_url}")
            except Exception as e:
                logger.warning(f"RateLimiter Redis connection unavailable ({e}); using shared memory fallback.")
                self._use_redis = False

    def set_user_override(self, user_id: str, requests_per_hour: int, requests_per_day: int) -> None:
        """Configure custom quota limits for testing or VIP accounts."""
        with self._lock:
            self._user_overrides[user_id] = {
                "hourly": requests_per_hour,
                "daily": requests_per_day,
            }
            # Reset bucket to reflect new limit
            self._memory_buckets[user_id] = (float(requests_per_hour), time.time())
            if self._use_redis and self._redis:
                try:
                    self._redis.delete(f"nexusai:rate:hourly:{user_id}")
                    self._redis.delete(f"nexusai:rate:daily:{user_id}")
                except Exception:
                    pass

    def _get_limits(self, user_id: str, role: str) -> Tuple[int, int]:
        with self._lock:
            if user_id in self._user_overrides:
                ov = self._user_overrides[user_id]
                return ov["hourly"], ov["daily"]
        tier = self.TIER_LIMITS.get(role.lower(), self.TIER_LIMITS["user"])
        return tier["hourly"], tier["daily"]

    def check_rate_limit(self, user_id: str, role: str = "user") -> Tuple[bool, int, int, int]:
        """Check whether user request is permitted.

        Returns: (allowed, remaining_hourly_tokens, retry_after_seconds, reset_timestamp)
        """
        hourly_limit, daily_limit = self._get_limits(user_id, role)
        now = time.time()
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if self._use_redis and self._redis:
            try:
                # 1. Hourly Token Bucket via Redis
                hourly_key = f"nexusai:rate:hourly:{user_id}"
                data = self._redis.hgetall(hourly_key)
                if data and "tokens" in data and "ts" in data:
                    tokens = float(data["tokens"])
                    last_ts = float(data["ts"])
                    elapsed = max(0.0, now - last_ts)
                    tokens = min(float(hourly_limit), tokens + elapsed * (hourly_limit / 3600.0))
                else:
                    tokens = float(hourly_limit)

                # 2. Daily Counter via Redis
                daily_key = f"nexusai:rate:daily:{user_id}:{today_str}"
                daily_count = self._redis.incr(daily_key)
                if daily_count == 1:
                    self._redis.expire(daily_key, 86400)

                if daily_count > daily_limit:
                    reset_ts = int(now + 3600)
                    return False, 0, 3600, reset_ts

                if tokens < 1.0:
                    retry_after = max(1, int((1.0 - tokens) / (hourly_limit / 3600.0)))
                    reset_ts = int(now + retry_after)
                    return False, 0, retry_after, reset_ts

                # Consume 1 token
                tokens -= 1.0
                self._redis.hset(hourly_key, mapping={"tokens": str(tokens), "ts": str(now)})
                self._redis.expire(hourly_key, 3600)
                reset_ts = int(now + 3600)
                return True, int(tokens), 0, reset_ts

            except Exception as e:
                logger.warning(f"Redis rate limit check failed ({e}); falling back to memory.")

        # Fallback in-memory token bucket & daily counter
        with self._lock:
            # Hourly bucket
            if user_id in self._memory_buckets:
                tokens, last_ts = self._memory_buckets[user_id]
                elapsed = max(0.0, now - last_ts)
                tokens = min(float(hourly_limit), tokens + elapsed * (hourly_limit / 3600.0))
            else:
                tokens = float(hourly_limit)

            # Daily count
            if user_id in self._memory_daily:
                count, date_str = self._memory_daily[user_id]
                if date_str == today_str:
                    daily_count = count + 1
                else:
                    daily_count = 1
            else:
                daily_count = 1

            self._memory_daily[user_id] = (daily_count, today_str)

            if daily_count > daily_limit:
                reset_ts = int(now + 3600)
                return False, 0, 3600, reset_ts

            if tokens < 1.0:
                retry_after = max(1, int((1.0 - tokens) / (hourly_limit / 3600.0)))
                reset_ts = int(now + retry_after)
                return False, 0, retry_after, reset_ts

            tokens -= 1.0
            self._memory_buckets[user_id] = (tokens, now)
            reset_ts = int(now + 3600)
            return True, int(tokens), 0, reset_ts


_GLOBAL_LIMITER: Optional[RateLimiter] = None
_LIMITER_LOCK = threading.Lock()


def get_rate_limiter() -> RateLimiter:
    global _GLOBAL_LIMITER
    if _GLOBAL_LIMITER is None:
        with _LIMITER_LOCK:
            if _GLOBAL_LIMITER is None:
                _GLOBAL_LIMITER = RateLimiter()
    return _GLOBAL_LIMITER


async def rate_limit_dependency(
    request: Request,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """FastAPI route dependency enforcing tier quotas and setting response headers."""
    limiter = get_rate_limiter()
    user_id = user["id"] if user else (request.client.host if request.client else "anonymous")
    role = user.get("role", "user") if user else "user"

    allowed, remaining, retry_after, reset_ts = limiter.check_rate_limit(user_id=user_id, role=role)

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Reset in {retry_after}s.",
            headers={
                "Retry-After": str(retry_after),
                "X-Quota-Remaining": "0",
                "X-Quota-Reset": str(reset_ts),
            },
        )

    quota_info = {
        "remaining": remaining,
        "reset": reset_ts,
    }
    request.state.quota = quota_info
    return quota_info
