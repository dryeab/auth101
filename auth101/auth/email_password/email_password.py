from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...config import AuthConfig
from ...endpoint_registry import Route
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
from ...services.session_service import SessionService
from ...services.token_service import TokenService
from ...services.user_service import UserAlreadyHasEmailPasswordError, UserService

if TYPE_CHECKING:
    from auth101.auth101 import Auth101

    from ...domain.user import User
    from ...hooks.context import HookContext


class EmailPasswordAuth:
    """High-level email/password authentication built on core services.

    This class composes:

    - ``UserService`` for creating and looking up users
    - ``SessionService`` for issuing access/refresh tokens backed by the session table
    - ``TokenService`` for short-lived verification tokens (email verification, reset flows)

    It intentionally stays very small and focuses on three operations:

    - sign up (create user + initial session)
    - sign in (validate email/password + session)
    - validate credentials (password check only)

    All methods are ``async`` and return plain dicts + domain entities so you can
    integrate them into any web framework.
    """

    def __init__(
        self,
        *,
        user_service: UserService,
        session_service: SessionService,
        token_service: TokenService,
    ) -> None:
        self._user_service = user_service
        self._session_service = session_service
        self._token_service = token_service

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------

    async def sign_up(
        self,
        email: str,
        password: str,
        *,
        name: str = "",
        image: str = "",
        email_verified: bool = False,
        is_active: bool = True,
        extra: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        access_expires_in_minutes: int | None = None,
        refresh_expires_in_minutes: int | None = None,
    ) -> dict[str, Any]:
        """Register a new user or link email/password to existing user, then create session.

        Get-or-create: if no user exists, creates user and email/password account. If user exists
        but has no email/password (e.g. signed up with Google), links the email/password account.
        Returns the same dict in both cases.

        Raises:
            UserAlreadyHasEmailPasswordError: if a user with this email already has an
                email/password account (caller should use sign-in).
        """
        user = await self._user_service.get_user_by_email(email)
        if user is None:
            user = await self._user_service.create_user(
                email=email,
                password=password,
                name=name,
                image=image,
                email_verified=email_verified,
                is_active=is_active,
                extra=extra,
            )
        else:
            user = await self._user_service.add_email_password_for_existing_user(email, password)
        session_data = await self._session_service.create_session(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )
        return {"user": user, **session_data}

    async def sign_in(
        self,
        email: str,
        password: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
        access_expires_in_minutes: int | None = None,
        refresh_expires_in_minutes: int | None = None,
    ) -> dict[str, Any] | None:
        """Authenticate a user with email + password and create a session.

        Returns the same shape as ``sign_up`` on success, or ``None`` if the
        credentials are invalid.
        """
        user = await self._user_service.verify_password(email, password)
        if user is None:
            return None

        session_data = await self._session_service.create_session(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )
        return {"user": user, **session_data}

    async def validate_credentials(self, email: str, password: str) -> User | None:
        """Validate email + password and return the corresponding ``User`` or ``None``."""
        return await self._user_service.verify_password(email, password)


def create_email_password_auth(config: AuthConfig) -> EmailPasswordAuth:
    """Wire up core services from an AuthConfig object."""
    user_service = UserService(config.database)
    session_service = SessionService(
        config.database,
        secret_key=config.secret,
        access_token_expires_in_minutes=config.access_token_expires_in,
        refresh_token_expires_in_minutes=config.refresh_token_expires_in,
    )
    token_service = TokenService(config.database)

    return EmailPasswordAuth(
        user_service=user_service,
        session_service=session_service,
        token_service=token_service,
    )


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
