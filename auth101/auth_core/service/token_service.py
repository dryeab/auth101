from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import Optional

from ...adapters.db.base import AuthDatabaseAdapter
from ..domain import Verification


class TokenService:
    """High-level operations for verification tokens.

    Tokens are stored in the `verifications` table and are intended to be
    short-lived and *one-time use*.

    The underlying `TokenRepository.use()` operation is defined as
    "validate-and-consume": it will only return a token if it exists and
    is not expired, and it deletes it in the same operation.
    """

    def __init__(
        self,
        db: AuthDatabaseAdapter,
        *,
        default_expires_in_minutes: int = 15,
    ) -> None:
        self._db = db
        self._default_expires_in_minutes = default_expires_in_minutes

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _now(self) -> datetime:
        return datetime.utcnow()

    def _generate_token(self) -> str:
        # URL-safe token suitable for links and emails.
        return secrets.token_urlsafe(32)

    async def _use_token(
        self,
        identifier: str,
        token: str,
    ) -> Optional[Verification]:
        """Use a token once and return the corresponding Verification, if any."""
        verification = await self._db.tokens.use(identifier, token)
        if verification is None:
            return None

        # Safety check: repositories *should* already enforce expiry, but we
        # double-check here to guard against misbehaving implementations.
        if verification.expires_at < self._now():
            return None

        return verification

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def create_verification_token(
        self,
        identifier: str,
        *,
        expires_in_minutes: Optional[int] = None,
        token: Optional[str] = None,
    ) -> Verification:
        """Create and persist a new verification token.

        Args:
            identifier: Logical identifier for the token (e.g. email address).
            expires_in_minutes: Optional override for token lifetime; if not
                provided, `default_expires_in_minutes` is used.
            token: Optional pre-generated token value (for tests); if omitted
                a secure random token is generated.

        Returns:
            The stored `Verification` instance.
        """
        now = self._now()
        lifetime = expires_in_minutes or self._default_expires_in_minutes
        value = token or self._generate_token()
        expires_at = now + timedelta(minutes=lifetime)

        data = {
            "identifier": identifier,
            "value": value,
            "expires_at": expires_at,
            "created_at": now,
            "updated_at": now,
        }

        verification = await self._db.tokens.create(data)
        return verification

    async def validate_token(self, identifier: str, token: str) -> bool:
        """Validate a verification token.

        NOTE: Because the underlying `TokenRepository` only provides a
        `use()` operation, this method *also consumes* the token. It is
        intended for flows where a single validation step is sufficient
        (e.g. verifying an email from a link).
        """
        verification = await self._use_token(identifier, token)
        return verification is not None

    async def consume_token(
        self, identifier: str, token: str
    ) -> Optional[Verification]:
        """Consume a verification token and return its record, if valid.

        This is a thin wrapper around the same underlying "use once"
        operation as `validate_token`, but returns the full `Verification`
        object instead of only a boolean.
        """
        return await self._use_token(identifier, token)

    # ------------------------------------------------------------------
    # JS-style naming aliases (for symmetry with docs / other SDKs)
    # ------------------------------------------------------------------

    async def createVerificationToken(
        self,
        identifier: str,
        *,
        expires_in_minutes: Optional[int] = None,
        token: Optional[str] = None,
    ) -> Verification:
        return await self.create_verification_token(
            identifier=identifier,
            expires_in_minutes=expires_in_minutes,
            token=token,
        )

    async def validateToken(self, identifier: str, token: str) -> bool:
        return await self.validate_token(identifier, token)

    async def consumeToken(
        self, identifier: str, token: str
    ) -> Optional[Verification]:
        return await self.consume_token(identifier, token)
