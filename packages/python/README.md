# auth101

Python authentication library for FastAPI, Flask, and Django. Handles email/password sign-up and sign-in, session management, and OAuth social login with a pluggable architecture.

Requires Python 3.11+.

## Installation

```bash
pip install auth101
```

Install framework extras as needed:

```bash
pip install "auth101[fastapi]"   # FastAPI integration
pip install "auth101[flask]"       # Flask integration
pip install "auth101[django]"    # Django integration
pip install "auth101[all]"       # All framework integrations
```

From this monorepo:

```bash
pip install -e "./packages/python[fastapi]"
```

## Quick Start

### FastAPI

```python
import os

from fastapi import FastAPI
from auth101 import Auth101, AuthConfig
from auth101.adapters.db import SQLAlchemyAdapter

app = FastAPI()

config = AuthConfig(
    database=SQLAlchemyAdapter(
        os.environ.get("DATABASE_URL", "sqlite:///./auth.db")
    ),
    secret=os.environ["SECRET"],
    base_url=os.environ.get("AUTH_BASE_URL", "http://localhost:8000/auth"),
)

auth = Auth101(config)
app.include_router(auth.fastapi_router(), prefix="/auth", tags=["auth"])
```

Auth101 is now available at `http://localhost:8000/auth`.

### Flask

```python
import os

from flask import Flask
from auth101 import Auth101, AuthConfig
from auth101.adapters.db import SQLAlchemyAdapter

app = Flask(__name__)

config = AuthConfig(
    database=SQLAlchemyAdapter("sqlite:///./auth.db"),
    secret=os.environ["SECRET"],
)

auth = Auth101(config)
app.register_blueprint(auth.flask_router(), url_prefix="/auth")
```

### Django

```python
# settings.py or a dedicated auth module
import os

from auth101 import Auth101, AuthConfig
from auth101.adapters.db import SQLAlchemyAdapter

config = AuthConfig(
    database=SQLAlchemyAdapter(os.environ["DATABASE_URL"]),
    secret=os.environ["SECRET"],
)

auth = Auth101(config)
```

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    path("auth/", include(auth.django_urlpatterns())),
]
```

## Configuration

`AuthConfig` wires the auth engine to your database and optional features.

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `database` | `AuthDatabaseAdapter` | required | Persistence layer (see [Database](#database)) |
| `secret` | `str` | required | Secret key used by the auth core |
| `base_url` | `str` | `""` | Public base URL where auth is mounted (required for OAuth) |
| `session_expires_in_minutes` | `int` | `60` | Session lifetime in minutes |
| `plugins` | `list[Auth101Plugin]` | `[]` | Plugins to load at startup |
| `hooks` | `HooksDict` | `None` | Global before/after request hooks |
| `social_providers` | `dict[str, dict]` | `{}` | OAuth provider credentials |
| `frontend_callback_default` | `str` | `""` | Default redirect URL after OAuth callback |

Example with OAuth and plugins:

```python
from auth101 import Auth101, AuthConfig
from auth101.adapters.db import SQLAlchemyAdapter
from auth101.plugins.demo import get_demo_plugin

config = AuthConfig(
    database=SQLAlchemyAdapter("postgresql://user:pass@localhost/mydb"),
    secret="change-me-in-production",
    base_url="https://api.example.com/auth",
    session_expires_in_minutes=1440,
    social_providers={
        "google": {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            # Optional: always show account chooser
            "prompt": "select_account",
        },
    },
    frontend_callback_default="https://app.example.com/",
    plugins=[get_demo_plugin()],
)

auth = Auth101(config)
```

## HTTP Endpoints

Mount Auth101 under a prefix (for example `/auth`). Paths below are relative to that prefix.

### Email and password

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/sign-up/email` | Register a new user |
| `POST` | `/sign-in/email` | Sign in with email and password |
| `POST` | `/sign-out` | End the current session |
| `GET` | `/me` | Return the authenticated user |

#### Sign up

```bash
curl -X POST http://localhost:8000/auth/sign-up/email \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "hunter2", "name": "Alice"}'
```

Response body:

```json
{
  "user": {
    "id": "...",
    "email": "user@example.com",
    "name": "Alice",
    "email_verified": false,
    "image": "",
    "created_at": "...",
    "updated_at": "..."
  }
}
```

A session cookie (`auth101_session`) is set via `Set-Cookie`.

#### Sign in

```bash
curl -X POST http://localhost:8000/auth/sign-in/email \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "hunter2"}'
```

Returns the same shape as sign up. Invalid credentials return `401` with `{"code": "UNAUTHORIZED", "message": "Invalid credentials"}`.

#### Get current user

Send the session cookie or a Bearer token:

```bash
# Cookie-based (browser default)
curl http://localhost:8000/auth/me \
  --cookie "auth101_session=<token>"

# Bearer token
curl http://localhost:8000/auth/me \
  -H "Authorization: Bearer <token>"
```

#### Sign out

```bash
curl -X POST http://localhost:8000/auth/sign-out \
  --cookie "auth101_session=<token>"
```

Clears the session cookie. Idempotent when no valid session is present.

### OAuth social login

OAuth endpoints are registered when `social_providers` is non-empty.

| Method | Path | Description |
|--------|------|-------------|
| `GET`, `POST` | `/sign-in/social` | Redirect to the provider authorize URL |
| `GET` | `/oauth/callback/<provider>` | Provider callback (handled by Auth101) |

Built-in providers: `google`, `github`, `microsoft`, `facebook`, `discord`.

Start the flow:

```bash
curl -i "http://localhost:8000/auth/sign-in/social?provider=google"
```

