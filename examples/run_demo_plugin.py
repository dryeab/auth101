"""
Run the demo plugin to see handler and hook prints.

Usage (from repo root):
  python -m examples.run_demo_plugin

Or:
  python examples/run_demo_plugin.py
"""

import asyncio
import sys

# Ensure package is on path when run as script
sys.path.insert(0, ".")

from auth101 import Auth101
from auth101.auth_core.config import CoreConfig
from auth101.auth_core.plugins.demo_plugin import get_demo_plugin
from auth101.adapters.db.sqlalchemy_adapter import SQLAlchemyAdapter
from auth101.auth_core.api import AuthRequest


async def main():
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter,
        secret="demo-secret",
        base_url="http://localhost:8000",
        plugins=[get_demo_plugin()],
    )
    auth = Auth101(config)

    print("=== 1. HTTP-style: GET /demo-plugin/ping ===")
    resp = await auth.handle_request(
        AuthRequest(method="GET", path="/demo-plugin/ping")
    )
    print(f"Response: status={resp.status} body={resp.body}\n")

    print("=== 2. HTTP-style: POST /demo-plugin/echo ===")
    resp = await auth.handle_request(
        AuthRequest(
            method="POST",
            path="/demo-plugin/echo",
            body={"foo": "bar", "n": 42},
        )
    )
    print(f"Response: status={resp.status} body={resp.body}\n")

    print("=== 3. Server-side API: auth.plugins.demo_plugin.ping() ===")
    out = await auth.plugins.demo_plugin.ping()
    print(f"Returned: {out}\n")

    print("=== 4. Server-side API: auth.plugins.demo_plugin.echo(body={...}) ===")
    out = await auth.plugins.demo_plugin.echo(body={"test": "data"})
    print(f"Returned: {out}\n")

    print("=== 5. Non-demo path to show 'before/after all' only ===")
    resp = await auth.handle_request(
        AuthRequest(method="GET", path="/get-session")
    )
    print(f"Response: status={resp.status} (core endpoint)\n")

    print("Done. Check output above for [demo_plugin] handler and hook prints.")


if __name__ == "__main__":
    asyncio.run(main())
