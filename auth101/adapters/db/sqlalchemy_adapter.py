"""SQLAlchemy implementation of the core `AuthDatabaseAdapter` interface."""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    insert,
    select,
    update,
)
from sqlalchemy.engine import Engine

from .base import (
    AccountRepository,
    AuthDatabaseAdapter,
    PluginDatabase,
    PluginTable,
    SessionRepository,
    TokenRepository,
    UserRepository,
)
from ...auth_core.domain import Account, Session, User, Verification


# ---------------------------------------------------------------------------
# Core table builders
# ---------------------------------------------------------------------------


def _build_user_table(metadata: MetaData, table_name: str = "users") -> Table:
    return Table(
        table_name,
        metadata,
        Column("id", String(36), primary_key=True),
        Column("name", String(255), nullable=False, default=""),
        Column("email", String(255), unique=True, nullable=False, index=True),
        Column("email_verified", Boolean, nullable=False, default=False),
        Column("image", String(512), nullable=True),
        Column("is_active", Boolean, nullable=False, default=True),
        Column("created_at", DateTime, nullable=False),
        Column("updated_at", DateTime, nullable=False),
    )


def _build_session_table(metadata: MetaData, table_name: str = "sessions") -> Table:
    return Table(
        table_name,
        metadata,
        Column("id", String(36), primary_key=True),
        Column("token", String(255), unique=True, nullable=False, index=True),
        Column("expires_at", DateTime, nullable=False),
        Column("user_id", String(36), nullable=False, index=True),
        Column("ip_address", String(45), nullable=True),
        Column("user_agent", String(512), nullable=True),
        Column("created_at", DateTime, nullable=True),
        Column("updated_at", DateTime, nullable=True),
    )


def _build_account_table(metadata: MetaData, table_name: str = "accounts") -> Table:
    return Table(
        table_name,
        metadata,
        Column("id", String(36), primary_key=True),
        Column("account_id", String(255), nullable=False, index=True),
        Column("provider_id", String(64), nullable=False, index=True),
        Column("user_id", String(36), nullable=False, index=True),
        Column("password", String(255), nullable=True),
        Column("access_token", Text, nullable=True),
        Column("refresh_token", Text, nullable=True),
        Column("id_token", Text, nullable=True),
        Column("access_token_expires_at", DateTime, nullable=True),
        Column("refresh_token_expires_at", DateTime, nullable=True),
        Column("scope", String(512), nullable=True),
        Column("created_at", DateTime, nullable=True),
        Column("updated_at", DateTime, nullable=True),
    )


def _build_verification_table(
    metadata: MetaData, table_name: str = "verifications"
) -> Table:
    return Table(
        table_name,
        metadata,
        Column("id", String(36), primary_key=True),
        Column("identifier", String(255), nullable=False, index=True),
        Column("value", String(255), nullable=False, index=True),
        Column("expires_at", DateTime, nullable=False),
        Column("created_at", DateTime, nullable=True),
        Column("updated_at", DateTime, nullable=True),
    )


def _build_plugin_table(
    metadata: MetaData, table_name: str
) -> Table:
    """Generic plugin table: simple key/value (JSON) store.

    We intentionally keep the schema minimal and only support lookups by `id`.
    The full record is stored as JSON in the `data` column.
    """
    return Table(
        table_name,
        metadata,
        Column("id", String(36), primary_key=True),
        Column("data", Text, nullable=False),
        Column("created_at", DateTime, nullable=False),
        Column("updated_at", DateTime, nullable=False),
    )


async def _run_in_thread(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)


# ---------------------------------------------------------------------------
# User repository
# ---------------------------------------------------------------------------