Returns a `302` redirect to the provider. After the user approves access, Auth101 handles the callback, creates or links the user, sets the session cookie, and redirects to `frontend_callback_default` (or a `frontend_callback` query parameter on the callback URL).

`base_url` must be set so Auth101 can build the server-side redirect URI (`{base_url}/oauth/callback/{provider}`).

## Sessions and Security

- Passwords are hashed with Argon2 via `passlib`.
- Session tokens are cryptographically random strings stored in the database.
- Successful sign-up and sign-in set an HttpOnly cookie named `auth101_session` (`SameSite=Lax`, `Path=/`).
- Clients can also send the token as `Authorization: Bearer <token>`.
- Sessions expire after `session_expires_in_minutes`.

For browser apps, use `credentials: "include"` in fetch options so cookies are sent. See the [TypeScript client](../client/README.md) for a ready-made frontend integration.

## Database

The included `SQLAlchemyAdapter` creates and manages these tables:

| Table | Purpose |
|-------|---------|
| `users` | User profiles (email, name, image, etc.) |
| `sessions` | Active sessions and tokens |
| `accounts` | Provider-linked accounts (email/password and OAuth) |
| `verifications` | Verification tokens (OAuth state, future flows) |

```python
from auth101.adapters.db import SQLAlchemyAdapter

adapter = SQLAlchemyAdapter(
    "sqlite:///./auth.db",
    # Optional custom table names:
    # user_table="users",
    # session_table="sessions",
    # account_table="accounts",
    # verification_table="verifications",
)
```

Tables are created automatically on first use. For production, point `database_url` at PostgreSQL, MySQL, or another SQLAlchemy-supported backend.

To implement a custom adapter, subclass `AuthDatabaseAdapter` in `auth101.adapters.db.base` and provide `users`, `sessions`, `accounts`, `tokens`, and `plugins` repositories.

## Programmatic API

Use `auth.email_password` directly without going through HTTP:

```python
result = await auth.email_password.sign_up(
    email="user@example.com",
    password="hunter2",
    name="Alice",
)
user = result["user"]
session = result["session"]

result = await auth.email_password.sign_in(
    email="user@example.com",
    password="hunter2",
)
if result is None:
    print("Invalid credentials")

user = await auth.email_password.get_authenticated_user(session.token)

await auth.email_password.sign_out(session.token)
```

For framework-agnostic request handling, call `await auth.handle_request(AuthRequest(...))` with an `AuthRequest` from `auth101.http`.

## Plugins

Plugins add endpoints, hooks, and optional database tables.

```python
from auth101.plugins.base import Auth101Plugin
from auth101.endpoint_registry import Route
from auth101.context import Context

async def hello_handler(ctx: Context) -> dict:
    return {"message": "hello"}

plugin = Auth101Plugin(
    id="my-plugin",
    endpoints={
        "hello": Route("/my-plugin/hello", "GET", hello_handler),
    },
    schema={
        "events": {
            "fields": {
                "action": {"type": "string"},
                "count": {"type": "number", "required": False},
            },
        },
    },
)

config = AuthConfig(
    database=adapter,
    secret="secret",
    plugins=[plugin],
)
```

Plugin endpoints are mounted at the route path you define (for example `/my-plugin/hello`). Use a key from the core endpoint registry (such as `sign_in_email`) to override a built-in handler.

A full working example lives in `auth101.plugins.demo`:

```python
from auth101.plugins.demo import get_demo_plugin

config = AuthConfig(..., plugins=[get_demo_plugin()])
```

### Server-side plugin calls

Registered plugins are also exposed on `auth.plugins` for in-process calls:

```python
result = await auth.plugins.demo_plugin.ping()
```

Plugin IDs with hyphens are converted to underscores (`demo-plugin` becomes `demo_plugin`).

## Request Hooks

Hooks run before and after each HTTP request. Register them globally via `AuthConfig.hooks` or per-plugin via `Auth101Plugin.hooks`.

```python
from auth101.context import Context

async def log_request(ctx: Context) -> None:
    print(f"{ctx.method} {ctx.path}")

def only_sign_in(ctx: Context) -> bool:
    return ctx.path == "/sign-in/email"

config = AuthConfig(
    database=adapter,
    secret="secret",
    hooks={
        "before": [
            log_request,
            (only_sign_in, my_sign_in_hook),  # matcher + handler
        ],
        "after": [log_response],
    },
)
```

A hook can raise `APIError` from `auth101.http` to short-circuit the request with a JSON error response.

## Error Responses

Errors return JSON with `code` and `message` fields:

```json
{"code": "UNAUTHORIZED", "message": "Invalid credentials"}
```

| Code | HTTP Status | Typical cause |
|------|-------------|---------------|
| `BAD_REQUEST` | 400 | Missing or invalid input |
| `UNAUTHORIZED` | 401 | Invalid credentials or token |
| `FORBIDDEN` | 403 | Access denied |
| `NOT_FOUND` | 404 | Unknown route or resource |

## Development

```bash
cd packages/python
pip install -e ".[dev,fastapi]"
pytest
ruff check .
ruff format --check .
mypy -p auth101
```

Tests use in-memory SQLite and `pytest-asyncio` (`asyncio_mode = "auto"` in `pyproject.toml`).

## TypeScript Client

Pair this package with the browser/Node client in [`packages/client`](../client/README.md):

```bash
npm install auth101
```

```ts
import { createAuth101Client } from "auth101"

const auth = createAuth101Client({
  baseURL: "http://localhost:8000/auth",
  fetchOptions: { credentials: "include" },
})
```

## License

MIT
