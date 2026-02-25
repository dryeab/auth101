"""Session service: access/refresh tokens backed by the `sessions` table.

Handles:

- creating sessions
- validating sessions
- revoking sessions
- rotating sessions (refresh)

Public API (Python style):

- create_session()
- get_session()
- delete_session()
- refresh_session()

JS-style aliases are provided for symmetry with docs:

- createSession()
- getSession()
- deleteSession()
- refreshSession()
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from ...adapters.db.base import AuthDatabaseAdapter
from ..domain import Session, User
from ..security.tokens import (
    create_access_token,
    create_refresh_token,
    verify_access_token,
    verify_refresh_token,
)


class SessionService:
    """High-level session operations built on top of `AuthDatabaseAdapter`.

    A *session* is a server-side record that backs a refresh token. The
    refresh token carries a `jti` claim which we store as the session's
    `id` **and** `token` so we can:

    - revoke sessions by deleting the row
    - rotate sessions by replacing the row and issuing new tokens
    """

    def __init__(
        self,
        db: AuthDatabaseAdapter,
        *,
        secret_key: str,
        access_token_expires_in_minutes: int = 60,
        refresh_token_expires_in_minutes: int = 60 * 24 * 7,
        algorithm: str = "HS256",
    ) -> None:
        self._db = db
        self._secret_key = secret_key
        self._access_ttl = access_token_expires_in_minutes
        self._refresh_ttl = refresh_token_expires_in_minutes
        self._algorithm = algorithm

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _now(self) -> datetime:
        return datetime.utcnow()

    async def _create_session_row(
        self,
        user_id: str,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        refresh_expires_in_minutes: Optional[int] = None,
        token: Optional[str] = None,
    ) -> Session:
        """Persist a session row and return the `Session` domain object.

        The generated `token` is used as the JWT `jti` for the refresh token.
        For simplicity we store the same value in both `id` and `token`.
        """
        now = self._now()
        lifetime = refresh_expires_in_minutes or self._refresh_ttl
        expires_at = now + timedelta(minutes=lifetime)

        jti = token or str(uuid.uuid4())

        payload: Dict[str, Any] = {
            "id": jti,
            "token": jti,
            "expires_at": expires_at,
            "user_id": user_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "created_at": now,
            "updated_at": now,
        }

        return await self._db.sessions.create(payload)

    def _issue_tokens(
        self,
        user: User,
        session: Session,
        *,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Issue access + refresh tokens for a session."""
        access_ttl = access_expires_in_minutes or self._access_ttl
        refresh_ttl = refresh_expires_in_minutes or self._refresh_ttl

        access_token = create_access_token(
            user_id=user.id,
            secret_key=self._secret_key,
            email=user.email,
            algorithm=self._algorithm,
            expires_in_minutes=access_ttl,
        )
        refresh_token = create_refresh_token(
            user_id=user.id,
            secret_key=self._secret_key,
            jti=session.token,
            email=user.email,
            algorithm=self._algorithm,
            expires_in_minutes=refresh_ttl,
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": access_ttl,
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def create_session(
        self,
        user: User,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Create a new session row and issue access + refresh tokens.

        Returns a dict with:

        - ``session``: the stored `Session`
        - ``access_token``: short-lived JWT for API calls
        - ``refresh_token``: long-lived JWT tied to the session row
        - ``expires_in``: access-token TTL in minutes
        """
        session = await self._create_session_row(
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )
        tokens = self._issue_tokens(
            user,
            session,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )
        return {"session": session, **tokens}

    async def get_session(self, session_id: str) -> Optional[Session]:
        """Return a session by its id (or None)."""
        return await self._db.sessions.get(session_id)

    async def delete_session(self, session_id: str) -> None:
        """Delete a session by its id."""
        await self._db.sessions.delete(session_id)

    async def revoke_user_sessions(self, user_id: str) -> None:
        """Delete all sessions for a given user."""
        await self._db.sessions.delete_user_sessions(user_id)

    async def sign_out(self, access_token: str) -> bool:
        """Validate an access token (no DB changes).

        Returns ``True`` if the token is valid and not expired, otherwise ``False``.
        """
        payload = verify_access_token(
            access_token, self._secret_key, algorithm=self._algorithm
        )
        return payload is not None

    async def get_user_for_access_token(self, access_token: str) -> Optional[User]:
        """Return the `User` for a valid access token, or None."""
        payload = verify_access_token(
            access_token, self._secret_key, algorithm=self._algorithm
        )
        if not payload:
            return None
        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            return None
        return await self._db.users.get_by_id(user_id)

    async def refresh_session(
        self,
        refresh_token: str,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """Rotate a session using a refresh token.

        Validates the refresh token, checks that the corresponding session row
        exists and is not expired, deletes the old session, creates a new one,
        and issues new access + refresh tokens.

        Returns the same shape as `create_session` on success, or ``None`` if
        the token is invalid, the session is missing/expired, or the user no
        longer exists.
        """
        payload = verify_refresh_token(
            refresh_token, self._secret_key, algorithm=self._algorithm
        )
        if not payload:
            return None

        jti = payload.get("jti")
        if not isinstance(jti, str):
            return None

        # Session id is the same as jti.
        session = await self._db.sessions.get(jti)
        if session is None:
            return None

        now = self._now()
        if session.expires_at < now:
            # Clean up expired session and treat as not found.
            await self._db.sessions.delete(jti)
            return None

        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            return None

        user = await self._db.users.get_by_id(user_id)
        if user is None:
            # Optional: revoke orphaned session.
            await self._db.sessions.delete(jti)
            return None

        # Rotate: delete old session, create new session and tokens.
        await self._db.sessions.delete(jti)
        return await self.create_session(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )

    async def revoke_session(self, refresh_token: str) -> bool:
        """Revoke the session identified by a refresh token.

        Returns ``True`` if a session was found and deleted, otherwise ``False``.
        """
        payload = verify_refresh_token(
            refresh_token, self._secret_key, algorithm=self._algorithm
        )
        if not payload:
            return False

        jti = payload.get("jti")
        if not isinstance(jti, str):
            return False

        # Best-effort delete; we don't treat "already deleted" as an error.
        await self._db.sessions.delete(jti)
        return True

    # ------------------------------------------------------------------
    # JS-style naming aliases (for symmetry with docs / other SDKs)
    # ------------------------------------------------------------------

    async def createSession(
        self,
        user: User,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        return await self.create_session(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )

    async def getSession(self, session_id: str) -> Optional[Session]:
        return await self.get_session(session_id)

    async def deleteSession(self, session_id: str) -> None:
        await self.delete_session(session_id)

    async def refreshSession(
        self,
        refresh_token: str,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        access_expires_in_minutes: Optional[int] = None,
        refresh_expires_in_minutes: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        return await self.refresh_session(
            refresh_token,
            ip_address=ip_address,
            user_agent=user_agent,
            access_expires_in_minutes=access_expires_in_minutes,
            refresh_expires_in_minutes=refresh_expires_in_minutes,
        )

# Handles:

#     creating sessions

#     validating sessions

#     revoking sessions

#     rotating sessions




# SessionService
#  ├── createSession()
#  ├── getSession()
#  ├── deleteSession()
#  └── refreshSession()
 
# table
#     sessions