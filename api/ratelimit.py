"""api/ratelimit.py -- token-bucket rate limiter (stdlib only).

RateLimiter enforces two independent limits:
  - per_client: at most N calls per client in a rolling window_seconds window
  - global_per_hour: at most M calls across all clients in a rolling 3600 s window

client_key() extracts the caller identity from request headers.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque
from typing import Callable


class RateLimiter:
    """Sliding-window rate limiter, thread-safe, stdlib only."""

    def __init__(
        self,
        per_client: int = 8,
        window_seconds: float = 60.0,
        global_per_hour: int = 400,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = 10000,
    ) -> None:
        self._per_client = per_client
        self._window = window_seconds
        self._global_limit = global_per_hour
        self._clock = clock
        self._max_clients = max_clients
        self._lock = threading.Lock()
        # client key -> deque of timestamps (LRU order: newest at the end)
        self._clients: OrderedDict[str, deque[float]] = OrderedDict()
        # global timestamps over the last 3600 s
        self._global: deque[float] = deque()

    def allow(self, client: str) -> bool:
        """Return True and record the call if both limits allow it; else False."""
        now = self._clock()
        with self._lock:
            # Prune global window (3600 s)
            cutoff_global = now - 3600.0
            while self._global and self._global[0] <= cutoff_global:
                self._global.popleft()

            if len(self._global) >= self._global_limit:
                return False

            # Prune stale clients from the front (oldest last-seen first)
            cutoff_client = now - self._window
            while self._clients:
                oldest_key, oldest_q = next(iter(self._clients.items()))
                if oldest_q and oldest_q[-1] > cutoff_client:
                    break
                del self._clients[oldest_key]

            # Prune per-client window
            q = self._clients.get(client)
            is_new = q is None
            if q is None:
                q = deque()
            else:
                while q and q[0] <= cutoff_client:
                    q.popleft()

            if len(q) >= self._per_client:
                # Refused -- do not insert a new client and do not move_to_end
                return False

            if is_new:
                # Enforce max_clients cap (drop oldest) only when inserting a new client
                while len(self._clients) >= self._max_clients:
                    self._clients.popitem(last=False)
                self._clients[client] = q
            else:
                self._clients.move_to_end(client)

            # Both limits pass -- record
            q.append(now)
            self._global.append(now)

            return True


def client_key(headers: object, fallback: str) -> str:
    """Return the first comma-separated value of x-forwarded-for, else fallback.

    The result is at most 64 characters long.

    headers may be any Mapping-like object that supports .get().
    """
    xff = ""
    if hasattr(headers, "get"):
        raw = headers.get("x-forwarded-for") or headers.get("X-Forwarded-For") or ""
        xff = raw.split(",")[0].strip()
    key = xff if xff else fallback
    return key[:64]
