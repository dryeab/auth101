"""Email/password authentication service (password in account table)."""

import uuid
from datetime import datetime, timedelta
from typing import Any, Dict

from ...core.types import VALIDATION_ERROR, USER_EXISTS, INVALID_CREDENTIALS
from ...providers.storage.base import AccountStore, SessionStore, UserStore
from ...security.hashing import DEFAULT_PWD_CTX, hash_password, verify_password
from ...security.tokens import create_access_token, create_refresh_token
from ..account.models import Account
from .models import User

CREDENTIAL_PROVIDER_ID = "credential"


def error_response(message: str, code: str) -> Dict[str, Any]:
    """Create a standardized error response."""
    return {"error": {"message": message, "code": code}}


def user_to_dict(user: User) -> Dict[str, Any]:
    """Convert a User model to a dictionary for API responses."""
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "email_verified": user.email_verified,
        "image": user.image or "",
        "is_active": user.is_active,
    }


class EmailPasswordService:
    """Service for email/password authentication; credentials stored in account table."""

    def __init__(
        self,
        store: UserStore,
        account_store: AccountStore,
        session_store: SessionStore,
        secret: str,
        access_token_expires_in: int,
        refresh_token_expires_in: int,
    ) -> None:
        self._store = store
        self._account_store = account_store
        self._session_store = session_store
        self._secret = secret
        self._access_token_expires_in = access_token_expires_in
        self._refresh_token_expires_in = refresh_token_expires_in

    def sign_up(self, email: str, password: str) -> Dict[str, Any]:
        email = email.lower().strip() if email else ""
        if not email or not password:
            return error_response("Email and password are required", VALIDATION_ERROR)

        if self._store.get_user_by_email(email):
            return error_response("User already exists", USER_EXISTS)

        now = datetime.utcnow()
        user = User(
            name="",
            email=email,
            email_verified=False,
            image="",
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        user = self._store.create_user(user)

        account = Account(
            id=str(uuid.uuid4()),
            account_id=email,
            provider_id=CREDENTIAL_PROVIDER_ID,
            user_id=user.id,
            password=hash_password(password, DEFAULT_PWD_CTX),
            created_at=now,
            updated_at=now,
        )
        self._account_store.create_account(account)

        return self._issue_tokens(user)

    def sign_in(self, email: str, password: str) -> Dict[str, Any]:
        email = email.lower().strip() if email else ""
        user = self._store.get_user_by_email(email)
        if not user:
            return error_response("Invalid email or password", INVALID_CREDENTIALS)
        account = self._account_store.get_account_by_user_and_provider(
            user.id, CREDENTIAL_PROVIDER_ID
        )
        if not account or not account.password or not verify_password(
            password, account.password, DEFAULT_PWD_CTX
        ):
            return error_response("Invalid email or password", INVALID_CREDENTIALS)
        return self._issue_tokens(user)

    def _issue_tokens(self, user: User) -> Dict[str, Any]:
        jti = str(uuid.uuid4())
        expires_at = datetime.utcnow() + timedelta(minutes=self._refresh_token_expires_in)
        self._session_store.create_session(user_id=user.id, jti=jti, expires_at=expires_at)

        access_token = create_access_token(
            user_id=user.id,
            secret_key=self._secret,
            email=user.email,
            expires_in_minutes=self._access_token_expires_in,
        )
        refresh_token = create_refresh_token(
            user_id=user.id,
            secret_key=self._secret,
            jti=jti,
            email=user.email,
            expires_in_minutes=self._refresh_token_expires_in,
        )
        expires_in_seconds = self._access_token_expires_in * 60
        return {
            "user": user_to_dict(user),
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": expires_in_seconds,
        }
