from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from ...adapters.db.base import AuthDatabaseAdapter
from ...config import AuthConfig
from ...security.hashing import hash_password, verify_password
from ...security.tokens import generate_session_token

if TYPE_CHECKING:
    from ...domain.user import User

EMAIL_PASSWORD_PROVIDER_ID = "email_password"


class EmailPasswordAuth:
    """High-level email/password authentication built on core services.

    This class composes:

    It intentionally stays very small and focuses on three operations:

    - sign up (create user + initial session)
    - sign in (validate email/password + session)
    - validate credentials (password check only)

    All methods are ``async`` and return plain dicts + domain entities so you can
    integrate them into any web framework.
    """

    def __init__(self, config: AuthConfig) -> None:
        self._config = config
        self._db: AuthDatabaseAdapter = config.database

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
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> dict[str, Any]:
        """Register a new user with email/password, then create session.

        Returns the user and session.

        Raises ValueError: if a user with this email already exists.
        """
        user = await self._db.users.get_by_email(email)
        if user is None:
            password_hash = hash_password(password)
            user = await self._db.users.create(
                {
                    "email": email,
                    "name": name,
                    "image": image,
                }
            )
            await self._db.accounts.create(
                {
                    "user_id": user.id,
                    "provider_id": EMAIL_PASSWORD_PROVIDER_ID,
                    "account_id": user.id,
                    "password": password_hash,
                }
            )
        else:
            raise ValueError("User already has an email/password account")

        # Create a new session
        token = generate_session_token()
        session_exp_minutes = getattr(self._config, "session_expires_in_minutes", 60)
        expires_at = datetime.now(UTC) + timedelta(minutes=session_exp_minutes)
        session = await self._db.sessions.create(
            {
                "user_id": user.id,
                "token": token,
                "expires_at": expires_at,
                "ip_address": ip_address,
                "user_agent": user_agent,
            }
        )
        return {"user": user, "session": session}

    async def sign_in(
        self,
        email: str,
        password: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> dict[str, Any] | None:
        """Authenticate a user with email + password and create a session.

        Returns the same shape as ``sign_up`` on success, or ``None`` if the
        credentials are invalid.
        """
        user = await self._db.users.get_by_email(email)
        if user is None:
            return None

        account = await self._db.accounts.get_by_user_and_provider(
            user.id, EMAIL_PASSWORD_PROVIDER_ID
        )
        if account is None:
            return None
        if account.password is None:
            return None
        if not verify_password(password, account.password):
            return None

        token = generate_session_token()
        session_exp_minutes = getattr(self._config, "session_expires_in_minutes", 60)
        expires_at = datetime.now(UTC) + timedelta(minutes=session_exp_minutes)
        session = await self._db.sessions.create(
            {
                "user_id": user.id,
                "token": token,
                "expires_at": expires_at,
                "ip_address": ip_address,
                "user_agent": user_agent,
            }
        )
        return {"user": user, "session": session}

    async def sign_out(self, token: str) -> None:
        session = await self._db.sessions.get_by_token(token)
        if session is None:
            return
        await self._db.sessions.delete(session.id)

    async def get_authenticated_user(self, token: str) -> User | None:
        session = await self._db.sessions.get_by_token(token)
        if session is None:
            return None

        expires_at = session.expires_at
        now = datetime.now(UTC)
        expires_at_cmp = expires_at.replace(tzinfo=UTC) if expires_at.tzinfo is None else expires_at

        if expires_at_cmp < now:
            return None

        return await self._db.users.get_by_id(session.user_id)
