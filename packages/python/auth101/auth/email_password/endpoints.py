from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...context import Context
from ...endpoint_registry import Route
from ...http import (
    COOKIE_SESSION,
    APIError,
    AuthResponse,
    clear_session_cookies,
    cookie_tuples_to_headers,
    json_safe,
    parse_cookie,
    session_cookie_headers,
)

if TYPE_CHECKING:
    from auth101.auth101 import Auth101


def register_email_password_endpoints(auth: Auth101) -> None:
    """Register built-in email/password endpoints."""

    async def sign_up_email_handler(ctx: Context) -> AuthResponse:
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
        except Exception as e:
            raise APIError.bad_request(str(e)) from e

        return AuthResponse(
            status=200,
            body=json_safe({"user": result["user"]}),
            headers=session_cookie_headers(result["session"].token, auth.config),
        )

    async def sign_in_email_handler(ctx: Context) -> AuthResponse:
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
            body=json_safe({"user": result["user"]}),
            headers=session_cookie_headers(result["session"].token, auth.config),
        )

    async def get_authenticated_user_handler(ctx: Context) -> dict[str, Any]:
        token = None
        if ctx.headers:
            cookies = parse_cookie(ctx.headers.get("Cookie") or ctx.headers.get("cookie"))
            token = cookies.get(COOKIE_SESSION)
            if not token:
                auth_header = ctx.headers.get("Authorization") or ctx.headers.get("authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header[7:].strip()
        if not token:
            raise APIError.unauthorized("Missing or invalid Authorization header or cookie")

        user = await auth.email_password.get_authenticated_user(token)
        if user is None:
            raise APIError.unauthorized("Invalid or expired token")
        return json_safe({"user": user})

    async def sign_out_handler(ctx: Context) -> AuthResponse:
        """Clear session cookies via Set-Cookie headers (idempotent, no auth required)."""
        token = None
        if ctx.headers:
            cookies = parse_cookie(ctx.headers.get("Cookie") or ctx.headers.get("cookie"))
            token = cookies.get(COOKIE_SESSION)
            if not token:
                auth_header = ctx.headers.get("Authorization") or ctx.headers.get("authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header[7:].strip()

        if token:
            await auth.email_password.sign_out(token)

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
        "get_authenticated_user", Route("/me", "GET", get_authenticated_user_handler)
    )
    auth.endpoint_registry.register_core("sign_out", Route("/sign-out", "POST", sign_out_handler))
