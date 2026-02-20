"""Utility functions for Auth101."""

from typing import Any, Dict

from ..models.models import User


def error_response(message: str, code: str) -> Dict[str, Any]:
    """Create a standardized error response.

    Args:
        message: Human-readable error message
        code: Error code for programmatic handling

    Returns:
        Dictionary with error structure
    """
    return {"error": {"message": message, "code": code}}


def user_to_dict(user: User) -> Dict[str, Any]:
    """Convert a User model to a dictionary for API responses.

    Args:
        user: User model instance

    Returns:
        Dictionary with safe user fields (excludes password_hash)
    """
    return {"id": user.id, "email": user.email, "is_active": user.is_active}
