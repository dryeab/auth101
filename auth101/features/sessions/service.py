"""Session management service."""

from typing import Any, Dict, Optional

from ...core.types import INVALID_TOKEN, UNAUTHORIZED, USER_NOT_FOUND
from ...providers.storage.base import UserStore
from ...security.tokens import verify_token as jwt_verify
from ..email_password.models import User


def error_response(message: str, code: str) -> Dict[str, Any]:
    """Create a standardized error response."""
    return {"error": {"message": message, "code": code}}


def user_to_dict(user: User) -> Dict[str, Any]:
    """Convert a User model to a dictionary for API responses (excludes password_hash)."""
    return {"id": user.id, "email": user.email, "is_active": user.is_active}


class SessionService:
    """Service for session management (JWT-based)."""

    def __init__(
        self,
        store: UserStore,
        secret: str,
    ) -> None:
        """Initialize the session service.

        Args:
            store: User persistence store
            secret: Secret key for JWT token verification
        """
        self._store = store
        self._secret = secret

    def sign_out(self, token: str) -> Dict[str, Any]:
        """Validate a token and acknowledge sign-out.

        JWT is stateless - the client is responsible for discarding the token.

        Args:
            token: JWT bearer token

        Returns:
            ``{"success": True}`` if the token is valid
            ``{"error": {...}}`` if the token is invalid/expired
        """
        if not jwt_verify(token, self._secret):
            return error_response("Invalid or expired token", INVALID_TOKEN)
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
            return error_response("Unauthorized", UNAUTHORIZED)

        email = payload.get("email")
        if not email:
            return error_response("Invalid token", INVALID_TOKEN)

        user = self._store.get_user_by_email(email)
        if not user:
            return error_response("User not found", USER_NOT_FOUND)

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