class SQLAlchemyUserRepository(UserRepository):
    def __init__(self, engine: Engine, metadata: MetaData, table_name: str = "users"):
        self._engine = engine
        self._metadata = metadata
        self._table = _build_user_table(metadata, table_name)
        self._table.create(self._engine, checkfirst=True)

    def _row_to_user(self, row: Any) -> User:
        m = row._mapping if hasattr(row, "_mapping") else row
        return User(
            id=str(m["id"]),
            name=str(m.get("name", "") or ""),
            email=str(m.get("email", "") or ""),
            email_verified=bool(m.get("email_verified", False)),
            image=str(m.get("image", "") or ""),
            is_active=bool(m.get("is_active", True)),
            created_at=m.get("created_at") or datetime.utcnow(),
            updated_at=m.get("updated_at") or datetime.utcnow(),
            extra={},
        )

    async def create(self, data: Dict[str, Any]) -> User:
        def op() -> User:
            now = datetime.utcnow()
            user_id = data.get("id") or str(uuid.uuid4())
            values = {
                "id": user_id,
                "name": data.get("name", "") or "",
                "email": data.get("email", "") or "",
                "email_verified": bool(data.get("email_verified", False)),
                "image": data.get("image", "") or "",
                "is_active": bool(data.get("is_active", True)),
                "created_at": data.get("created_at") or now,
                "updated_at": data.get("updated_at") or now,
            }
            with self._engine.begin() as conn:
                existing = conn.execute(
                    select(self._table).where(self._table.c.email == values["email"])
                ).first()
                if existing:
                    raise ValueError("user already exists")
                conn.execute(insert(self._table).values(**values))
                row = conn.execute(
                    select(self._table).where(self._table.c.id == user_id)
                ).first()
            return self._row_to_user(row)

        return await _run_in_thread(op)

    async def get_by_id(self, user_id: str) -> Optional[User]:
        def op() -> Optional[User]:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.id == user_id)
                ).first()
            if not row:
                return None
            return self._row_to_user(row)

        return await _run_in_thread(op)

    async def get_by_email(self, email: str) -> Optional[User]:
        def op() -> Optional[User]:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.email == email)
                ).first()
            if not row:
                return None
            return self._row_to_user(row)

        return await _run_in_thread(op)

    async def update(self, user_id: str, data: Dict[str, Any]) -> User:
        def op() -> User:
            now = datetime.utcnow()
            with self._engine.begin() as conn:
                conn.execute(
                    update(self._table)
                    .where(self._table.c.id == user_id)
                    .values(
                        **{
                            "name": data.get("name"),
                            "email": data.get("email"),
                            "email_verified": data.get("email_verified"),
                            "image": data.get("image"),
                            "is_active": data.get("is_active"),
                            "updated_at": now,
                        }
                    )
                )
                row = conn.execute(
                    select(self._table).where(self._table.c.id == user_id)
                ).first()
            if not row:
                raise ValueError("user not found")
            return self._row_to_user(row)

        return await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Session repository
# ---------------------------------------------------------------------------


class SQLAlchemySessionRepository(SessionRepository):
    def __init__(
        self, engine: Engine, metadata: MetaData, table_name: str = "sessions"
    ):
        self._engine = engine
        self._metadata = metadata
        self._table = _build_session_table(metadata, table_name)
        self._table.create(self._engine, checkfirst=True)

    def _row_to_session(self, row: Any) -> Session:
        m = row._mapping if hasattr(row, "_mapping") else row
        return Session(
            id=str(m["id"]),
            token=str(m["token"]),
            expires_at=m["expires_at"],
            user_id=str(m["user_id"]),
            ip_address=m.get("ip_address"),
            user_agent=m.get("user_agent"),
            created_at=m.get("created_at"),
            updated_at=m.get("updated_at"),
        )

    async def create(self, data: Dict[str, Any]) -> Session:
        def op() -> Session:
            now = datetime.utcnow()
            session_id = data.get("id") or str(uuid.uuid4())
            values = {
                "id": session_id,
                "token": data["token"],
                "expires_at": data["expires_at"],
                "user_id": data["user_id"],
                "ip_address": data.get("ip_address"),
                "user_agent": data.get("user_agent"),
                "created_at": data.get("created_at") or now,
                "updated_at": data.get("updated_at") or now,
            }
            with self._engine.begin() as conn:
                conn.execute(insert(self._table).values(**values))
                row = conn.execute(
                    select(self._table).where(self._table.c.id == session_id)
                ).first()
            return self._row_to_session(row)

        return await _run_in_thread(op)

    async def get(self, session_id: str) -> Optional[Session]:
        def op() -> Optional[Session]:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.id == session_id)
                ).first()
            if not row:
                return None
            return self._row_to_session(row)

        return await _run_in_thread(op)

    async def delete(self, session_id: str) -> None:
        def op() -> None:
            with self._engine.begin() as conn:
                conn.execute(
                    delete(self._table).where(self._table.c.id == session_id)
                )

        await _run_in_thread(op)

    async def delete_user_sessions(self, user_id: str) -> None:
        def op() -> None:
            with self._engine.begin() as conn:
                conn.execute(
                    delete(self._table).where(self._table.c.user_id == user_id)
                )

        await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Account repository
# ---------------------------------------------------------------------------


