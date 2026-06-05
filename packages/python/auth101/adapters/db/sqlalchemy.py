"""SQLAlchemy implementation of the core `AuthDatabaseAdapter` interface."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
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

from ...domain.account import Account
from ...domain.session import Session
from ...domain.user import User
from ...domain.verification import Verification
from ...plugins.schema import TableDef, normalize_plugin_schema
from .base import (
    AccountRepository,
    AuthDatabaseAdapter,
    PluginDatabase,
    PluginTable,
    SessionRepository,
    TokenRepository,
    UserRepository,
)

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


def _build_verification_table(metadata: MetaData, table_name: str = "verifications") -> Table:
    return Table(
        table_name,
        metadata,
        Column("id", String(36), primary_key=True),
        Column("identifier", String(255), nullable=False, index=True),
        Column("value", Text, nullable=False),
        Column("expires_at", DateTime, nullable=False),
        Column("created_at", DateTime, nullable=True),
        Column("updated_at", DateTime, nullable=True),
    )


def _build_plugin_table(metadata: MetaData, table_name: str) -> Table:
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


def _build_plugin_table_from_schema(
    metadata: MetaData, table_name: str, table_def: TableDef | dict[str, Any]
) -> Table:
    """Build a SQLAlchemy Table from a plugin schema table definition."""
    cols = [Column("id", String(36), primary_key=True)]
    fields = table_def.get("fields") or {}
    for field_name, field_def in fields.items():
        typ = field_def.get("type", "string")
        required = field_def.get("required", True)
        unique = field_def.get("unique", False)
        if typ == "string":
            col = Column(field_name, String(255), nullable=not required, unique=unique)
        elif typ == "number":
            col = Column(field_name, Integer, nullable=not required, unique=unique)
        elif typ == "boolean":
            col = Column(field_name, Boolean, nullable=not required, unique=unique)
        elif typ == "date":
            col = Column(field_name, DateTime, nullable=not required, unique=unique)
        else:
            col = Column(field_name, String(255), nullable=not required, unique=unique)
        cols.append(col)
    cols.append(Column("created_at", DateTime, nullable=False))  # type: ignore[arg-type]
    cols.append(Column("updated_at", DateTime, nullable=False))  # type: ignore[arg-type]
    return Table(table_name, metadata, *cols)


T = TypeVar("T")


async def _run_in_thread(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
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
            created_at=m.get("created_at") or datetime.now(UTC),
            updated_at=m.get("updated_at") or datetime.now(UTC),
        )

    async def create(self, data: dict[str, Any]) -> User:
        def op() -> User:
            now = datetime.now(UTC)
            user_id = data.get("id") or str(uuid.uuid4())
            values = {
                "id": user_id,
                "name": data.get("name", "") or "",
                "email": data.get("email", "") or "",
                "email_verified": bool(data.get("email_verified", False)),
                "image": data.get("image", "") or "",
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
                row = conn.execute(select(self._table).where(self._table.c.id == user_id)).first()
            return self._row_to_user(row)

        return await _run_in_thread(op)

    async def get_by_id(self, user_id: str) -> User | None:
        def op() -> User | None:
            with self._engine.begin() as conn:
                row = conn.execute(select(self._table).where(self._table.c.id == user_id)).first()
            if not row:
                return None
            return self._row_to_user(row)

        return await _run_in_thread(op)

    async def get_by_email(self, email: str) -> User | None:
        def op() -> User | None:
            with self._engine.begin() as conn:
                row = conn.execute(select(self._table).where(self._table.c.email == email)).first()
            if not row:
                return None
            return self._row_to_user(row)

        return await _run_in_thread(op)

    async def update(self, user_id: str, data: dict[str, Any]) -> User:
        def op() -> User:
            now = datetime.now(UTC)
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
                            "updated_at": now,
                        }
                    )
                )
                row = conn.execute(select(self._table).where(self._table.c.id == user_id)).first()
            if not row:
                raise ValueError("user not found")
            return self._row_to_user(row)

        return await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Session repository
# ---------------------------------------------------------------------------


class SQLAlchemySessionRepository(SessionRepository):
    def __init__(self, engine: Engine, metadata: MetaData, table_name: str = "sessions"):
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

    async def create(self, data: dict[str, Any]) -> Session:
        def op() -> Session:
            now = datetime.now(UTC)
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

    async def get(self, session_id: str) -> Session | None:
        def op() -> Session | None:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.id == session_id)
                ).first()
            if not row:
                return None
            return self._row_to_session(row)

        return await _run_in_thread(op)

    async def get_by_token(self, token: str) -> Session | None:
        def op() -> Session | None:
            with self._engine.begin() as conn:
                row = conn.execute(select(self._table).where(self._table.c.token == token)).first()
            if not row:
                return None
            return self._row_to_session(row)

        return await _run_in_thread(op)

    async def delete(self, session_id: str) -> None:
        def op() -> None:
            with self._engine.begin() as conn:
                conn.execute(delete(self._table).where(self._table.c.id == session_id))

        await _run_in_thread(op)

    async def delete_user_sessions(self, user_id: str) -> None:
        def op() -> None:
            with self._engine.begin() as conn:
                conn.execute(delete(self._table).where(self._table.c.user_id == user_id))

        await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Account repository
# ---------------------------------------------------------------------------


class SQLAlchemyAccountRepository(AccountRepository):
    def __init__(self, engine: Engine, metadata: MetaData, table_name: str = "accounts"):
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

    async def create(self, data: dict[str, Any]) -> Account:
        def op() -> Account:
            now = datetime.now(UTC)
            row_id = data.get("id") or str(uuid.uuid4())
            values = {
                "id": row_id,
                "account_id": (
                    data.get("account_id")
                    or data.get("provider_user_id")
                    or str(data.get("user_id") or "")
                ),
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
                row = conn.execute(select(self._table).where(self._table.c.id == row_id)).first()
            return self._row_to_account(row)

        return await _run_in_thread(op)

    async def get_by_user_and_provider(self, user_id: str, provider_id: str) -> Account | None:
        def op() -> Account | None:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(
                        self._table.c.user_id == user_id,
                        self._table.c.provider_id == provider_id,
                    )
                ).first()
            if not row:
                return None
            return self._row_to_account(row)

        return await _run_in_thread(op)

    async def get(self, provider: str, provider_account_id: str) -> Account | None:
        def op() -> Account | None:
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

    async def get_user_accounts(self, user_id: str) -> list[Account]:
        def op() -> list[Account]:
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
    def __init__(self, engine: Engine, metadata: MetaData, table_name: str = "verifications"):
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

    async def create(self, data: dict[str, Any]) -> Verification:
        def op() -> Verification:
            now = datetime.now(UTC)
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

    async def get_by_identifier(self, identifier: str) -> Verification | None:
        def op() -> Verification | None:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(self._table.c.identifier == identifier)
                ).first()
            if not row:
                return None
            return self._row_to_verification(row)

        return await _run_in_thread(op)

    async def get_by_identifier_and_value(self, identifier: str, value: str) -> Verification | None:
        def op() -> Verification | None:
            with self._engine.begin() as conn:
                row = conn.execute(
                    select(self._table).where(
                        self._table.c.identifier == identifier,
                        self._table.c.value == value,
                    )
                ).first()
            if not row:
                return None
            return self._row_to_verification(row)

        return await _run_in_thread(op)

    async def delete(self, verification_id: str) -> None:
        def op() -> None:
            with self._engine.begin() as conn:
                conn.execute(delete(self._table).where(self._table.c.id == verification_id))

        return await _run_in_thread(op)


# ---------------------------------------------------------------------------
# Plugin database
# ---------------------------------------------------------------------------


class SQLAlchemyPluginTable(PluginTable):
    """Generic plugin table (id + JSON data column)."""

    def __init__(self, engine: Engine, metadata: MetaData, table_name: str):
        self._engine = engine
        self._metadata = metadata
        self._table = _build_plugin_table(metadata, table_name)
        self._table.create(self._engine, checkfirst=True)

    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        def op() -> dict[str, Any]:
            now = datetime.now(UTC)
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

    async def find(self, query: dict[str, Any]) -> dict[str, Any] | None:
        def op() -> dict[str, Any] | None:
            record_id = query.get("id")
            if record_id is None:
                return None
            with self._engine.begin() as conn:
                row = conn.execute(select(self._table).where(self._table.c.id == record_id)).first()
            if not row:
                return None
            data_val = row._mapping["data"] if hasattr(row, "_mapping") else row[1]
            raw = json.loads(data_val)
            assert isinstance(raw, dict), "plugin data must be a JSON object"
            return raw

        return await _run_in_thread(op)

    async def update(self, query: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        def op() -> dict[str, Any]:
            record_id = query.get("id")
            if record_id is None:
                raise ValueError("only id-based queries are supported for plugin tables")
            now = datetime.now(UTC)
            with self._engine.begin() as conn:
                row = conn.execute(select(self._table).where(self._table.c.id == record_id)).first()
                if not row:
                    raise ValueError("record not found")
                data_val = row._mapping["data"] if hasattr(row, "_mapping") else row[1]
                existing = json.loads(data_val)
                existing.update(data)
                payload = existing
                conn.execute(
                    update(self._table)
                    .where(self._table.c.id == record_id)
                    .values(data=json.dumps(payload), updated_at=now)
                )
            assert isinstance(payload, dict), "payload must be dict"
            return payload

        return await _run_in_thread(op)

    async def delete(self, query: dict[str, Any]) -> None:
        def op() -> None:
            record_id = query.get("id")
            if record_id is None:
                return
            with self._engine.begin() as conn:
                conn.execute(delete(self._table).where(self._table.c.id == record_id))

        await _run_in_thread(op)


class SQLAlchemyPluginTableTyped(PluginTable):
    """Plugin table with real columns from a schema (no JSON blob)."""

    def __init__(self, engine: Engine, table: Table):
        self._engine = engine
        self._table = table
        self._table.create(self._engine, checkfirst=True)

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        m = row._mapping if hasattr(row, "_mapping") else row
        out = dict(m)
        for k in ("created_at", "updated_at"):
            if k in out and hasattr(out[k], "isoformat"):
                out[k] = out[k]  # keep as datetime for now; caller can serialize
        return out

    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        def op() -> dict[str, Any]:
            now = datetime.now(UTC)
            record_id = data.get("id") or str(uuid.uuid4())
            values = {"id": record_id, "created_at": now, "updated_at": now}
            for col in self._table.c:
                if col.name in ("id", "created_at", "updated_at"):
                    continue
                if col.name in data:
                    val = data[col.name]
                    if hasattr(val, "isoformat"):
                        val = val
                    values[col.name] = val
                elif col.nullable:
                    values[col.name] = None
            with self._engine.begin() as conn:
                conn.execute(insert(self._table).values(**values))
            return {**data, "id": record_id, "created_at": now, "updated_at": now}

        return await _run_in_thread(op)

    async def find(self, query: dict[str, Any]) -> dict[str, Any] | None:
        def op() -> dict[str, Any] | None:
            record_id = query.get("id")
            if record_id is None:
                return None
            with self._engine.begin() as conn:
                row = conn.execute(select(self._table).where(self._table.c.id == record_id)).first()
            if not row:
                return None
            return self._row_to_dict(row)

        return await _run_in_thread(op)

    async def update(self, query: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        def op() -> dict[str, Any]:
            record_id = query.get("id")
            if record_id is None:
                raise ValueError("only id-based queries are supported for plugin tables")
            now = datetime.now(UTC)
            update_vals = {"updated_at": now}
            for col in self._table.c:
                if col.name in ("id", "created_at", "updated_at"):
                    continue
                if col.name in data:
                    update_vals[col.name] = data[col.name]
            with self._engine.begin() as conn:
                conn.execute(
                    update(self._table).where(self._table.c.id == record_id).values(**update_vals)
                )
                row = conn.execute(select(self._table).where(self._table.c.id == record_id)).first()
            if not row:
                raise ValueError("record not found")
            return self._row_to_dict(row)

        return await _run_in_thread(op)

    async def delete(self, query: dict[str, Any]) -> None:
        def op() -> None:
            record_id = query.get("id")
            if record_id is None:
                return
            with self._engine.begin() as conn:
                conn.execute(delete(self._table).where(self._table.c.id == record_id))

        await _run_in_thread(op)


class SQLAlchemyPluginDatabase(PluginDatabase):
    def __init__(self, engine: Engine, metadata: MetaData, prefix: str = "plugin_"):
        self._engine = engine
        self._metadata = metadata
        self._prefix = prefix
        self._tables: dict[str, SQLAlchemyPluginTable] = {}
        self._typed_tables: dict[str, Table] = {}

    def _table_key(self, plugin_name: str, table_name: str) -> str:
        return f"{plugin_name}:{table_name}"

    def _table_name(self, plugin_name: str, table_name: str) -> str:
        safe_plugin = plugin_name.replace(" ", "_")
        safe_table = table_name.replace(" ", "_")
        return f"{self._prefix}{safe_plugin}_{safe_table}"

    def apply_plugin_schemas(self, plugin_schemas: dict[str, Any]) -> None:
        for plugin_id, schema in plugin_schemas.items():
            try:
                normalized = normalize_plugin_schema(schema)
            except (TypeError, ValueError):
                continue
            for table_name, table_def in normalized.items():
                if table_def.get("disable_migration"):
                    continue
                key = self._table_key(plugin_id, table_name)
                physical_name = self._table_name(plugin_id, table_name)
                table = _build_plugin_table_from_schema(self._metadata, physical_name, table_def)
                table.create(self._engine, checkfirst=True)
                self._typed_tables[key] = table

    def get_table(self, plugin_name: str, table_name: str) -> PluginTable:
        key = self._table_key(plugin_name, table_name)
        if key in self._typed_tables:
            return SQLAlchemyPluginTableTyped(self._engine, self._typed_tables[key])
        if key not in self._tables:
            physical_name = self._table_name(plugin_name, table_name)
            self._tables[key] = SQLAlchemyPluginTable(self._engine, self._metadata, physical_name)
        return self._tables[key]


# ---------------------------------------------------------------------------
# Main adapter
# ---------------------------------------------------------------------------


class SQLAlchemyAdapter(AuthDatabaseAdapter):
    """Concrete `AuthDatabaseAdapter` backed by SQLAlchemy Core.

    Pass a connection string; the adapter creates the engine and is ready
    immediately.
    """

    def __init__(
        self,
        database_url: str,
        *,
        user_table: str = "users",
        session_table: str = "sessions",
        account_table: str = "accounts",
        verification_table: str = "verifications",
    ) -> None:
        try:
            self._engine = create_engine(database_url, future=True)
        except ImportError as err:  # pragma: no cover - import error path
            raise ImportError("SQLAlchemy is required: pip install sqlalchemy") from err

        self._metadata = MetaData()

        self.users = SQLAlchemyUserRepository(self._engine, self._metadata, user_table)
        self.sessions = SQLAlchemySessionRepository(self._engine, self._metadata, session_table)
        self.accounts = SQLAlchemyAccountRepository(self._engine, self._metadata, account_table)
        self.tokens = SQLAlchemyTokenRepository(self._engine, self._metadata, verification_table)
        self.plugins = SQLAlchemyPluginDatabase(self._engine, self._metadata)

        self._metadata.create_all(self._engine)
