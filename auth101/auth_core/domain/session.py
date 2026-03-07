"""Session entity (token, expiresAt, userId, ipAddress, userAgent)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Session:
    """Stored session. token is the session/refresh identifier (we use jti as token)."""

    id: str
    token: str  # unique session token (same as jti for refresh flow)
    expires_at: datetime
    user_id: str
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
