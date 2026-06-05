"""Request-scoped hook context."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from auth101.auth101 import Auth101


@dataclass
class Context:
    """Context passed to request handlers.

    Mirrors path, method, body, headers, query; request holds the raw
    framework request. context holds auth-specific data (session, new_session, returned, etc.).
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
        """Return the first value for the given header name (case-insensitive), or None."""
        if not self.headers:
            return None
        return self.headers.get(name) or self.headers.get(name.lower())
