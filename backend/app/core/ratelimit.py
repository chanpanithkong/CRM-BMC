"""Request limits (SEC-19). Counted in Redis when REDIS_URL is set, so every API process shares them; else in this process."""
import logging
import time
import uuid
from collections import defaultdict, deque
from typing import Any, Optional

from app.core.config import get_settings
from app.core.exceptions import rate_limited

log = logging.getLogger("crm.api")
_hits: dict[str, deque[float]] = defaultdict(deque)
_redis: Optional[Any] = None

# One atomic step: forget what left the window, then count this request or say how long to wait.
SLIDING_WINDOW = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
local window = tonumber(ARGV[2]) * 1000
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return math.floor((oldest[2] + window - now) / 1000) + 1
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window)
return 0
"""


async def check(bucket: str, limit: int, window: int = 60) -> None:
    url = get_settings().REDIS_URL
    if url:
        try:
            wait = await _shared(url, bucket, limit, window)
        except Exception as exc:  # noqa: BLE001  a lost Redis must not stop the service: keep counting here
            log.warning("Shared rate limits unavailable (%s); counting in this process", type(exc).__name__)
        else:
            if wait:
                raise rate_limited(int(wait))
            return
    _local(bucket, limit, window)


async def _shared(url: str, bucket: str, limit: int, window: int) -> int:
    global _redis
    if _redis is None:
        from redis.asyncio import Redis

        _redis = Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)
    return await _redis.eval(SLIDING_WINDOW, 1, f"crm:limit:{bucket}", limit, window, uuid.uuid4().hex)


def _local(bucket: str, limit: int, window: int) -> None:
    now = time.monotonic()
    if len(_hits) > 10_000:
        for key in [k for k, q in _hits.items() if not q or now - q[-1] > window]:
            del _hits[key]
    hits = _hits[bucket]
    while hits and now - hits[0] > window:
        hits.popleft()
    if len(hits) >= limit:
        raise rate_limited(int(window - (now - hits[0])) + 1)
    hits.append(now)


def reset() -> None:
    _hits.clear()
