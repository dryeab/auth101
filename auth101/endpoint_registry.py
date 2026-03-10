"""
Named endpoint registry.

Core endpoints have stable names; plugins override by name. Overridden endpoints
keep the default path so the client URL stays the same.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

# Reserved names for core auth. Plugins use these keys to override the default handler.
CORE_ENDPOINT_NAMES = frozenset(
    {
        "sign_up_email",
        "sign_in_email",
        "get_session",
        "refresh",
        "sign_out",
    }
)

# Default method and path for each core endpoint. Overrides keep this path.
DEFAULT_CORE_PATHS: dict[str, tuple[str, str]] = {
    "sign_up_email": ("POST", "/sign-up/email"),
    "sign_in_email": ("POST", "/sign-in/email"),
    "get_session": ("GET", "/session"),
    "refresh": ("POST", "/refresh"),
    "sign_out": ("POST", "/sign-out"),
}

# Stable order for core slots (resolution order for find_route).
CORE_ORDER = ("sign_up_email", "sign_in_email", "get_session", "refresh", "sign_out")


class Route:
    """A single HTTP route: method, path, and async handler."""

    def __init__(
        self,
        path: str,
        method: str,
        handler: Callable[..., Awaitable[Any]],
    ) -> None:
        """Store route. path is normalized to start with /; method is uppercased."""
        self.path = path if path.startswith("/") else "/" + path.strip("/")
        self.method = method.upper()
        self.handler = handler


class EndpointRegistry:
    """
    Registry of named endpoints. Core endpoints can be overridden by plugins
    using the same name; override keeps the default path.
    """

    def __init__(self) -> None:
        # name -> Route for core endpoints
        self._core: dict[str, Route] = {}
        # List[Route] for plugin-only (non-core) endpoints
        self._custom: list[Route] = []

    def register_core(self, name: str, route: Route) -> None:
        """Register a core endpoint by name."""
        if name not in CORE_ENDPOINT_NAMES:
            raise ValueError(
                f"Unknown core endpoint name: {name!r}. Reserved: {sorted(CORE_ENDPOINT_NAMES)}"
            )
        self._core[name] = route

    def register_plugin_endpoint(self, name: str, route: Route) -> None:
        """
        Register a plugin endpoint by name.
        If name is a core name, overrides the core handler (path stays the default).
        Otherwise adds a new custom route.
        """
        if name in CORE_ENDPOINT_NAMES:
            self._core[name] = route
        else:
            self._custom.append(route)

    def find_route(self, method: str, path: str) -> Route | None:
        """Resolve (method, path) to a route. Core slots first (in order), then custom."""
        method = method.upper()
        path = path if path.startswith("/") else "/" + path.strip("/")
        for name in CORE_ORDER:
            if name not in self._core:
                continue
            route = self._core[name]
            if route.method == method and route.path == path:
                return route
        for route in self._custom:
            if route.method == method and route.path == path:
                return route
        return None
