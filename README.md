<p align="center">
  <img src="./assets/github_logo_dark.svg" alt="Auth101 logo" width="130" height="130" /><br />
  <img src="./assets/github_name.svg" alt="Auth101 name" />
</p>

<p align="center">
  Simple, pluggable authentication for Python backends, with a TypeScript client for your frontend.
</p>

<p align="center">
  <a href="./packages/python/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+" /></a>
  <a href="./packages/client/package.json"><img src="https://img.shields.io/badge/typescript-ready-3178C6" alt="TypeScript ready" /></a>
  <a href="#license"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License" /></a>
</p>

---

**Auth101** is an open-source authentication layer you mount into your existing app. It handles email/password sign-up and sign-in, session management, and OAuth social login without locking you into a specific framework or frontend stack.

Bring your own database adapter, wire it into **FastAPI**, **Flask**, or **Django**, and call the same HTTP endpoints from any client. The included TypeScript SDK makes browser integration straightforward with cookie-based sessions.

## Features

- **Email & password auth**: sign up, sign in, sign out, and fetch the current user
- **OAuth social login**: Google, GitHub, Microsoft, Facebook, and Discord out of the box
- **Framework integrations**: mount as a router/blueprint/URL patterns in FastAPI, Flask, or Django
- **Pluggable architecture**: extend behavior with plugins, request hooks, and custom endpoints
- **SQLAlchemy adapter**: persist users, accounts, and sessions in your database
- **TypeScript client**: typed helpers for sign-in flows, session checks, and OAuth redirects
- **Secure defaults**: Argon2 password hashing and JWT session tokens (HttpOnly cookies)

## Quick start

### Python backend

Install the package (from PyPI when published, or locally from this repo):

```bash
pip install auth101
# or, from this monorepo:
pip install -e "./packages/python[fastapi]"
```

Configure Auth101 with a database adapter and mount it on your app:

```python
import os

from fastapi import FastAPI
from auth101 import Auth101, AuthConfig
from auth101.adapters.db import SQLAlchemyAdapter

app = FastAPI()

config = AuthConfig(
    database=SQLAlchemyAdapter(os.environ.get("DATABASE_URL", "sqlite:///./auth.db")),
    secret=os.environ["SECRET"],
    base_url=os.environ.get("AUTH_BASE_URL", "http://localhost:8000/auth"),
    social_providers={
        "google": {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        },
    },
    frontend_callback_default="http://localhost:5173/",
)

auth = Auth101(config)
app.include_router(auth.fastapi_router(), prefix="/auth", tags=["auth"])
```

Flask and Django integrations work the same way. See [`packages/python/auth101/integrations/`](./packages/python/auth101/integrations/).

### TypeScript / JavaScript client

```bash
npm install auth101
```

```ts
import { createAuth101Client } from "auth101"

const auth = createAuth101Client({
  baseURL: "http://localhost:8000/auth",
  fetchOptions: { credentials: "include" },
})

const { data, error } = await auth.signIn({
  email: "user@example.com",
  password: "hunter2",
})

if (data) {
  console.log("Welcome,", data.user.email)
}

// Check the current session (uses HttpOnly cookies)
const session = await auth.getSession()
```

For OAuth, use `auth.signInSocial({ provider: "google" })`. The client navigates to your backend, which handles the provider redirect flow.

See the full client API in [`packages/client/README.md`](./packages/client/README.md).

## API overview

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/sign-up/email` | Register a new user |
| `POST` | `/sign-in/email` | Sign in with email and password |
| `POST` | `/sign-out` | Clear the session |
| `GET`  | `/me` | Return the authenticated user |
| `GET`  | `/sign-in/social` | Start OAuth (redirects to provider) |
| `GET`  | `/oauth/callback/<provider>` | OAuth callback (handled by Auth101) |

Plugin endpoints are mounted under `/<plugin-id>/...` when plugins are enabled.

## Repository structure

```
auth101/
├── packages/
│   ├── python/          # Python SDK (auth101 on PyPI)
│   └── client/          # TypeScript client (auth101 on npm)
├── docs/                # Documentation site (React + Vite + MDX)
├── examples/            # Runnable demos and plugin examples
└── assets/              # Brand assets
```

| Package | Description |
|---------|-------------|
| [`packages/python`](./packages/python/) | Core auth engine, HTTP endpoints, DB adapter, framework integrations |
| [`packages/client`](./packages/client/) | Browser/Node TypeScript client |
| [`docs`](./docs/) | Project documentation site |

## Development

### Python

```bash
cd packages/python
pip install -e ".[dev,fastapi]"
pytest
ruff check .
ruff format --check .
mypy -p auth101
```

Or install [pre-commit](https://pre-commit.com/) from the repo root:

```bash
pre-commit install
pre-commit run --all-files
```

### TypeScript client

```bash
cd packages/client
npm install
npm run build
npm run typecheck
```

### Documentation site

```bash
cd docs
npm install
npm run dev
```

### Demo plugin

Run the plugin demo from the repo root (with the Python package on your path):

```bash
pip install -e "./packages/python"
python -m examples.run_demo_plugin
```

## Contributing

Contributions are welcome, whether that is bug fixes, new OAuth providers, adapters, or documentation improvements.

1. Fork the repository and create a branch from `main`
2. Make your changes and add tests where it makes sense
3. Run the Python test suite and linters (see [Development](#development))
4. Open a pull request with a clear description of what changed and why

Please keep changes focused and match the existing code style (Ruff for Python, ESLint for the docs site).

## License

MIT. See package metadata in [`packages/python/pyproject.toml`](./packages/python/pyproject.toml) and [`packages/client/package.json`](./packages/client/package.json).
