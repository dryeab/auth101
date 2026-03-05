from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from ...adapters.db.base import AuthDatabaseAdapter
from ..domain import Account, User
from ..security import hash_password, verify_password


class UserAlreadyHasCredentialError(ValueError):
    """Raised when a user with this email already has a credential (password) account."""

    def __init__(self, message: str = "user with this email already exists") -> None:
        super().__init__(message)


class UserService:
    """High-level user operations built on top of `AuthDatabaseAdapter`.

    This service is intentionally thin: it delegates persistence to the adapter's
    repositories and focuses on:

    - normalising user data (e.g. lowercasing email)
    - hashing passwords
    - linking users to credential accounts
    - verifying passwords against the credential account
    """

    def __init__(
        self,
        db: AuthDatabaseAdapter,
        *,
        credential_provider_id: str = "credential",
    ) -> None:
        self._db = db
        self._credential_provider_id = credential_provider_id

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _normalise_email(self, email: str) -> str:
        return email.strip().lower()

    def _hash_password(self, password: str) -> str:
        return hash_password(password)

    async def _get_credential_account_for_user(
        self, user_id: str
    ) -> Optional[Account]:
        accounts = await self._db.accounts.get_user_accounts(user_id)
        for account in accounts:
            if account.provider_id == self._credential_provider_id:
                return account
        return None

    async def _link_credential_account(
        self,
        user: User,
        *,
        email: str,
        password: str,
    ) -> Account:
        now = datetime.utcnow()
        password_hash = self._hash_password(password)
        account_data: Dict[str, Any] = {
            "account_id": email,
            "provider_id": self._credential_provider_id,
            "user_id": user.id,
            "password": password_hash,
            "created_at": now,
            "updated_at": now,
        }
        return await self._db.accounts.link(account_data)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def create_user(
        self,
        *,
        email: str,
        password: Optional[str] = None,
        name: str = "",
        image: str = "",
        email_verified: bool = False,
        is_active: bool = True,
        extra: Optional[Dict[str, Any]] = None,
    ) -> User:
        """Create a user and (optionally) link a credential account."""
        normalised_email = self._normalise_email(email)

        # Fail fast if user already exists.
        existing = await self._db.users.get_by_email(normalised_email)
        if existing is not None:
            raise ValueError("user with this email already exists")

        now = datetime.utcnow()
        user_payload: Dict[str, Any] = {
            "email": normalised_email,
            "name": name or "",
            "image": image or "",
            "email_verified": bool(email_verified),
            "is_active": bool(is_active),
            "created_at": now,
            "updated_at": now,
            "extra": extra or {},
        }

        user = await self._db.users.create(user_payload)

        if password:
            await self._link_credential_account(user, email=normalised_email, password=password)

        return user

    async def add_credential_for_existing_user(self, email: str, password: str) -> User:
        """Link a credential (email/password) account to an existing user.

        Use when the user already exists (e.g. created via OAuth) and is now
        signing up with email/password so both methods are linked to one user.

        Raises:
            ValueError: if no user exists for this email, or user already has a
                credential account (they should use sign-in instead).
        """
        normalised_email = self._normalise_email(email)
        user = await self._db.users.get_by_email(normalised_email)
        if user is None:
            raise ValueError("user not found")

        existing_credential = await self._get_credential_account_for_user(user.id)
        if existing_credential is not None:
            raise UserAlreadyHasCredentialError()

        await self._link_credential_account(user, email=normalised_email, password=password)
        return user

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Return user by email, or None."""
        normalised_email = self._normalise_email(email)
        return await self._db.users.get_by_email(normalised_email)

    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Return user by id, or None."""
        return await self._db.users.get_by_id(user_id)

    async def update_user(
        self,
        user_id: str,
        data: Dict[str, Any],
    ) -> User:
        """Update user fields (not password) and return the updated user.

        Password changes are intentionally not handled here because the
        `AccountRepository` interface does not currently expose an update
        operation; password rotation should be done in a dedicated flow
        if/when that capability is added.
        """
        allowed_fields = {
            "email",
            "name",
            "image",
            "email_verified",
            "is_active",
        }

        update_data: Dict[str, Any] = {}
        for key, value in data.items():
            if key in allowed_fields:
                if key == "email" and isinstance(value, str):
                    update_data[key] = self._normalise_email(value)
                else:
                    update_data[key] = value

        if not update_data:
            # Nothing to update – but make sure the user exists.
            user = await self._db.users.get_by_id(user_id)
            if user is None:
                raise ValueError("user not found")
            return user

        return await self._db.users.update(user_id, update_data)

    async def verify_password(self, email: str, password: str) -> Optional[User]:
        """Verify a credential password for the given email.

        Returns:
            - the corresponding `User` if the password is valid
            - `None` if the user/account is missing or the password is invalid
        """
        normalised_email = self._normalise_email(email)

        user = await self._db.users.get_by_email(normalised_email)
        if user is None:
            return None

        account = await self._db.accounts.get(
            self._credential_provider_id,
            normalised_email,
        )
        if account is None or not account.password:
            return None

        if not verify_password(password, account.password):
            return None

        return user

    # ------------------------------------------------------------------
    # JS-style naming aliases (for symmetry with docs / other SDKs)
    # ------------------------------------------------------------------

    async def createUser(
        self,
        *,
        email: str,
        password: Optional[str] = None,
        name: str = "",
        image: str = "",
        email_verified: bool = False,
        is_active: bool = True,
        extra: Optional[Dict[str, Any]] = None,
    ) -> User:
        return await self.create_user(
            email=email,
            password=password,
            name=name,
            image=image,
            email_verified=email_verified,
            is_active=is_active,
            extra=extra,
        )

    async def getUserByEmail(self, email: str) -> Optional[User]:
        return await self.get_user_by_email(email)

    async def getUserById(self, user_id: str) -> Optional[User]:
        return await self.get_user_by_id(user_id)

    async def updateUser(self, user_id: str, data: Dict[str, Any]) -> User:
        return await self.update_user(user_id, data)

    async def verifyPassword(self, email: str, password: str) -> Optional[User]:
        return await self.verify_password(email, password)
