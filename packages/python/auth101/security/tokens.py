import secrets


def generate_session_token() -> str:
    """
    Generates a secure session token.
    Returns the token.
    """
    token = secrets.token_urlsafe(32)
    return token
