"""Abstract database interfaces for auth101.

Defines repository interfaces for users, sessions, accounts, verification tokens,
plugin tables, and the main database adapter. Concrete implementations (e.g. SQLAlchemy)
live in submodules.
"""

from abc import ABC, abstractmethod
from typing import Any

from ...domain.account import Account
from ...domain.session import Session
from ...domain.user import User
from ...domain.verification import Verification

# ---------------------------------------------------------------------------
# User Repository
# ---------------------------------------------------------------------------


class UserRepository(ABC):
    """Abstract interface for user persistence (create, get by id/email, update)."""

    @abstractmethod
    async def create(self, data: dict[str, Any]) -> User:
        """Create a user from the given data dict. Returns the created User."""
        pass

    @abstractmethod
    async def get_by_id(self, user_id: str) -> User | None:
        """Return the user with the given id, or None if not found."""
        pass

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None:
        """Return the user with the given email, or None if not found."""
        pass

    @abstractmethod
    async def update(self, user_id: str, data: dict[str, Any]) -> User:
        """Update the user by id with the given data. Returns the updated User."""
        pass


# ---------------------------------------------------------------------------
# Session Repository
# ---------------------------------------------------------------------------


class SessionRepository(ABC):
    """Abstract interface for session persistence (create, get, delete)."""

    @abstractmethod
    async def create(self, data: dict[str, Any]) -> Session:
        """Create a session from the given data dict. Returns the created Session."""
        pass

    @abstractmethod
    async def get(self, session_id: str) -> Session | None:
        """Return the session with the given id, or None if not found."""
        pass

    @abstractmethod
    async def get_by_token(self, token: str) -> Session | None:
        """Return the session with the given token, or None if not found."""
        pass

    @abstractmethod
    async def delete(self, session_id: str) -> None:
        """Delete the session with the given id."""
        pass

    @abstractmethod
    async def delete_user_sessions(self, user_id: str) -> None:
        """Delete all sessions for the given user."""
        pass


# ---------------------------------------------------------------------------
# Account Repository
# ---------------------------------------------------------------------------


class AccountRepository(ABC):
    """Abstract interface for account persistence (create, get by user and provider, list by user)."""

    @abstractmethod
    async def create(self, data: dict[str, Any]) -> Account:
        """Create an account from the given data. Returns the Account."""
        pass

    @abstractmethod
    async def get_by_user_and_provider(self, user_id: str, provider_id: str) -> Account | None:
        """Return the account for the given user and provider, or None."""
        pass

    @abstractmethod
    async def get_user_accounts(self, user_id: str) -> list[Account]:
        """Return all accounts linked to the given user."""
        pass


# ---------------------------------------------------------------------------
# Token Repository
# ---------------------------------------------------------------------------


class TokenRepository(ABC):
    """Abstract interface for short-lived verification tokens (e.g. email verify, password reset)."""

    @abstractmethod
    async def create(self, data: dict[str, Any]) -> Verification:
        """Create a verification record from the given data. Returns the Verification."""
        pass

    @abstractmethod
    async def get_by_identifier(self, identifier: str) -> Verification | None:
        """Return the first verification matching identifier, or None if not found."""
        pass

    @abstractmethod
    async def get_by_identifier_and_value(self, identifier: str, value: str) -> Verification | None:
        """Return the verification matching identifier and value, or None if not found."""
        pass

    @abstractmethod
    async def delete(self, verification_id: str) -> None:
        """Delete the verification by id."""
        pass


# ---------------------------------------------------------------------------
# Plugin Table Interface
# ---------------------------------------------------------------------------


class PluginTable(ABC):
    """Plugin-scoped table access. Plugins only get access to their own tables."""

    @abstractmethod
    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create a row with the given data. Returns the created row as a dict."""
        pass

    @abstractmethod
    async def find(self, query: dict[str, Any]) -> dict[str, Any] | None:
        """Find a single row matching the query. Returns the row dict or None."""
        pass

    @abstractmethod
    async def update(self, query: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """Update rows matching the query with data. Returns the updated row (or first) as a dict."""
        pass

    @abstractmethod
    async def delete(self, query: dict[str, Any]) -> None:
        """Delete rows matching the query."""
        pass


# ---------------------------------------------------------------------------
# Plugin DB Registry
# ---------------------------------------------------------------------------


class PluginDatabase(ABC):
    """Registry of plugin-scoped tables. Plugins cannot access core auth tables."""

    @abstractmethod
    def get_table(self, plugin_name: str, table_name: str) -> PluginTable:
        """Return a scoped table for the given plugin and table name."""
        pass

    def apply_plugin_schemas(self, plugin_schemas: dict[str, Any]) -> None:
        """Optionally create/migrate tables from plugin schemas.

        plugin_schemas format: { plugin_id: { table_name: { fields: {...}, ... } } }.
        Default is no-op; adapters that support plugin schemas override this.
        """
        _ = plugin_schemas  # no-op for adapters that don't support plugin schemas


# ---------------------------------------------------------------------------
# Main Adapter Interface
# ---------------------------------------------------------------------------


class AuthDatabaseAdapter(ABC):
    """Database adapter for auth101.

    Pass a connection string (or engine) to the concrete adapter; it owns the
    connection.
    """

    users: UserRepository
    sessions: SessionRepository
    accounts: AccountRepository
    tokens: TokenRepository
    plugins: PluginDatabase
