"""Built-in OAuth provider presets. Minimal config: client_id + client_secret per provider."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class SocialProviderPreset:
    provider_id: str
    authorization_url: str
    token_url: str
    userinfo_url: str
    scopes: Tuple[str, ...]
    userinfo_id_key: str = "id"
    userinfo_sub_key: str = "sub"
    userinfo_email_key: str = "email"
    userinfo_name_key: str = "name"
    userinfo_picture_key: str = "picture"


BUILTIN_SOCIAL_PROVIDERS: dict[str, SocialProviderPreset] = {
    "google": SocialProviderPreset(
        provider_id="google",
        authorization_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        userinfo_url="https://www.googleapis.com/oauth2/v2/userinfo",
        scopes=("openid", "email", "profile"),
        userinfo_id_key="id",
        userinfo_email_key="email",
        userinfo_name_key="name",
        userinfo_picture_key="picture",
    ),
    "github": SocialProviderPreset(
        provider_id="github",
        authorization_url="https://github.com/login/oauth/authorize",
        token_url="https://github.com/login/oauth/access_token",
        userinfo_url="https://api.github.com/user",
        scopes=("user:email",),
        userinfo_id_key="id",
        userinfo_email_key="email",
        userinfo_name_key="name",
        userinfo_picture_key="avatar_url",
    ),
    "microsoft": SocialProviderPreset(
        provider_id="microsoft",
        authorization_url="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        token_url="https://login.microsoftonline.com/common/oauth2/v2.0/token",
        userinfo_url="https://graph.microsoft.com/v1.0/me",
        scopes=("openid", "email", "profile"),
        userinfo_id_key="id",
        userinfo_sub_key="id",
        userinfo_email_key="mail",
        userinfo_name_key="displayName",
        userinfo_picture_key="",
    ),
    "facebook": SocialProviderPreset(
        provider_id="facebook",
        authorization_url="https://www.facebook.com/v18.0/dialog/oauth",
        token_url="https://graph.facebook.com/v18.0/oauth/access_token",
        userinfo_url="https://graph.facebook.com/me?fields=id,name,email,picture.type(large)",
        scopes=("email", "public_profile"),
        userinfo_id_key="id",
        userinfo_email_key="email",
        userinfo_name_key="name",
        userinfo_picture_key="picture",
    ),
    "discord": SocialProviderPreset(
        provider_id="discord",
        authorization_url="https://discord.com/api/oauth2/authorize",
        token_url="https://discord.com/api/oauth2/token",
        userinfo_url="https://discord.com/api/users/@me",
        scopes=("identify", "email"),
        userinfo_id_key="id",
        userinfo_email_key="email",
        userinfo_name_key="username",
        userinfo_picture_key="avatar",
    ),
}
