"""Formal plugin interface (better-auth style)."""

from __future__ import annotations

from abc import ABC
from typing import Any, Dict, List

from ..api import Route
from ..endpoint_registry import CORE_ENDPOINT_NAMES


class Auth101Plugin(ABC):
    """Abstract base class for Auth101 plugins.

    endpoints: name -> Route. Use a key in CORE_ENDPOINT_NAMES (e.g. sign_in_email)
    to override the core handler; other keys add new routes.

    schema: optional better-auth style schema for plugin tables. If provided,
    the adapter can create typed tables; keys are table names, values are
    table definitions with "fields" (name -> { type, required?, unique?, references? }).
    """

    def __init__(
        self,
        id: str,
        endpoints: Dict[str, Route] | None = None,
        hooks: Dict[str, List[Any]] | None = None,
        schema: Dict[str, Any] | None = None,
    ):
        self.id = id
        self.endpoints = endpoints or {}
        self.hooks = hooks or {}
        self.schema = schema
