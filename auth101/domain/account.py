"""Account entity (one row per provider per user; password/OAuth here)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Account:
    """Account links a user to a provider (e.g. email_password, google). Password hash for email_password provider."""

    id: str
    account_id: str  # provider's account id (e.g. user email for email_password)
    provider_id: str  # e.g. "email_password", "google"
    user_id: str
    password: str | None = None  # for email_password provider
    access_token: str | None = None
    refresh_token: str | None = None
    id_token: str | None = None
    access_token_expires_at: datetime | None = None
    refresh_token_expires_at: datetime | None = None
    scope: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
