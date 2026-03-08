"""Email/password (sign-up, sign-in, session) auth flow."""

from .email_password import (
    EmailPasswordAuth,
    create_email_password_auth,
    register_core_endpoints,
)

__all__ = [
    "EmailPasswordAuth",
    "create_email_password_auth",
    "register_core_endpoints",
]
