"""Tiny in-memory sliding-window rate limiter for expensive endpoints (per process; use Redis in multi-worker deployments)."""
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException


class RateLimiter:
    def __init__(self, limit_getter, window_seconds: int = 3600):
        self.limit_getter, self.window = limit_getter, window_seconds
        self.hits = defaultdict(deque)
        self.lock = Lock()

    def check(self, key) -> None:
        limit, now = self.limit_getter(), time.time()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(429, f"Rate limit reached ({limit} requests per hour). Please try again later.")
            q.append(now)
