"""Email/password authentication service."""

from typing import Any, Dict

from ...core.types import VALIDATION_ERROR, USER_EXISTS, INVALID_CREDENTIALS
from ...providers.storage.base import UserStore
from ...security.hashing import DEFAULT_PWD_CTX, hash_password, verify_password
from ...security.tokens import create_token
from .models import User


def error_response(message: str, code: str) -> Dict[str, Any]:
    """Create a standardized error response."""
    return {"error": {"message": message, "code": code}}


def user_to_dict(user: User) -> Dict[str, Any]:
    """Convert a User model to a dictionary for API responses (excludes password_hash)."""
    return {"id": user.id, "email": user.email, "is_active": user.is_active}


class EmailPasswordService:
    """Service for email/password authentication."""

    def __init__(
        self,
        store: UserStore,
        secret: str,
        token_expires_in: int,
    ) -> None:
        """Initialize the email/password service.

        Args:
            store: User persistence store
            secret: Secret key for JWT token signing
            token_expires_in: Token expiration time in minutes
        """
        self._store = store
        self._secret = secret
        self._token_expires_in = token_expires_in

    def sign_up(self, email: str, password: str) -> Dict[str, Any]:
        """Register a new user.

        Args:
            email: User's email address
            password: User's password (will be hashed)

        Returns:
            ``{"user": {...}, "token": "..."}`` on success
            ``{"error": {"message": ..., "code": ...}}`` on failure
        """
        email = email.lower().strip() if email else ""
        if not email or not password:
            return error_response("Email and password are required", VALIDATION_ERROR)

        if self._store.get_user_by_email(email):
            return error_response("User already exists", USER_EXISTS)

        user = User(email=email, password_hash=hash_password(password, DEFAULT_PWD_CTX))
        user = self._store.create_user(user)
        return {"user": user_to_dict(user), "token": self._issue_token(user)}

    def sign_in(self, email: str, password: str) -> Dict[str, Any]:
        """Authenticate an existing user.

        Args:
            email: User's email address
            password: User's password

        Returns:
            ``{"user": {...}, "token": "..."}`` on success
            ``{"error": {...}}`` on failure
        """
        email = email.lower().strip() if email else ""
        user = self._store.get_user_by_email(email)
        if not user or not verify_password(password, user.password_hash, DEFAULT_PWD_CTX):
            return error_response("Invalid email or password", INVALID_CREDENTIALS)
        return {"user": user_to_dict(user), "token": self._issue_token(user)}

    def _issue_token(self, user: User) -> str:
        """Issue a JWT token for a user."""
        return create_token(
            user_id=user.id,
            secret_key=self._secret,
            expires_in_minutes=self._token_expires_in,
            email=user.email,
        )
