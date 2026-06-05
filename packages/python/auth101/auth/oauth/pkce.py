"""PKCE (Proof Key for Code Exchange) utilities per RFC 7636.

Used for OAuth 2.0 authorization code flow to protect against code interception.
"""

import base64
import hashlib
import secrets


def generate_code_verifier() -> str:
    """Generate a cryptographically random code_verifier (128 chars, Better Auth style)."""
    return secrets.token_urlsafe(96)  # ~128 chars base64url


def generate_code_challenge(code_verifier: str) -> str:
    """Compute S256 code_challenge from code_verifier.

    code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
    """
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
