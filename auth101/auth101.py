"""
Auth101 - main class for the authentication system

"""

from .auth_core.config import CoreConfig
from .auth_core.credential_auth import CredentialAuth
from .auth_core.config import create_credential_auth

class Auth101:
    """Main Auth101 facade providing authentication and framework integration."""

    def __init__(
        self,
        config: CoreConfig,
    ) -> None:
        
        # create the credential auth
        self.credential_auth = create_credential_auth(config)
