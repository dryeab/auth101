from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...endpoint_registry import Route
from ...hooks.context import HookContext
from ...http import (
    COOKIE_ACCESS,
    COOKIE_REFRESH,
    APIError,
    AuthResponse,
    clear_session_cookies,
    cookie_tuples_to_headers,
    json_safe,
    parse_cookie,
    session_cookie_headers,
)
from ...services.user_service import UserAlreadyHasEmailPasswordError

if TYPE_CHECKING:
    from auth101.auth101 import Auth101


def register_core_endpoints(auth: Auth101) -> None:
    """Register built-in email/password endpoints."""

    async def sign_up_email_handler(ctx: HookContext) -> AuthResponse:
        body = ctx.body or {}
        email = (body.get("email") or "").strip()
        password = body.get("password") or ""
        name = (body.get("name") or "").strip()
        if not email or not password:
            raise APIError.bad_request("email and password required")
        try:
            result = await auth.email_password.sign_up(
                email=email,
                password=password,
                name=name,
                image=(body.get("image") or "").strip(),
            )
        except UserAlreadyHasEmailPasswordError as e:
            raise APIError.bad_request(str(e)) from e
        return AuthResponse(
            status=200,
            body=json_safe({"user": result["user"], "expires_in": result["expires_in"]}),
            headers=session_cookie_headers(
                result["access_token"], result["refresh_token"], auth.config
            ),
        )

    async def sign_in_email_handler(ctx: HookContext) -> AuthResponse:
        body = ctx.body or {}
        email = (body.get("email") or "").strip()
        password = body.get("password") or ""
        if not email or not password:
            raise APIError.bad_request("email and password required")
        result = await auth.email_password.sign_in(email=email, password=password)
        if result is None:
            raise APIError.unauthorized("Invalid credentials")
        return AuthResponse(
            status=200,
            body=json_safe({"user": result["user"], "expires_in": result["expires_in"]}),
            headers=session_cookie_headers(
                result["access_token"], result["refresh_token"], auth.config
            ),
        )

    async def get_session_handler(ctx: HookContext) -> dict[str, Any]:
        token = None
        if ctx.headers:
            cookies = parse_cookie(ctx.headers.get("Cookie") or ctx.headers.get("cookie"))
            token = cookies.get(COOKIE_ACCESS)
            if not token:
                auth_header = ctx.headers.get("Authorization") or ctx.headers.get("authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header[7:].strip()
        if not token:
            raise APIError.unauthorized("Missing or invalid Authorization header or cookie")
        user = await auth.email_password._session_service.get_user_for_access_token(token)
        if user is None:
            raise APIError.unauthorized("Invalid or expired token")
        return json_safe({"user": user})

    async def refresh_handler(ctx: HookContext) -> AuthResponse:
        refresh_token = None
        if ctx.headers:
            cookies = parse_cookie(ctx.headers.get("Cookie") or ctx.headers.get("cookie"))
            refresh_token = cookies.get(COOKIE_REFRESH)
        if not refresh_token and ctx.body:
            refresh_token = (ctx.body or {}).get("refresh_token") or ""
        if not refresh_token:
            raise APIError.bad_request("refresh_token required (cookie or body)")
        result = await auth.email_password._session_service.refresh_session(refresh_token)
        if result is None:
            raise APIError.unauthorized("Invalid or expired refresh token")
        user = await auth.email_password._user_service.get_user_by_id(result["session"].user_id)
        if user is None:
            raise APIError.unauthorized("User not found")
        return AuthResponse(
            status=200,
            body=json_safe({"user": user, "expires_in": result["expires_in"]}),
            headers=session_cookie_headers(
                result["access_token"], result["refresh_token"], auth.config
            ),
        )

    async def sign_out_handler(ctx: HookContext) -> AuthResponse:
        """Clear session cookies via Set-Cookie headers."""
        return AuthResponse(
            status=200,
            body={"success": True},
            headers=cookie_tuples_to_headers(clear_session_cookies()),
        )

    auth.endpoint_registry.register_core(
        "sign_up_email", Route("/sign-up/email", "POST", sign_up_email_handler)
    )
    auth.endpoint_registry.register_core(
        "sign_in_email", Route("/sign-in/email", "POST", sign_in_email_handler)
    )
    auth.endpoint_registry.register_core(
        "get_session", Route("/session", "GET", get_session_handler)
    )
    auth.endpoint_registry.register_core("refresh", Route("/refresh", "POST", refresh_handler))
    auth.endpoint_registry.register_core("sign_out", Route("/sign-out", "POST", sign_out_handler))
