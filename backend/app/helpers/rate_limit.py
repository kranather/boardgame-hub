"""Rate limits on the endpoints that can be abused (F4-11).

In-process sliding windows: the app runs with a single worker (see
docs/ARCHITECTURE.md), so no shared store is needed; after a restart the
counters start from zero. Nothing here is logged with the key: the key is an
IP address, a nickname or an email (docs/LOGGING.md).
"""
import logging
import math
import time
from collections import deque
from dataclasses import dataclass, field

from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)

# Upper bound of distinct keys kept per rule, so that memory cannot grow
# without limit under an attack with many addresses.
MAX_KEYS = 10_000

# Replaced by the tests.
_now = time.monotonic


@dataclass
class Rule:
    """At most `limit` events per key in the last `window_seconds`."""

    name: str
    limit: int
    window_seconds: int
    _events: dict[str, deque[float]] = field(default_factory=dict, repr=False)

    def _recent(self, key: str) -> deque[float]:
        events = self._events.get(key)
        if events is None:
            return deque()
        cutoff = _now() - self.window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        if not events:
            del self._events[key]
        return events

    def retry_after(self, key: str) -> int:
        """Seconds to wait before `key` can try again (0 = allowed now)."""
        events = self._recent(key)
        if len(events) < self.limit:
            return 0
        return max(1, math.ceil(events[0] + self.window_seconds - _now()))

    def record(self, key: str) -> None:
        events = self._recent(key)
        if not events:
            if len(self._events) >= MAX_KEYS:
                self._make_room()
            self._events[key] = events
        events.append(_now())

    def reset(self, key: str) -> None:
        self._events.pop(key, None)

    def clear(self) -> None:
        self._events.clear()

    def _make_room(self) -> None:
        for key in list(self._events):
            self._recent(key)
        while len(self._events) >= MAX_KEYS:
            # dicts keep insertion order: the first key is the oldest one
            del self._events[next(iter(self._events))]


LOGIN_IP = Rule("login-ip", limit=10, window_seconds=600)
LOGIN_IDENTIFIER = Rule("login-identifier", limit=10, window_seconds=600)
REGISTER_IP = Rule("register-ip", limit=5, window_seconds=3600)
RESEND_IP = Rule("resend-verification-ip", limit=5, window_seconds=3600)
DIRECT_INVITE_USER = Rule("direct-invite-user", limit=20, window_seconds=600)

ALL_RULES = (LOGIN_IP, LOGIN_IDENTIFIER, REGISTER_IP, RESEND_IP, DIRECT_INVITE_USER)


def reset_all() -> None:
    for rule in ALL_RULES:
        rule.clear()


def client_ip(request: Request) -> str:
    """The real client address (uvicorn --proxy-headers, docs/PRODUCTION.md)."""
    return request.client.host if request.client else "unknown"


def _minutes(seconds: int) -> int:
    return max(1, math.ceil(seconds / 60))


def enforce(rule: Rule, key: str) -> None:
    """429 with Retry-After if `key` has used up the rule."""
    wait = rule.retry_after(key)
    if wait == 0:
        return
    logger.warning("Rate limit reached: %(Rule)s", {"Rule": rule.name})
    minutes = _minutes(wait)
    raise HTTPException(
        status_code=429,
        detail=(
            "Too many attempts. Please wait "
            f"{minutes} minute{'s' if minutes != 1 else ''} and try again."
        ),
        headers={"Retry-After": str(wait)},
    )


def limit_and_count(rule: Rule, key: str) -> None:
    """For endpoints where every request counts: check, then record."""
    enforce(rule, key)
    rule.record(key)
