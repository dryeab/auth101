"""OAuth state store for CSRF protection.

Uses database storage by default (via TokenRepository/verifications table),
matching better-auth's approach. Works across workers, servers, and serverless.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...adapters.db.base import AuthDatabaseAdapter

OAUTH_STATE_IDENTIFIER = "oauth_state"
OAUTH_STATE_TTL_SECONDS = 600


async def set_state(state: str, db: AuthDatabaseAdapter) -> None:
    """Store a state value for OAuth CSRF protection in the database.

    State expires after OAUTH_STATE_TTL_SECONDS. Works across workers/servers.
    """
    expires_at = datetime.now(UTC) + timedelta(seconds=OAUTH_STATE_TTL_SECONDS)
    await db.tokens.create(
        {
            "identifier": OAUTH_STATE_IDENTIFIER,
            "value": state,
            "expires_at": expires_at,
        }
    )


def _is_expired(expires_at: datetime) -> bool:
    """Return True if the given datetime (expires_at) is in the past."""
    expires_at_cmp = expires_at.replace(tzinfo=UTC) if expires_at.tzinfo is None else expires_at
    return expires_at_cmp < datetime.now(UTC)


async def consume_state(state: str, db: AuthDatabaseAdapter) -> bool:
    """Validate and consume a state value from the database.

    Returns True if valid and not expired, False otherwise.
    State is deleted on use (one-time consumption).
    """
    verification = await db.tokens.get_by_identifier_and_value(OAUTH_STATE_IDENTIFIER, state)
    if verification is None:
        return False
    if _is_expired(verification.expires_at):
        await db.tokens.delete(verification.id)
        return False
    await db.tokens.delete(verification.id)
    return True
