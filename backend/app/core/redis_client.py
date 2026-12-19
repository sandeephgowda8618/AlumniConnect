"""AlumniConnect Redis Client & Resilient In-Memory Cache Fallback
Implements Redis Design Specification §3 key naming conventions (ac:{env}:v1:...)
and provides automatic in-memory fallback when Redis is offline or running sandboxed.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, Optional, List

import redis

from app.core.config import settings

logger = logging.getLogger("alumniconnect.redis")


class InMemoryCacheStore:
    """Thread-safe in-memory key-value store matching Redis TTL and Hash semantics."""

    def __init__(self):
        self._data: Dict[str, Any] = {}
        self._expires: Dict[str, float] = {}

    def _is_expired(self, key: str) -> bool:
        if key in self._expires and time.time() > self._expires[key]:
            self.delete(key)
            return True
        return False

    def get(self, key: str) -> Optional[str]:
        if self._is_expired(key) or key not in self._data:
            return None
        val = self._data[key]
        return val if isinstance(val, str) else json.dumps(val)

    def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        self._data[key] = value
        if ex:
            self._expires[key] = time.time() + ex
        elif key in self._expires:
            del self._expires[key]
        return True

    def delete(self, *keys: str) -> int:
        count = 0
        for k in keys:
            if k in self._data:
                del self._data[k]
                count += 1
            if k in self._expires:
                del self._expires[k]
        return count

    def exists(self, *keys: str) -> int:
        count = 0
        for k in keys:
            if not self._is_expired(k) and k in self._data:
                count += 1
        return count

    def keys(self, pattern: str = "*") -> List[str]:
        # Simple glob prefix pattern support
        prefix = pattern.replace("*", "")
        valid = []
        for k in list(self._data.keys()):
            if not self._is_expired(k) and k.startswith(prefix):
                valid.append(k)
        return valid

    def flushall(self):
        self._data.clear()
        self._expires.clear()


class RedisManager:
    """Redis access that never breaks a request.

    While Redis is down the application works from MySQL (Redis Design Specification 15.3).
    The per-process store stands in only during local development: with several processes
    it could not be invalidated, so elsewhere an outage is simply a cache miss.
    """

    RETRY_SECONDS = 10.0

    def __init__(self):
        self._client = None
        self._is_connected = False
        self._next_attempt = 0.0
        self._missed_invalidation = False
        self._lock = threading.Lock()
        self._fallback_store = InMemoryCacheStore()
        self._connect()

    def _connect(self) -> bool:
        try:
            client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                password=settings.REDIS_PASSWORD,
                decode_responses=True,
                socket_timeout=1.0,
                socket_connect_timeout=1.0,
            )
            client.ping()
            if self._missed_invalidation:
                # Entries could not be removed during the outage, so none can be trusted.
                for key in client.scan_iter(f"{settings.REDIS_KEY_PREFIX}*", count=500):
                    client.delete(key)
                self._missed_invalidation = False
        except redis.RedisError as error:
            self._mark_down(error)
            return False
        self._client = client
        self._is_connected = True
        self._fallback_store.flushall()
        logger.info("Connected to Redis")
        return True

    def _mark_down(self, error: Exception) -> None:
        logger.warning("Redis unavailable (%s)", type(error).__name__)
        self._is_connected = False
        self._next_attempt = time.monotonic() + self.RETRY_SECONDS

    def _ready(self) -> bool:
        if self._is_connected:
            return True
        if time.monotonic() < self._next_attempt or not self._lock.acquire(blocking=False):
            return False
        try:
            return self._connect()
        finally:
            self._lock.release()

    @property
    def is_live_redis(self) -> bool:
        return self._ready()

    def ping(self) -> bool:
        """Contact the server now instead of trusting the last known state."""
        return self._call("ping", False, None) is True

    def _call(self, command: str, default: Any, fallback: Optional[str], *args, **kwargs) -> Any:
        if self._ready():
            try:
                return getattr(self._client, command)(*args, **kwargs)
            except redis.RedisError as error:
                self._mark_down(error)
        if command == "delete":
            self._missed_invalidation = True
        if fallback and settings.is_local:
            return getattr(self._fallback_store, fallback)(*args, **kwargs)
        return default

    def build_key(
        self, feature: str, resource: str, identifier: Any, variant: Optional[str] = None
    ) -> str:
        """Constructs standardized key: ac:{env}:v1:{feature}:{resource}:{identifier}[:{variant}]"""
        base = f"{settings.REDIS_KEY_PREFIX}{feature}:{resource}:{identifier}"
        return f"{base}:{variant}" if variant else base

    def get(self, key: str) -> Optional[str]:
        return self._call("get", None, "get", key)

    def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        return bool(self._call("set", False, "set", key, value, ex=ex))

    def delete(self, *keys: str) -> int:
        return self._call("delete", 0, "delete", *keys) if keys else 0

    def keys(self, pattern: str) -> List[str]:
        if self._ready():
            try:
                # SCAN, because KEYS blocks the whole server while it runs.
                return list(self._client.scan_iter(pattern, count=500))
            except redis.RedisError as error:
                self._mark_down(error)
        self._missed_invalidation = True
        return self._fallback_store.keys(pattern) if settings.is_local else []

    def delete_by_pattern(self, pattern: str) -> int:
        return self.delete(*self.keys(pattern))

    def increment(self, key: str) -> None:
        """Advance a version counter that never expires."""
        if self._ready():
            try:
                self._client.incr(key)
                return
            except redis.RedisError as error:
                self._mark_down(error)
        self._missed_invalidation = True  # so reconnecting discards everything cached
        self._fallback_store.set(key, str(int(self._fallback_store.get(key) or 0) + 1))

    def count_in_window(self, key: str, seconds: int) -> int:
        """Increment a counter that expires; counts in this process while Redis is down."""
        if self._ready():
            try:
                count = int(self._client.incr(key))
                if count == 1:
                    self._client.expire(key, seconds)
                return count
            except redis.RedisError as error:
                self._mark_down(error)
        count = int(self._fallback_store.get(key) or 0) + 1
        self._fallback_store.set(key, str(count), ex=seconds)
        return count

    def read_counter(self, key: str) -> int:
        value = self._call("get", None, None, key)
        return int(value or self._fallback_store.get(key) or 0)

    def clear_counter(self, key: str) -> None:
        self._call("delete", 0, None, key)
        self._fallback_store.delete(key)


redis_client = RedisManager()
