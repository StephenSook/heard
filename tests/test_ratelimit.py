"""tests/test_ratelimit.py -- unit tests for api/ratelimit.py."""

from __future__ import annotations

import pytest

from api.ratelimit import RateLimiter, client_key


class FakeClock:
    def __init__(self, t: float = 0.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def test_per_client_limit():
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=8, window_seconds=60.0, global_per_hour=400, clock=clock)
    for i in range(8):
        assert rl.allow("alice") is True, f"call {i+1} should pass"
    assert rl.allow("alice") is False, "9th call should fail"


def test_per_client_resets_after_window():
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=8, window_seconds=60.0, global_per_hour=400, clock=clock)
    for _ in range(8):
        rl.allow("alice")
    # Advance past the window
    clock.t = 61.0
    assert rl.allow("alice") is True, "call after window expiry should pass"


def test_two_clients_counted_apart():
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=3, window_seconds=60.0, global_per_hour=400, clock=clock)
    for _ in range(3):
        rl.allow("alice")
    # alice is now at limit; bob is not
    assert rl.allow("alice") is False
    assert rl.allow("bob") is True


def test_global_limit():
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=10, window_seconds=60.0, global_per_hour=3, clock=clock)
    assert rl.allow("alice") is True
    assert rl.allow("bob") is True
    assert rl.allow("carol") is True
    # 4th call from any client must fail
    assert rl.allow("dave") is False
    assert rl.allow("alice") is False


def test_global_limit_resets_after_hour():
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=10, window_seconds=60.0, global_per_hour=3, clock=clock)
    for c in ("a", "b", "c"):
        rl.allow(c)
    clock.t = 3601.0
    assert rl.allow("new") is True


def test_refused_call_not_recorded():
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=2, window_seconds=60.0, global_per_hour=400, clock=clock)
    rl.allow("alice")
    rl.allow("alice")
    # Refused -- must not be recorded
    assert rl.allow("alice") is False
    # Advance window; only 2 slots should have been used, so after reset it should work
    clock.t = 61.0
    assert rl.allow("alice") is True


def test_client_key_first_ip():
    headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.1"}
    assert client_key(headers, "fallback") == "203.0.113.7"


def test_client_key_empty_header_fallback():
    headers = {"x-forwarded-for": ""}
    assert client_key(headers, "myhost") == "myhost"


def test_client_key_missing_header_fallback():
    headers: dict = {}
    assert client_key(headers, "myhost") == "myhost"


def test_client_key_max_64():
    headers = {"x-forwarded-for": "A" * 100}
    assert len(client_key(headers, "x")) == 64


# ---------------------------------------------------------------------------
# B25b: stale-client pruning and max_clients cap
# ---------------------------------------------------------------------------

def test_stale_clients_pruned_on_next_call():
    """50 clients each call once; after the window elapses, one new call leaves exactly 1 entry."""
    clock = FakeClock(0.0)
    rl = RateLimiter(
        per_client=10,
        window_seconds=60.0,
        global_per_hour=10000,
        clock=clock,
        max_clients=10000,
    )
    for i in range(50):
        rl.allow(f"client-{i}")
    # Advance past the window
    clock.t = 61.0
    rl.allow("new-client")
    assert len(rl._clients) == 1


def test_max_clients_cap_and_per_client_still_refused():
    """With max_clients=3, five distinct clients in one window leave at most 3 entries.
    A client whose entry survives and is at its per-client limit is still refused.
    """
    clock = FakeClock(0.0)
    rl = RateLimiter(
        per_client=1,
        window_seconds=60.0,
        global_per_hour=10000,
        clock=clock,
        max_clients=3,
    )
    for i in range(5):
        rl.allow(f"client-{i}")
    assert len(rl._clients) <= 3
    # client-4 is the most recently seen; it used its one slot -- must be refused
    assert rl.allow("client-4") is False


# ---------------------------------------------------------------------------
# B25d: allow() order bugs
# ---------------------------------------------------------------------------

def test_refused_call_does_not_evict_another_client():
    """max_clients=2, A at its limit, then B, then A again: A is refused; B still present."""
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=1, window_seconds=60.0, global_per_hour=10000, clock=clock, max_clients=2)
    rl.allow("A")          # A uses its one slot
    rl.allow("B")          # B takes one slot; map is [A, B]
    result = rl.allow("A") # A is at limit -- must be refused
    assert result is False
    # B must still be in the map (A's refused call must not evict B)
    assert "B" in rl._clients
    assert "A" in rl._clients


def test_refused_call_does_not_change_key_order():
    """A refused call must not move a client to the end of the map."""
    clock = FakeClock(0.0)
    rl = RateLimiter(per_client=1, window_seconds=60.0, global_per_hour=10000, clock=clock, max_clients=10)
    rl.allow("A")  # A at limit
    rl.allow("B")
    # Map order before refused call
    before = list(rl._clients.keys())
    rl.allow("A")  # refused
    after = list(rl._clients.keys())
    assert before == after

