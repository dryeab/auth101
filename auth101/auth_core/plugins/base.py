"""Formal plugin interface (better-auth style)."""

from __future__ import annotations

from abc import ABC
from typing import Any, Dict, List

from ..api import Route


class Auth101Plugin(ABC):
    """Abstract base class for Auth101 plugins."""

    def __init__(
        self, id: str, endpoints: Dict[str: Route] = [], hooks: Dict[str, List[Any]] = {}
    ):
        self.id = id
        self.endpoints = endpoints
        self.hooks = hooks
