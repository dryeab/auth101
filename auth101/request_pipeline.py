from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .endpoint_registry import Route
from .hooks.context import HookContext
from .http import APIError, AuthRequest, AuthResponse, json_safe

if TYPE_CHECKING:
    from .auth101 import Auth101


async def handle_request(auth: Auth101, request: AuthRequest) -> AuthResponse:
    """Run the request pipeline for a given Auth101 instance and request."""
    path = _normalize_path(request)
    ctx = _create_hook_context(auth, request, path)

    try:
        await auth.hook_manager.run_before_request(ctx)
    except APIError as e:
        return _error_response(e)

    route = _find_route(auth, request, path)
    if route is None:
        return _not_found_response()

    try:
        result = await route.handler(ctx)
    except APIError as e:
        return _error_response(e)

    ctx.context["returned"] = result
    await auth.hook_manager.run_after_request(ctx)

    return _wrap_result(result)


def _normalize_path(request: AuthRequest) -> str:
    """Normalize request path to a canonical form."""
    raw_path = request.path or ""
    path = raw_path.strip("/")
    return f"/{path}" if path else "/"


def _create_hook_context(auth: Auth101, request: AuthRequest, path: str) -> HookContext:
    """Create a HookContext for the given request and normalized path."""
    return HookContext(
        path=path,
        method=request.method.upper(),
        body=request.body,
        headers=request.headers,
        query=request.query,
        request=request.raw,
        auth=auth,
    )


def _find_route(auth: Auth101, request: AuthRequest, path: str) -> Route | None:
    """Look up the route for the given request method and path."""
    return auth.endpoint_registry.find_route(request.method, path)


def _error_response(error: APIError) -> AuthResponse:
    """Convert an APIError into a standardized AuthResponse."""
    return AuthResponse(
        status=error.status,
        body={"code": error.code, "message": error.message},
    )


def _not_found_response() -> AuthResponse:
    """Return a standardized 404 AuthResponse."""
    return AuthResponse(
        status=404,
        body={"code": "NOT_FOUND", "message": "Not found"},
    )


def _wrap_result(result: Any) -> AuthResponse:
    """Wrap a route result into an AuthResponse if needed."""
    if isinstance(result, AuthResponse):
        return result

    body = result if isinstance(result, dict) else json_safe(result)
    return AuthResponse(status=200, body=body)
