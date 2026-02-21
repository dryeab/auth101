"""Session model and utilities."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Session:
    """Session model representing an authenticated user session.
    
    This is a lightweight representation of a session derived from JWT token.
    In a stateless JWT setup, sessions are not stored server-side.
    """
    user_id: str
    email: str
    token: str
    expires_at: Optional[int] = None
