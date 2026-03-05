"""API helpers: errors, request/response, route creation, cookies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List, Optional, Sequence, Tuple, Union
from .endpoint_registry import Route

# HttpOnly cookie names (no config params)
COOKIE_ACCESS = "auth101_access"
COOKIE_REFRESH = "auth101_refresh"


def parse_cookie(cookie_header: Optional[str]) -> Dict[str, str]:
    """Parse Cookie header into a dict of name -> value."""
    out: Dict[str, str] = {}
    if not cookie_header or not cookie_header.strip():
        return out
    for part in cookie_header.split(";"):
        part = part.strip()
        if "=" in part:
            key, _, val = part.partition("=")
            out[key.strip()] = val.strip()
    return out


def _set_cookie_value(name: str, value: str, max_age: int) -> str:
    """Build Set-Cookie header value (HttpOnly, SameSite=Lax, Path=/)."""
    parts = [f"{name}={value}", "Path=/", "HttpOnly", "SameSite=Lax"]
    if max_age == 0:
        parts.append("Max-Age=0")
    else:
        parts.append(f"Max-Age={max_age}")
    return "; ".join(parts)


def make_session_cookies(
    access_token: str,
    refresh_token: str,
    access_expires_minutes: int,
    refresh_expires_minutes: int,
) -> List[Tuple[str, str, int]]:
    """Return list of (name, value, max_age_seconds) for access and refresh cookies."""
    return [
        (COOKIE_ACCESS, access_token, access_expires_minutes * 60),
        (COOKIE_REFRESH, refresh_token, refresh_expires_minutes * 60),
    ]


def clear_session_cookies() -> List[Tuple[str, str, int]]:
    """Return list of (name, value, max_age) to clear access and refresh cookies."""
    return [
        (COOKIE_ACCESS, "", 0),
        (COOKIE_REFRESH, "", 0),
    ]


def cookie_tuples_to_headers(cookie_tuples: List[Tuple[str, str, int]]) -> List[Tuple[str, str]]:
    """Convert (name, value, max_age) list to [('Set-Cookie', value), ...]."""
    return [
        ("Set-Cookie", _set_cookie_value(n, v, max_age))
        for n, v, max_age in cookie_tuples
    ]


def session_cookie_headers(
    access_token: str,
    refresh_token: str,
    config: Any,
) -> List[Tuple[str, str]]:
    """Build Set-Cookie headers for a new session from config TTLs."""
    access_exp = getattr(config, "access_token_expires_in", 60)
    refresh_exp = getattr(config, "refresh_token_expires_in", 60 * 24 * 7)
    tuples = make_session_cookies(access_token, refresh_token, access_exp, refresh_exp)
    return cookie_tuples_to_headers(tuples)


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
    """Response from handle_request. headers: dict or list of (name, value) for multiple same-name headers (e.g. Set-Cookie)."""

    status: int = 200
    body: Any = None  # dict -> JSON
    headers: Optional[Union[Dict[str, str], List[Tuple[str, str]]]] = None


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
    """Create a route for use in plugins.

    path: e.g. "/my-plugin/hello"
    method: "GET" or "POST"
    handler: async (ctx) -> dict | response; receives context with path, body, context, etc.
    """
    return Route(method, path, handler)
