"""Verification entity"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Verification:
    """Time-limited verification record for actions such as email verification and password reset."""

    id: str  # Unique identifier for each verification.
    identifier: str  # The identifier for the verification request.
    value: str  # The value to be verified.
    expires_at: datetime  # The time when the verification request expires.
    created_at: datetime | None = None  # Timestamp of when the verification request was created.
    updated_at: datetime | None = None  # Timestamp of when the verification request was updated.
