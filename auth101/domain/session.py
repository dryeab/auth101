"""Session entity"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Session:
    """Represents an authenticated user session for making authenticated requests until it expires or is revoked."""

    id: str  # Unique identifier for each session.
    user_id: str  # The ID of the user.
    token: str  # The unique session token.
    expires_at: datetime  # The time when the session expires.
    ip_address: str | None = None  # The IP address of the device.
    user_agent: str | None = None  # The user agent information of the device.
    created_at: datetime | None = None  # Timestamp of when the session was created.
    updated_at: datetime | None = None  # Timestamp of when the session was updated.
