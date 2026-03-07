"""Register social (OAuth) sign-in and callback endpoints when social_providers is configured."""

from __future__ import annotations

import secrets
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from ...api import APIError, AuthResponse, create_route, json_safe, session_cookie_headers
from .oauth_service import OAuthService
from .oauth_state import consume_state, set_state

if TYPE_CHECKING:
    from auth101.auth101 import Auth101

    from .hooks.context import HookContext


def register_social_endpoints(auth: Auth101) -> None:
    """Register /sign-in/social and /oauth/callback/<provider> when config.social_providers is set."""
    config = auth.config
    social = getattr(config, "social_providers", None) or {}
    if not social:
        return

    oauth_service = OAuthService(
        config=config,
        user_service=auth.credential_auth._user_service,
        session_service=auth.credential_auth._session_service,
        db=config.database,
    )
    base_url = (getattr(config, "base_url", "") or "").rstrip("/")
    frontend_default = getattr(config, "frontend_callback_default", "") or ""

    async def sign_in_social_handler(ctx: HookContext) -> dict[str, Any]:
        body = (ctx.body or {}) if ctx.method == "POST" else {}
        query = ctx.query or {}
        provider = (body.get("provider") or query.get("provider") or "").strip()
        frontend_callback = (
            body.get("frontend_callback")
            or query.get("frontend_callback")
            or frontend_default
            or ""
        ).strip()
        if not provider:
            raise APIError.bad_request("provider required")
        if not base_url:
            raise APIError.bad_request("base_url must be set for OAuth")
        callback_path = f"/oauth/callback/{provider}"
        server_redirect_uri = f"{base_url}{callback_path}"
        state = secrets.token_urlsafe(32)
        set_state(state)
        url = oauth_service.get_authorize_url(provider, server_redirect_uri, state)
        body_dict: dict[str, Any] = {
            "url": url,
            "state": state,
            "frontend_callback": frontend_callback,
        }
        result = json_safe(body_dict)
        assert isinstance(result, dict), "json_safe(dict) returns dict"
        return result

    def make_callback_handler(
        provider_id: str,
    ) -> Callable[[HookContext], Awaitable[AuthResponse]]:
        async def handler(ctx: HookContext) -> AuthResponse:
            query = ctx.query or {}
            code = query.get("code")
            state = query.get("state")
            if not code or not state:
                raise APIError.bad_request("code and state required")
            if not consume_state(state):
                raise APIError.bad_request("Invalid or expired state")
            server_redirect_uri = f"{base_url}/oauth/callback/{provider_id}"
            tokens = await oauth_service.exchange_code(provider_id, code, server_redirect_uri)
            access = tokens.get("access_token")
            if not access:
                raise APIError.unauthorized("No access token from provider")
            userinfo = await oauth_service.get_user_info(provider_id, access)
            provider_user_id = str(userinfo.get("id") or userinfo.get("sub") or "")
            if not provider_user_id:
                raise APIError.bad_request("No provider user id")
            result = await oauth_service.get_or_create_user_and_session(
                provider_id,
                provider_user_id,
                userinfo,
                tokens,
                ip_address=ctx.headers.get("x-forwarded-for") if ctx.headers else None,
                user_agent=ctx.headers.get("user-agent") if ctx.headers else None,
            )
            frontend_callback = (query.get("frontend_callback") or frontend_default or "/").strip()
            redirect_url = frontend_callback or "/"
            at = result.get("access_token")
            rt = result.get("refresh_token")
            headers_list = [("Location", redirect_url)] + session_cookie_headers(
                at or "", rt or "", config
            )
            return AuthResponse(status=302, headers=headers_list, body=None)

        return handler

    auth.endpoint_registry.register_plugin_endpoint(
        "sign_in_social_get", create_route("/sign-in/social", "GET", sign_in_social_handler)
    )
    auth.endpoint_registry.register_plugin_endpoint(
        "sign_in_social_post", create_route("/sign-in/social", "POST", sign_in_social_handler)
    )
    for provider_id in social:
        auth.endpoint_registry.register_plugin_endpoint(
            f"oauth_callback_{provider_id}",
            create_route(
                f"/oauth/callback/{provider_id}", "GET", make_callback_handler(provider_id)
            ),
        )
