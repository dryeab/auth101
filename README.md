# auth101

`auth101` is a small Python package to provide email/password authentication with a pluggable user schema and pluggable user storage backends. It uses Argon2 via passlib for password hashing by default and includes JWT token generation for authenticated sessions.

## Features

- Email/password authentication
- Secure password hashing with Argon2
- JWT token generation and verification
- Pluggable user schema and storage backends
- In-memory storage for development
- **SQLAlchemy support** for SQL database persistence
- **Django ORM support** for Django projects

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

## Database Persistence

### SQLAlchemy Support

Install SQLAlchemy support:

```bash
pip install auth101[sqlalchemy]
```

Use with any SQL database:

```py
from sqlalchemy import create_engine
from auth101 import Authenticator
from auth101.core.persistence import SQLAlchemyUserStore

# Create engine (SQLite example)
engine = create_engine("sqlite:///auth.db")

# Create store and tables
store = SQLAlchemyUserStore(engine)
store.create_tables()

# Use with authenticator
auth = Authenticator(store=store)
user = auth.register("alice@example.com", "password123")
```

Works with any SQLAlchemy-supported database: PostgreSQL, MySQL, SQLite, etc.

### Django Support

Install for Django:

```bash
pip install auth101[django]
```

1. Add model to your Django app:

```py
from django.db import models
import uuid

class AuthUser(models.Model):
    id = models.CharField(max_length=36, primary_key=True, 
                         default=lambda: str(uuid.uuid4()))
    email = models.EmailField(unique=True, db_index=True)
    password_hash = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'auth_users'
```

2. Run migrations:

```bash
python manage.py makemigrations
python manage.py migrate
```

3. Use in your Django views:

```py
from auth101 import Authenticator
from auth101.core.persistence import DjangoUserStore
from myapp.models import AuthUser

store = DjangoUserStore(AuthUser)
auth = Authenticator(store=store)

# In your view:
user = auth.register(email, password)
authenticated = auth.authenticate(email, password)
```

See tests and examples for more usage patterns.
