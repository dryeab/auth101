"""Short-lived OAuth state store for CSRF protection (in-memory)."""

from __future__ import annotations

import time

_state_store: dict[str, float] = {}
TTL_SECONDS = 600


def set_state(state: str) -> None:
    """Store a state value for OAuth CSRF protection. Expires after TTL_SECONDS."""
    _state_store[state] = time.time()


def consume_state(state: str) -> bool:
    """Validate and consume a state value. Returns True if valid and not expired, False otherwise."""
    if state not in _state_store:
        return False
    if time.time() - _state_store[state] > TTL_SECONDS:
        del _state_store[state]
        return False
    del _state_store[state]
    return True
