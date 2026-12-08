import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class RateLimit:
    """A small in-process sliding-window limiter. Swap for Redis when running several workers."""

    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window = window_seconds
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def __call__(self, request: Request) -> None:
        key = f"{request.url.path}:{request.client.host if request.client else 'unknown'}"
        now = time.monotonic()
        hits = self.hits[key]
        while hits and now - hits[0] > self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try again shortly.")
        hits.append(now)

    def reset(self) -> None:
        self.hits.clear()


auth_limit = RateLimit(limit=20, window_seconds=60)
webhook_limit = RateLimit(limit=600, window_seconds=60)
