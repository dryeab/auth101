from __future__ import annotations

from typing import Any, Dict, Optional, TYPE_CHECKING
from ...api import create_route, _json_safe, APIError

if TYPE_CHECKING:
    from ...domain import User
    from ...service.session_service import SessionService
    from ...service.token_service import TokenService
    from ...service.user_service import UserService
    from auth101.auth101 import Auth101
    from ...hooks.context import HookContext 


class CredentialAuth:
    """High-level email/password authentication built on core services.

    This class composes:

    - ``UserService`` for creating and looking up users
    - ``SessionService`` for issuing access/refresh tokens backed by the session table
    - ``TokenService`` for short-lived verification tokens (email verification, reset flows)

    It intentionally stays very small and focuses on three operations:

    - sign up (create user + initial session)
    - sign in (validate credentials + session)
    - validate credentials (password check only)

    All methods are ``async`` and return plain dicts + domain entities so you can
    integrate them into any web framework.
    """

    def __init__(
        self,
        *,
        user_service: "UserService",
        session_service: "SessionService",
        token_service: "TokenService",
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
        extra: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Register a new user and create an initial session.

        Returns a dict with:

        - ``user``: the created ``User`` entity
        - ``session``: the stored ``Session`` entity
        - ``access_token``: short-lived JWT for API calls
        - ``refresh_token``: long-lived JWT tied to the session row
        - ``expires_in``: access-token TTL in minutes

        ``UserService.create_user`` will raise ``ValueError`` if the user already exists;
        callers can catch and map that to an HTTP error or response object.
        """
        user = await self._user_service.create_user(
            email=email,
            password=password,
            name=name,
            image=image,
            email_verified=email_verified,
            is_active=is_active,
            extra=extra,
        )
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
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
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

    async def validate_credentials(self, email: str, password: str) -> Optional["User"]:
        """Validate email + password and return the corresponding ``User`` or ``None``."""
        return await self._user_service.verify_password(email, password)





def register_core_endpoints(auth: "Auth101") -> None:
    """Register built-in credential endpoints."""

    async def sign_up_email_handler(ctx: HookContext) -> Dict[str, Any]:
        body = ctx.body or {}
        email = (body.get("email") or "").strip()
        password = body.get("password") or ""
        name = (body.get("name") or "").strip()
        if not email or not password:
            raise APIError.bad_request("email and password required")
        try:
            result = await auth.credential_auth.sign_up(
                email=email,
                password=password,
                name=name,
                image=(body.get("image") or "").strip(),
            )
        except ValueError as e:
            raise APIError.bad_request(str(e))
        ctx.context["new_session"] = result
        return _json_safe(result)

    async def sign_in_email_handler(ctx: HookContext) -> Dict[str, Any]:
        body = ctx.body or {}
        email = (body.get("email") or "").strip()
        password = body.get("password") or ""
        if not email or not password:
            raise APIError.bad_request("email and password required")
        result = await auth.credential_auth.sign_in(email=email, password=password)
        if result is None:
            raise APIError.unauthorized("Invalid credentials")
        ctx.context["new_session"] = result
        return _json_safe(result)

    async def get_session_handler(ctx: HookContext) -> Dict[str, Any]:
        token = None
        if ctx.headers:
            auth_header = ctx.headers.get("Authorization") or ctx.headers.get("authorization")
            if auth_header and auth_header.startswith("Bearer "):
                token = auth_header[7:].strip()
        if not token:
            raise APIError.unauthorized("Missing or invalid Authorization header")
        user = await auth.credential_auth._session_service.get_user_for_access_token(token)
        if user is None:
            raise APIError.unauthorized("Invalid or expired token")
        return _json_safe({"user": user})

    async def refresh_handler(ctx: HookContext) -> Dict[str, Any]:
        body = ctx.body or {}
        refresh_token = body.get("refresh_token") or ""
        if not refresh_token:
            raise APIError.bad_request("refresh_token required")
        result = await auth.credential_auth._session_service.refresh_session(refresh_token)
        if result is None:
            raise APIError.unauthorized("Invalid or expired refresh token")
        return _json_safe(result)

    auth.endpoint_registry.register_core("sign_up_email", create_route("/sign-up/email", "POST", sign_up_email_handler))
    auth.endpoint_registry.register_core("sign_in_email", create_route("/sign-in/email", "POST", sign_in_email_handler))
    auth.endpoint_registry.register_core("get_session", create_route("/session", "GET", get_session_handler))
    auth.endpoint_registry.register_core("refresh", create_route("/refresh", "POST", refresh_handler))
