"""Request-scoped hook context (better-auth style)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, Optional


@dataclass
class HookContext:
    """Context passed to before/after request hooks.

    Mirrors better-auth's ctx: path, method, body, headers, query,
    and an auth-specific context (session, new_session, etc.).
    """

    path: str
    method: str
    body: Optional[Dict[str, Any]] = None
    headers: Optional[Dict[str, str]] = None
    query: Optional[Dict[str, str]] = None
    request: Any = None
    auth: Any = None
    # Auth-specific context (set by pipeline: session, new_session, returned, etc.)
    context: Dict[str, Any] = field(default_factory=dict)

    def get_header(self, name: str) -> Optional[str]:
        if not self.headers:
            return None
        return self.headers.get(name) or self.headers.get(name.lower())


def create_auth_middleware(
    handler: Callable[..., Awaitable[Any]],
) -> Callable[..., Awaitable[Any]]:
    """Wrap a handler for use as a before/after hook. Returns the handler as-is."""
    return handler
