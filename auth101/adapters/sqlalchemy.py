"""SQLAlchemy database adapter with optional field mapping and migrate support."""

from typing import Any, Dict, Optional, Union

from sqlalchemy import Boolean, Column, MetaData, String, Table, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..features.email_password.models import User
from ..providers.storage.base import UserStore
from .base import (
    DEFAULT_USER_FIELD_MAPPING,
    DatabaseAdapter,
    normalize_field_mapping,
)

def _build_user_table(
    table_name: str,
    field_mapping: Dict[str, str],
    metadata: Optional[MetaData] = None,
) -> Table:
    """Build SQLAlchemy Table for users with mapped column names."""
    if metadata is None:
        metadata = MetaData()
    return Table(
        table_name,
        metadata,
        Column(field_mapping["id"], String(36), primary_key=True),
        Column(field_mapping["email"], String(255), unique=True, nullable=False, index=True),
        Column(field_mapping["password_hash"], String(255), nullable=False),
        Column(field_mapping["is_active"], Boolean, default=True, nullable=False),
    )


class SQLAlchemyUserStore(UserStore):
    """User store backed by SQLAlchemy with configurable column names via field mapping."""

    def __init__(
        self,
        engine: Engine,
        table_name: str = "users",
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> None:
        self.engine = engine
        self.table_name = table_name
        self._mapping = normalize_field_mapping(field_mapping)
        self._metadata = MetaData()
        self._table = _build_user_table(table_name, self._mapping, self._metadata)
        self._table.create(self.engine, checkfirst=True)
        self.SessionLocal = sessionmaker(bind=engine)

    def _col(self, internal_name: str) -> str:
        return self._mapping[internal_name]

    def _row_to_user(self, row: Any) -> User:
        c = self._table.c
        return User(
            id=str(row._mapping[c[self._col("id")]]),
            email=str(row._mapping[c[self._col("email")]] or ""),
            password_hash=str(row._mapping[c[self._col("password_hash")]] or ""),
            is_active=bool(row._mapping[c[self._col("is_active")]]),
            extra={},
        )

    def _user_to_row(self, user: User) -> Dict[str, Any]:
        return {
            self._col("id"): user.id,
            self._col("email"): user.email,
            self._col("password_hash"): user.password_hash,
            self._col("is_active"): user.is_active,
        }

    def create_user(self, user: User) -> User:
        session: Session = self.SessionLocal()
        try:
            sel = self._table.select().where(
                self._table.c[self._col("email")] == user.email
            )
            existing = session.execute(sel).first()
            if existing:
                raise ValueError("user already exists")
            ins = self._table.insert().values(**self._user_to_row(user))
            session.execute(ins)
            session.commit()
            return self.get_user_by_email(user.email) or user
        finally:
            session.close()

    def get_user_by_email(self, email: str) -> Optional[User]:
        session: Session = self.SessionLocal()
        try:
            sel = self._table.select().where(
                self._table.c[self._col("email")] == email
            )
            row = session.execute(sel).first()
            if not row:
                return None
            return self._row_to_user(row)
        finally:
            session.close()

    def update_user(self, user: User) -> User:
        session: Session = self.SessionLocal()
        try:
            upd = (
                self._table.update()
                .where(self._table.c[self._col("email")] == user.email)
                .values(
                    **{
                        self._col("password_hash"): user.password_hash,
                        self._col("is_active"): user.is_active,
                    }
                )
            )
            session.execute(upd)
            session.commit()
            return self.get_user_by_email(user.email) or user
        finally:
            session.close()


class SQLAlchemyAdapter(DatabaseAdapter):
    """
    SQL database adapter using SQLAlchemy.

    Pass an engine or a database URL. Supports field mapping and CLI migrate.

    Example:
        from sqlalchemy import create_engine
        from auth101.adapters import SQLAlchemyAdapter

        engine = create_engine("sqlite:///auth.db")
        adapter = SQLAlchemyAdapter(engine)
        auth = Auth101(secret="...", database=adapter)

    With existing user table (custom column names):
        adapter = SQLAlchemyAdapter(engine)
        auth = Auth101(
            secret="...",
            database=adapter,
            user_field_mapping={"id": "userId", "email": "email", "password_hash": "passwordHash", "is_active": "is_active"},
        )
    """

    def __init__(
        self,
        engine_or_url: Union[Engine, str],
        table_name: str = "users",
    ) -> None:
        if isinstance(engine_or_url, str):
            try:
                self._engine = create_engine(engine_or_url)
            except ImportError:
                raise ImportError("SQLAlchemy is required: pip install sqlalchemy")
        else:
            self._engine = engine_or_url
        self._table_name = table_name

    def get_user_store(
        self,
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> UserStore:
        mapping = normalize_field_mapping(field_mapping)
        return SQLAlchemyUserStore(
            self._engine,
            table_name=self._table_name,
            field_mapping=mapping,
        )

    def supports_migrate(self) -> bool:
        return True

    def migrate_user_table(
        self,
        table_name: str = "users",
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> None:
        mapping = normalize_field_mapping(field_mapping)
        meta = MetaData()
        table = _build_user_table(table_name, mapping, meta)
        table.create(self._engine, checkfirst=True)
