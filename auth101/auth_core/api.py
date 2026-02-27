"""API helpers: errors, request/response, route creation (better-auth style)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Optional
from .endpoint_registry import Route


@dataclass
class AuthRequest:
    """Minimal request for handle_request (framework-agnostic)."""

    method: str
    path: str
    body: Optional[Dict[str, Any]] = None
    headers: Optional[Dict[str, str]] = None
    query: Optional[Dict[str, str]] = None
    raw: Any = None  # Original framework request (e.g. FastAPI Request)


@dataclass
class AuthResponse:
    """Response from handle_request."""

    status: int = 200
    body: Any = None  # dict -> JSON
    headers: Optional[Dict[str, str]] = None


def _json_safe(obj: Any) -> Any:
    """Convert dataclasses and datetime to JSON-serializable form."""
    from dataclasses import is_dataclass, asdict
    from datetime import datetime, date

    if is_dataclass(obj) and not isinstance(obj, type):
        return {k: _json_safe(v) for k, v in asdict(obj).items()}
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    return obj


class APIError(Exception):
    """HTTP API error for auth endpoints."""

    def __init__(self, code: str, message: str = "", status: int = 400):
        self.code = code
        self.message = message
        self.status = status
        super().__init__(message)

    @staticmethod
    def bad_request(message: str = "Bad request") -> "APIError":
        return APIError("BAD_REQUEST", message, 400)

    @staticmethod
    def unauthorized(message: str = "Unauthorized") -> "APIError":
        return APIError("UNAUTHORIZED", message, 401)

    @staticmethod
    def forbidden(message: str = "Forbidden") -> "APIError":
        return APIError("FORBIDDEN", message, 403)

    @staticmethod
    def not_found(message: str = "Not found") -> "APIError":
        return APIError("NOT_FOUND", message, 404)



def create_route(
    path: str,
    method: str,
    handler: Callable[..., Awaitable[Any]],
) -> Route:
    """Create a route for use in plugins (better-auth style).

    path: e.g. "/my-plugin/hello"
    method: "GET" or "POST"
    handler: async (ctx) -> dict | response; receives context with path, body, context, etc.
    """
    return Route(method, path, handler)
