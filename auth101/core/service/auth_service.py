"""Core authentication service containing business logic."""

from typing import Any, Dict, Optional

from .helpers import error_response, user_to_dict
from ..models.models import User
from ..persistence.base import UserStore
from ..security.hashing import DEFAULT_PWD_CTX, hash_password, verify_password
from ..security.tokens import create_token
from ..security.tokens import verify_token as jwt_verify


class AuthService:
    """Core authentication service handling user registration, login, and session management."""

    def __init__(
        self,
        store: UserStore,
        secret: str,
        token_expires_in: int,
    ) -> None:
        """Initialize the authentication service.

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
            return error_response("Email and password are required", "VALIDATION_ERROR")

        if self._store.get_user_by_email(email):
            return error_response("User already exists", "USER_EXISTS")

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
            return error_response("Invalid email or password", "INVALID_CREDENTIALS")
        return {"user": user_to_dict(user), "token": self._issue_token(user)}

    def sign_out(self, token: str) -> Dict[str, Any]:
        """Validate a token and acknowledge sign-out.

        JWT is stateless — the client is responsible for discarding the token.

        Args:
            token: JWT bearer token

        Returns:
            ``{"success": True}`` if the token is valid
            ``{"error": {...}}`` if the token is invalid/expired
        """
        if not jwt_verify(token, self._secret):
            return error_response("Invalid or expired token", "INVALID_TOKEN")
        return {"success": True}

    def get_session(self, token: str) -> Dict[str, Any]:
        """Return the user associated with a token.

        Args:
            token: JWT bearer token

        Returns:
            ``{"user": {...}}`` if valid
            ``{"error": {...}}`` if not
        """
        payload = jwt_verify(token, self._secret)
        if not payload:
            return error_response("Unauthorized", "UNAUTHORIZED")

        email = payload.get("email")
        if not email:
            return error_response("Invalid token", "INVALID_TOKEN")

        user = self._store.get_user_by_email(email)
        if not user:
            return error_response("User not found", "USER_NOT_FOUND")

        return {"user": user_to_dict(user)}

    def verify_token(self, token: str) -> Optional[User]:
        """Verify a bearer token and return the corresponding User, or None.

        Args:
            token: JWT bearer token

        Returns:
            User instance if token is valid, None otherwise
        """
        payload = jwt_verify(token, self._secret)
        if not payload:
            return None
        email = payload.get("email")
        if not email:
            return None
        return self._store.get_user_by_email(email)

    def _issue_token(self, user: User) -> str:
        """Issue a JWT token for a user.

        Args:
            user: User to issue token for

        Returns:
            Signed JWT token string
        """
        return create_token(
            user_id=user.id,
            secret_key=self._secret,
            expires_in_minutes=self._token_expires_in,
            email=user.email,
        )
