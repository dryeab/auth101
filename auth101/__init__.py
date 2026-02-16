"""Top-level package for auth101.

Expose the main Authenticator class for convenience.
"""

from .auth import Authenticator  # re-export

__all__ = ["Authenticator"]