class SQLAlchemyAccountRepository(AccountRepository):
    def __init__(
        self, engine: Engine, metadata: MetaData, table_name: str = "accounts"
    ):
        self._engine = engine
        self._metadata = metadata
        self._table = _build_account_table(metadata, table_name)
        self._table.create(self._engine, checkfirst=True)

    def _row_to_account(self, row: Any) -> Account:
        m = row._mapping if hasattr(row, "_mapping") else row
        return Account(
            id=str(m["id"]),
            account_id=str(m["account_id"]),
            provider_id=str(m["provider_id"]),
            user_id=str(m["user_id"]),
            password=m.get("password"),
            access_token=m.get("access_token"),
            refresh_token=m.get("refresh_token"),
            id_token=m.get("id_token"),
            access_token_expires_at=m.get("access_token_expires_at"),
            refresh_token_expires_at=m.get("refresh_token_expires_at"),
            scope=m.get("scope"),
            created_at=m.get("created_at"),
            updated_at=m.get("updated_at"),
        )

    async def link(self, data: Dict[str, Any]) -> Account:
        def op() -> Account:
            now = datetime.utcnow()
            account_id = data.get("id") or str(uuid.uuid4())
            values = {
                "id": account_id,
                "account_id": data["account_id"],
                "provider_id": data["provider_id"],
                "user_id": data["user_id"],
                "password": data.get("password"),
                "access_token": data.get("access_token"),
                "refresh_token": data.get("refresh_token"),
                "id_token": data.get("id_token"),
                "access_token_expires_at": data.get("access_token_expires_at"),
                "refresh_token_expires_at": data.get("refresh_token_expires_at"),
                "scope": data.get("scope"),
                "created_at": data.get("created_at") or now,
                "updated_at": data.get("updated_at") or now,
            }
            with self._engine.begin() as conn:
                conn.execute(insert(self._table).values(**values))
                row = conn.execute(
                    select(self._table).where(self._table.c.id == account_id)
                ).first()
            return self._row_to_account(row)

        return await _run_in_thread(op)

    async def get(
        self, provider: str, provider_account_id: str
    ) -> Optional[Account]:
        def op() -> Optional[Account]:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(
                        self._table.c.provider_id == provider,
                        self._table.c.account_id == provider_account_id,
                    )
                ).first()
            if not row:
                return None
            return self._row_to_account(row)

        return await _run_in_thread(op)

    async def get_user_accounts(self, user_id: str) -> List[Account]:
        def op() -> List[Account]:
            with self._engine.begin() as conn:
                rows = conn.execute(
                    select(self._table).where(self._table.c.user_id == user_id)
                ).all()
            return [self._row_to_account(r) for r in rows]

        return await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Token repository
# ---------------------------------------------------------------------------


class SQLAlchemyTokenRepository(TokenRepository):
    def __init__(
        self, engine: Engine, metadata: MetaData, table_name: str = "verifications"
    ):
        self._engine = engine
        self._metadata = metadata
        self._table = _build_verification_table(metadata, table_name)
        self._table.create(self._engine, checkfirst=True)

    def _row_to_verification(self, row: Any) -> Verification:
        m = row._mapping if hasattr(row, "_mapping") else row
        return Verification(
            id=str(m["id"]),
            identifier=str(m["identifier"]),
            value=str(m["value"]),
            expires_at=m["expires_at"],
            created_at=m.get("created_at"),
            updated_at=m.get("updated_at"),
        )

    async def create(self, data: Dict[str, Any]) -> Verification:
        def op() -> Verification:
            now = datetime.utcnow()
            verification_id = data.get("id") or str(uuid.uuid4())
            values = {
                "id": verification_id,
                "identifier": data["identifier"],
                "value": data["value"],
                "expires_at": data["expires_at"],
                "created_at": data.get("created_at") or now,
                "updated_at": data.get("updated_at") or now,
            }
            with self._engine.begin() as conn:
                conn.execute(insert(self._table).values(**values))
                row = conn.execute(
                    select(self._table).where(self._table.c.id == verification_id)
                ).first()
            return self._row_to_verification(row)

        return await _run_in_thread(op)

    async def use(self, identifier: str, token: str) -> Optional[Verification]:
        def op() -> Optional[Verification]:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(
                        self._table.c.identifier == identifier,
                        self._table.c.value == token,
                    )
                ).first()
                if not row:
                    return None
                verification = self._row_to_verification(row)
                if verification.expires_at < datetime.utcnow():
                    # Expired; delete and return None
                    conn.execute(
                        delete(self._table).where(self._table.c.id == verification.id)
                    )
                    return None
                conn.execute(
                    delete(self._table).where(self._table.c.id == verification.id)
                )
            return verification

        return await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Plugin database
# ---------------------------------------------------------------------------


