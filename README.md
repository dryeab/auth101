# auth101

`auth101` is a small Python package to provide email/password authentication with a pluggable user schema and pluggable user storage backends. It uses Argon2 via passlib for password hashing by default and includes JWT token generation for authenticated sessions.

## Features

- Email/password authentication
- Secure password hashing with Argon2
- JWT token generation and verification
- Pluggable user schema and storage backends
- In-memory storage for development

## Quick usage

### Basic Authentication

```py
from auth101 import Authenticator
from auth101.models import User

# default in-memory store
auth = Authenticator()
user = auth.register("alice@example.com", "s3cr3t", full_name="Alice")
assert auth.authenticate("alice@example.com", "s3cr3t")

# provide your own factory to accept a different user schema
def my_user_factory(**kwargs):
    return User(**kwargs)

auth2 = Authenticator(user_factory=my_user_factory)
```

### JWT Token Authentication

```py
from auth101 import Authenticator

# Configure authenticator with JWT support
auth = Authenticator(
    jwt_secret_key="your-secret-key-change-in-production",
    jwt_expires_in_minutes=60,  # Token expires in 60 minutes
    jwt_algorithm="HS256"  # Optional, defaults to HS256
)

# Register a new user and get JWT token
user, token = auth.register_with_token("bob@example.com", "password123")
print(f"Token: {token}")

# Authenticate existing user and get JWT token
result = auth.authenticate_with_token("bob@example.com", "password123")
if result:
    user, token = result
    print(f"User authenticated: {user.email}")
    print(f"Token: {token}")
```

### Token Verification

```py
from auth101.core.security import verify_token, get_user_id_from_token

# Verify a token
payload = verify_token(token, "your-secret-key")
if payload:
    print(f"Token valid, user_id: {payload['sub']}")
else:
    print("Token invalid or expired")

# Extract user_id from token
user_id = get_user_id_from_token(token, "your-secret-key")
if user_id:
    print(f"User ID: {user_id}")
```

## Configuration Options

When initializing the `Authenticator`, you can configure:

- `store`: User storage backend (default: `MemoryUserStore`)
- `user_factory`: Factory function to create user instances
- `pwd_ctx`: Password hashing context (default: Argon2)
- `jwt_secret_key`: Secret key for JWT signing (required for JWT features)
- `jwt_algorithm`: JWT algorithm (default: "HS256")
- `jwt_expires_in_minutes`: Token expiration time in minutes (default: 60)

See tests and examples for more usage patterns.
