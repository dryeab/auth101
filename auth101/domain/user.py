"""User entity (no password on user; credentials in account table)."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


def _now_utc() -> datetime:
    return datetime.now(UTC)


@dataclass
class User:
    """User model.

    Passwords and OAuth credentials live in the account table (providerId "email_password" etc.).
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    email: str = ""
    email_verified: bool = False
    image: str = ""
    is_active: bool = True
    created_at: datetime = field(default_factory=_now_utc)
    updated_at: datetime = field(default_factory=_now_utc)
    extra: dict[str, Any] = field(default_factory=dict)