class SQLAlchemyPluginTable(PluginTable):
    def __init__(self, engine: Engine, metadata: MetaData, table_name: str):
        self._engine = engine
        self._metadata = metadata
        self._table = _build_plugin_table(metadata, table_name)
        self._table.create(self._engine, checkfirst=True)

    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        def op() -> Dict[str, Any]:
            now = datetime.utcnow()
            record_id = data.get("id") or str(uuid.uuid4())
            payload = dict(data)
            payload["id"] = record_id
            with self._engine.begin() as conn:
                conn.execute(
                    insert(self._table).values(
                        id=record_id,
                        data=json.dumps(payload),
                        created_at=now,
                        updated_at=now,
                    )
                )
            return payload

        return await _run_in_thread(op)

    async def find(self, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        def op() -> Optional[Dict[str, Any]]:
            record_id = query.get("id")
            if record_id is None:
                return None
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.id == record_id)
                ).first()
            if not row:
                return None
            m = row._mapping if hasattr(row, "_mapping") else row
            return json.loads(m["data"])

        return await _run_in_thread(op)

    async def update(
        self, query: Dict[str, Any], data: Dict[str, Any]
    ) -> Dict[str, Any]:
        def op() -> Dict[str, Any]:
            record_id = query.get("id")
            if record_id is None:
                raise ValueError("only id-based queries are supported for plugin tables")
            now = datetime.utcnow()
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.id == record_id)
                ).first()
                if not row:
                    raise ValueError("record not found")
                m = row._mapping if hasattr(row, "_mapping") else row
                existing = json.loads(m["data"])
                existing.update(data)
                payload = existing
                conn.execute(
                    update(self._table)
                    .where(self._table.c.id == record_id)
                    .values(data=json.dumps(payload), updated_at=now)
                )
            return payload

        return await _run_in_thread(op)

    async def delete(self, query: Dict[str, Any]) -> None:
        def op() -> None:
            record_id = query.get("id")
            if record_id is None:
                return
            with self._engine.begin() as conn:
                conn.execute(
                    delete(self._table).where(self._table.c.id == record_id)
                )

        await _run_in_thread(op)


class SQLAlchemyPluginDatabase(PluginDatabase):
    def __init__(self, engine: Engine, metadata: MetaData, prefix: str = "plugin_"):
        self._engine = engine
        self._metadata = metadata
        self._prefix = prefix
        self._tables: Dict[str, SQLAlchemyPluginTable] = {}

    def _table_key(self, plugin_name: str, table_name: str) -> str:
        return f"{plugin_name}:{table_name}"

    def _table_name(self, plugin_name: str, table_name: str) -> str:
        safe_plugin = plugin_name.replace(" ", "_")
        safe_table = table_name.replace(" ", "_")
        return f"{self._prefix}{safe_plugin}_{safe_table}"

    def get_table(self, plugin_name: str, table_name: str) -> PluginTable:
        key = self._table_key(plugin_name, table_name)
        if key not in self._tables:
            physical_name = self._table_name(plugin_name, table_name)
            self._tables[key] = SQLAlchemyPluginTable(
                self._engine, self._metadata, physical_name
            )
        return self._tables[key]


# ---------------------------------------------------------------------------
# Main adapter
# ---------------------------------------------------------------------------


class SQLAlchemyAuthDatabaseAdapter(AuthDatabaseAdapter):
    """Concrete `AuthDatabaseAdapter` backed by SQLAlchemy Core."""

    def __init__(
        self,
        database_url: str,
        *,
        user_table: str = "users",
        session_table: str = "sessions",
        account_table: str = "accounts",
        verification_table: str = "verifications",
    ) -> None:
        self._database_url = database_url
        self._user_table_name = user_table
        self._session_table_name = session_table
        self._account_table_name = account_table
        self._verification_table_name = verification_table

        self._engine: Optional[Engine] = None
        self._metadata = MetaData()

        # Repositories are initialized in connect()
        self.users: UserRepository
        self.sessions: SessionRepository
        self.accounts: AccountRepository
        self.tokens: TokenRepository
        self.plugins: PluginDatabase

    async def connect(self) -> None:
        if self._engine is not None:
            return

        try:
            engine = create_engine(self._database_url, future=True)
        except ImportError:  # pragma: no cover - import error path
            raise ImportError("SQLAlchemy is required: pip install sqlalchemy")

        self._engine = engine

        # Initialize repositories and plugin database
        self.users = SQLAlchemyUserRepository(
            self._engine, self._metadata, self._user_table_name
        )
        self.sessions = SQLAlchemySessionRepository(
            self._engine, self._metadata, self._session_table_name
        )
        self.accounts = SQLAlchemyAccountRepository(
            self._engine, self._metadata, self._account_table_name
        )
        self.tokens = SQLAlchemyTokenRepository(
            self._engine, self._metadata, self._verification_table_name
        )
        self.plugins = SQLAlchemyPluginDatabase(self._engine, self._metadata)

        # Eagerly create all tables
        def op() -> None:
            self._metadata.create_all(self._engine)

        await _run_in_thread(op)

    async def disconnect(self) -> None:
        if self._engine is None:
            return

        engine = self._engine
        self._engine = None

        def op() -> None:
            engine.dispose()

        await _run_in_thread(op)
