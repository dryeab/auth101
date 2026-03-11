"""Account entity"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Account:
    """Per-provider account linking a user to an authentication provider (such as email/password or OAuth) and the credentials issued for that provider."""

    id: str  # Unique identifier for each account.
    user_id: str  # The ID of the user.
    account_id: str  # The ID of the account as provided by the SSO or equal to userId for credential accounts.
    provider_id: str  # The ID of the provider.
    access_token: str | None = None  # The access token of the account. Returned by the provider.
    refresh_token: str | None = None  # The refresh token of the account. Returned by the provider.
    access_token_expires_at: datetime | None = None  # The time when the access token expires.
    refresh_token_expires_at: datetime | None = None  # The time when the refresh token expires.
    scope: str | None = None  # The scope of the account. Returned by the provider.
    id_token: str | None = None  # The ID token returned from the provider.
    password: str | None = (
        None  # The password of the account. Mainly used for email and password authentication.
    )
    created_at: datetime | None = None  # Timestamp of when the account was created.
    updated_at: datetime | None = None  # Timestamp of when the account was updated.
