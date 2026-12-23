"""Sliding-window limiter held in process memory: exact for one API worker (the shipped setup).

Running several workers needs a shared store such as Redis behind this same function.
"""
import time
from collections import defaultdict, deque

from app.core.exceptions import rate_limited

_hits: dict[str, deque[float]] = defaultdict(deque)


def check(bucket: str, limit: int, window: int = 60) -> None:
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
