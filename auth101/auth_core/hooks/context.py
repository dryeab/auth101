"""Request-scoped hook context."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from auth101.auth101 import Auth101


@dataclass
class HookContext:
    """Context passed to before/after request hooks.

    Mirrors ctx: path, method, body, headers, query,
    and an auth-specific context (session, new_session, etc.).
    """

    path: str
    method: str
    body: dict[str, Any] | None = None
    headers: dict[str, str] | None = None
    query: dict[str, str] | None = None
    request: Any = None
    auth: Auth101 | None = None
    # Auth-specific context (set by pipeline: session, new_session, returned, etc.)
    context: dict[str, Any] = field(default_factory=dict)

    def get_header(self, name: str) -> str | None:
        if not self.headers:
            return None
        return self.headers.get(name) or self.headers.get(name.lower())


def create_auth_middleware(
    handler: Callable[..., Awaitable[Any]],
) -> Callable[..., Awaitable[Any]]:
    """Wrap a handler for use as a before/after hook. Returns the handler as-is."""
    return handler
