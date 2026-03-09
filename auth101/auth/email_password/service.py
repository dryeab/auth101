from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...config import AuthConfig
from ...services.session_service import SessionService
from ...services.token_service import TokenService
from ...services.user_service import UserService

if TYPE_CHECKING:
    from ...domain.user import User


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
