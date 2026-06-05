"""User entity"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    """Application user containing identity and profile information."""

    id: str  # Unique identifier for each user.
    name: str  # User's chosen display name.
    email: str  # User's email address for communication and login.
    image: str  # User's image URL.
    created_at: datetime  # Timestamp of when the user account was created.
    updated_at: datetime  # Timestamp of the last update to the user's information.
    email_verified: bool = False  # Whether the user's email is verified.
