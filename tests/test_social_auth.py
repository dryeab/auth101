"""
Tests for social (OAuth) sign-in: authorize URL and full callback flow with mocked provider.
"""

import asyncio
import uuid
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from auth101 import Auth101
from auth101.adapters.db.sqlalchemy import SQLAlchemyAdapter
from auth101.config import AuthConfig
from auth101.http import COOKIE_SESSION, AuthRequest


def _unique_memory_url() -> str:
    return f"sqlite:///file:mem_{uuid.uuid4().hex}?mode=memory&cache=private"


async def make_auth_with_social() -> tuple[Auth101, SQLAlchemyAdapter]:
    """Auth101 with social_providers (google) and base_url set."""
    adapter = SQLAlchemyAdapter(_unique_memory_url())
    config = AuthConfig(
        database=adapter,
        secret="test-secret-key",
        base_url="http://localhost:8000/auth",
        social_providers={
            "google": {
                "client_id": "test-google-client-id",
                "client_secret": "test-google-client-secret",
            },
        },
        frontend_callback_default="http://localhost:3000/oauth/callback",
    )
    auth = Auth101(config=config)
    return auth, adapter


def test_sign_in_social_returns_authorize_url() -> None:
    """GET /sign-in/social?provider=google redirects to provider authorize URL."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "google"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 302
        assert isinstance(resp.headers, list)
        location = next((v for k, v in resp.headers if k == "Location"), None)
        assert location is not None
        assert "accounts.google.com" in location
        assert "client_id=test-google-client-id" in location
        parsed = urlparse(location)
        params = parse_qs(parsed.query)
        assert "state" in params
        assert len(params["state"][0]) > 10

    asyncio.run(run())


def test_sign_in_social_url_includes_pkce() -> None:
    """Authorize URL includes PKCE code_challenge and code_challenge_method."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "google"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 302
        location = next((v for k, v in resp.headers if k == "Location"), None)
        assert location is not None
        assert "code_challenge=" in location
        assert "code_challenge_method=S256" in location

    asyncio.run(run())


def test_sign_in_social_unknown_provider_returns_400() -> None:
    """GET /sign-in/social?provider=unknown returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "unknown"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 400
        assert resp.body.get("code") == "BAD_REQUEST"

    asyncio.run(run())


def test_sign_in_social_missing_provider_returns_400() -> None:
    """GET /sign-in/social without provider returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(method="GET", path="/sign-in/social", query={})
        resp = await auth.handle_request(req)
        assert resp.status == 400

    asyncio.run(run())


def test_oauth_callback_exchanges_code_creates_user_and_redirects() -> None:
    """Full OAuth callback: mock token/userinfo, assert user created, 302 with cookies (no tokens in URL)."""

    async def run() -> None:
        auth, adapter = await make_auth_with_social()
        # 1) Get state from redirect Location URL
        req1 = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "google"},
        )
        resp1 = await auth.handle_request(req1)
        assert resp1.status == 302
        location = next((v for k, v in resp1.headers if k == "Location"), None)
        assert location is not None
        params = parse_qs(urlparse(location).query)
        state = params["state"][0]

        # 2) Mock HTTP to provider so exchange_code and get_user_info succeed
        def fake_post_form(url: str, data: dict[str, str]) -> dict[str, str]:
            return {
                "access_token": "mock-access-token",
                "refresh_token": "mock-refresh-token",
                "scope": "openid email profile",
            }

        def fake_get_json(url: str, headers: dict[str, str] | None = None) -> dict[str, str]:
            return {
                "id": "google-12345",
                "email": "oauth-user@example.com",
                "name": "OAuth User",
                "picture": "https://example.com/photo.jpg",
            }

        captured_token_data: dict[str, str] = {}

        def capture_post_form(url: str, data: dict[str, str]) -> dict[str, str]:
            captured_token_data.update(data)
            return fake_post_form(url, data)

        with (
            patch(
                "auth101.auth.oauth.service._http_post_form",
                side_effect=capture_post_form,
            ),
            patch(
                "auth101.auth.oauth.service._http_get_json",
                side_effect=fake_get_json,
            ),
        ):
            req2 = AuthRequest(
                method="GET",
                path="/oauth/callback/google",
                query={"code": "mock-auth-code", "state": state},
            )
            resp2 = await auth.handle_request(req2)

        assert resp2.status == 302
        assert isinstance(resp2.headers, list)
        header_names = [h[0] for h in resp2.headers]
        assert "Location" in header_names
        location = next(v for k, v in resp2.headers if k == "Location")
        assert (
            location == "http://localhost:3000/oauth/callback"
            or location == "http://localhost:3000/oauth/callback/"
        )
        assert "access_token=" not in location
        assert "refresh_token=" not in location
        assert "expires_in=" not in location

        # Session token is set via Set-Cookie headers (plus OAuth state cookie clear)
        set_cookies = [v for k, v in resp2.headers if k == "Set-Cookie"]
        assert len(set_cookies) >= 1
        cookie_strs = " ".join(set_cookies)
        assert COOKIE_SESSION in cookie_strs

        # 3) User was created
        users = await adapter.users.get_by_email("oauth-user@example.com")
        assert users is not None
        assert users.name == "OAuth User"
        assert users.email == "oauth-user@example.com"

        # 4) Account was linked
        account = await adapter.accounts.get("google", "google-12345")
        assert account is not None
        assert account.user_id == users.id

        # 5) PKCE code_verifier was sent in token exchange (128 chars, Better Auth style)
        assert "code_verifier" in captured_token_data
        assert len(captured_token_data["code_verifier"]) >= 128

    asyncio.run(run())


def test_oauth_callback_invalid_state_returns_400() -> None:
    """Callback with wrong state returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/oauth/callback/google",
            query={"code": "any", "state": "invalid-state"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 400
        assert (
            "state" in resp.body.get("message", "").lower()
            or "invalid" in resp.body.get("message", "").lower()
        )

    asyncio.run(run())


def test_oauth_callback_missing_code_or_state_returns_400() -> None:
    """Callback without code or state returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/oauth/callback/google",
            query={"code": "c"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 400
        req2 = AuthRequest(
            method="GET",
            path="/oauth/callback/google",
            query={"state": "s"},
        )
        resp2 = await auth.handle_request(req2)
        assert resp2.status == 400

    asyncio.run(run())
