from abc import ABC, abstractmethod
from typing import Any

from ...domain.account import Account
from ...domain.session import Session
from ...domain.user import User
from ...domain.verification import Verification

# -----------------------------
# User Repository
# -----------------------------


class UserRepository(ABC):
    @abstractmethod
    async def create(self, data: dict[str, Any]) -> User:
        pass

    @abstractmethod
    async def get_by_id(self, user_id: str) -> User | None:
        pass

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None:
        pass

    @abstractmethod
    async def update(self, user_id: str, data: dict[str, Any]) -> User:
        pass


# -----------------------------
# Session Repository
# -----------------------------


class SessionRepository(ABC):
    @abstractmethod
    async def create(self, data: dict[str, Any]) -> Session:
        pass

    @abstractmethod
    async def get(self, session_id: str) -> Session | None:
        pass

    @abstractmethod
    async def delete(self, session_id: str) -> None:
        pass

    @abstractmethod
    async def delete_user_sessions(self, user_id: str) -> None:
        pass


# -----------------------------
# Account Repository
# -----------------------------


class AccountRepository(ABC):
    @abstractmethod
    async def link(self, data: dict[str, Any]) -> Account:
        pass

    @abstractmethod
    async def get(self, provider: str, provider_account_id: str) -> Account | None:
        pass

    @abstractmethod
    async def get_user_accounts(self, user_id: str) -> list[Account]:
        pass


# -----------------------------
# Token Repository
# -----------------------------


class TokenRepository(ABC):
    @abstractmethod
    async def create(self, data: dict[str, Any]) -> Verification:
        pass

    @abstractmethod
    async def use(self, identifier: str, token: str) -> Verification | None:
        pass


# -----------------------------
# Plugin Table Interface
# -----------------------------


class PluginTable(ABC):
    """
    Plugins only get access to their own tables.
    """

    @abstractmethod
    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        pass

    @abstractmethod
    async def find(self, query: dict[str, Any]) -> dict[str, Any] | None:
        pass

    @abstractmethod
    async def update(self, query: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        pass

    @abstractmethod
    async def delete(self, query: dict[str, Any]) -> None:
        pass


# -----------------------------
# Plugin DB Registry
# -----------------------------


class PluginDatabase(ABC):
    @abstractmethod
    def get_table(self, plugin_name: str, table_name: str) -> PluginTable:
        """
        Returns a scoped table for the plugin.
        Plugins cannot access core tables.
        """
        pass

    def apply_plugin_schemas(self, plugin_schemas: dict[str, Any]) -> None:
        """
        Optional: create/migrate tables from plugin schemas.
        plugin_schemas: { plugin_id: { table_name: { fields: {...}, ... } } }.
        Default no-op; adapters that support plugin schemas override this.
        """
        _ = plugin_schemas  # no-op for adapters that don't support plugin schemas


# -----------------------------
# Main Adapter Interface
# -----------------------------


class AuthDatabaseAdapter(ABC):
    """
    Database adapter for auth101. Pass a connection string (or engine) to the
    concrete adapter; it owns the connection. No connect/disconnect required.
    """

    users: UserRepository
    sessions: SessionRepository
    accounts: AccountRepository
    tokens: TokenRepository
    plugins: PluginDatabase
