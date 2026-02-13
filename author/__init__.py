"""Top-level package for author.

Expose the main Authenticator class for convenience.
"""
from .auth import Authenticator  # re-export

__all__ = ["Authenticator"]
