"""Short-lived OAuth state store for CSRF protection (in-memory)."""

from __future__ import annotations

import time
from typing import Dict

_state_store: Dict[str, float] = {}
TTL_SECONDS = 600


def set_state(state: str) -> None:
    _state_store[state] = time.time()


def consume_state(state: str) -> bool:
    if state not in _state_store:
        return False
    if time.time() - _state_store[state] > TTL_SECONDS:
        del _state_store[state]
        return False
    del _state_store[state]
    return True
