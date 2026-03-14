"""OAuth state store.

Single record: identifier=state, value=code_verifier.
Uses database storage.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...adapters.db.base import AuthDatabaseAdapter


OAUTH_STATE_TTL_SECONDS = 600


def _is_expired(expires_at: datetime) -> bool:
    """Return True if the given datetime is in the past."""
    now = datetime.now(UTC)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at < now


async def set_state(
    state: str,
    code_verifier: str,
    db: AuthDatabaseAdapter,
) -> None:
    """Store OAuth state with code_verifier in a single record."""
    expires_at = datetime.now(UTC) + timedelta(seconds=OAUTH_STATE_TTL_SECONDS)

    await db.tokens.create(
        {
            "identifier": state,
            "value": code_verifier,
            "expires_at": expires_at,
        }
    )


async def consume_state(state: str, db: AuthDatabaseAdapter) -> str | None:
    """Validate and consume OAuth state. Returns parsed data or None."""

    verification = await db.tokens.get_by_identifier(state)

    if verification is None:
        return None

    if _is_expired(verification.expires_at):
        await db.tokens.delete(verification.id)
        return None

    code_verifier = verification.value

    await db.tokens.delete(verification.id)

    return code_verifier
