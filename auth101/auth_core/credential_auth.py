from __future__ import annotations

from typing import Any, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .domain import User
    from .hooks.hook_manager import HookManager
    from .service.session_service import SessionService
    from .service.token_service import TokenService
    from .service.user_service import UserService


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
        hook_manager: Optional["HookManager"] = None,
    ) -> None:
        self._user_service = user_service
        self._session_service = session_service
        self._token_service = token_service
        self._hook_manager = hook_manager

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
        data = {
            "email": email,
            "password": password,
            "name": name,
            "image": image,
            "email_verified": email_verified,
            "is_active": is_active,
            "extra": extra,
        }
        if self._hook_manager:
            await self._hook_manager.emit("user.create.before", data=data)
        user = await self._user_service.create_user(
            email=email,
            password=password,
            name=name,
            image=image,
            email_verified=email_verified,
            is_active=is_active,
            extra=extra,
        )
        if self._hook_manager:
            await self._hook_manager.emit("user.create.after", user=user)

        if self._hook_manager:
            await self._hook_manager.emit("session.create.before", user=user)
        session_data = await self._session_service.create_session(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )
        if self._hook_manager:
            await self._hook_manager.emit(
                "session.create.after",
                user=user,
                session=session_data.get("session"),
                session_data=session_data,
            )

        # ``session_data`` already includes: session, access_token, refresh_token, expires_in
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
        if self._hook_manager:
            await self._hook_manager.emit("login.before", email=email)
        user = await self._user_service.verify_password(email, password)
        if user is None:
            return None

        if self._hook_manager:
            await self._hook_manager.emit("session.create.before", user=user)
        session_data = await self._session_service.create_session(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )
        if self._hook_manager:
            await self._hook_manager.emit(
                "session.create.after",
                user=user,
                session=session_data.get("session"),
                session_data=session_data,
            )
            await self._hook_manager.emit(
                "login.after",
                user=user,
                session=session_data.get("session"),
                session_data=session_data,
            )

        return {"user": user, **session_data}

    async def validate_credentials(self, email: str, password: str) -> Optional["User"]:
        """Validate email + password and return the corresponding ``User`` or ``None``."""
        return await self._user_service.verify_password(email, password)

    # ------------------------------------------------------------------
    # JS-style naming aliases (for symmetry with docs / other SDKs)
    # ------------------------------------------------------------------

    async def signUp(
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
        return await self.sign_up(
            email,
            password,
            name=name,
            image=image,
            email_verified=email_verified,
            is_active=is_active,
            extra=extra,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )

    async def signIn(
        self,
        email: str,
        password: str,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        return await self.sign_in(
            email,
            password,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )

    async def validateCredentials(self, email: str, password: str) -> Optional["User"]:
        return await self.validate_credentials(email, password)