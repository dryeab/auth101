"""Django ORM database adapter with optional field mapping."""

from typing import Any, Dict, Optional, Type

from ..features.email_password.models import User
from ..providers.storage.base import UserStore
from .base import DatabaseAdapter, normalize_field_mapping


class DjangoUserStore(UserStore):
    """
    User store backed by a Django model with configurable field mapping.

    The Django model must have attributes (or mapped column names) for
    id, email, password_hash, is_active. Use user_field_mapping when your
    model uses different attribute names (e.g. userId, passwordHash).
    """

    def __init__(
        self,
        model_class: Type[Any],
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> None:
        self.model = model_class
        self._mapping = normalize_field_mapping(field_mapping)

    def _get_attr(self, instance: Any, internal_name: str) -> Any:
        return getattr(instance, self._mapping[internal_name])

    def _set_attr(self, instance: Any, internal_name: str, value: Any) -> None:
        setattr(instance, self._mapping[internal_name], value)

    def _to_model(self, db_user: Any) -> User:
        return User(
            id=str(self._get_attr(db_user, "id")),
            email=str(self._get_attr(db_user, "email") or ""),
            password_hash=str(self._get_attr(db_user, "password_hash") or ""),
            is_active=bool(self._get_attr(db_user, "is_active")),
            extra={},
        )

    def _to_db(self, user: User) -> Any:
        return self.model(
            **{
                self._mapping["id"]: user.id,
                self._mapping["email"]: user.email,
                self._mapping["password_hash"]: user.password_hash,
                self._mapping["is_active"]: user.is_active,
            }
        )

    def create_user(self, user: User) -> User:
        email_col = self._mapping["email"]
        if self.model.objects.filter(**{email_col: user.email}).exists():
            raise ValueError("user already exists")
        db_user = self._to_db(user)
        db_user.save()
        return self._to_model(db_user)

    def get_user_by_email(self, email: str) -> Optional[User]:
        email_col = self._mapping["email"]
        try:
            db_user = self.model.objects.get(**{email_col: email})
            return self._to_model(db_user)
        except self.model.DoesNotExist:
            return None

    def update_user(self, user: User) -> User:
        email_col = self._mapping["email"]
        try:
            db_user = self.model.objects.get(**{email_col: user.email})
            self._set_attr(db_user, "password_hash", user.password_hash)
            self._set_attr(db_user, "is_active", user.is_active)
            db_user.save()
            return self._to_model(db_user)
        except self.model.DoesNotExist:
            raise ValueError("user not found")


class DjangoAdapter(DatabaseAdapter):
    """
    Django ORM adapter. Pass your User model class. Supports field mapping
    so you can use existing models with different column/attribute names.

    Example:
        from auth101.adapters import DjangoAdapter
        from myapp.models import AuthUser

        adapter = DjangoAdapter(AuthUser)
        auth = Auth101(secret=settings.SECRET_KEY, database=adapter)

    With custom field names:
        auth = Auth101(
            secret="...",
            database=DjangoAdapter(AuthUser),
            user_field_mapping={"id": "userId", "password_hash": "passwordHash"},
        )
    """

    def __init__(self, model_class: Type[Any]) -> None:
        self._model_class = model_class

    def get_user_store(
        self,
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> UserStore:
        return DjangoUserStore(self._model_class, field_mapping=field_mapping)

    def supports_migrate(self) -> bool:
        return False

    def migrate_user_table(
        self,
        table_name: str = "users",
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> None:
        raise NotImplementedError(
            "Django adapter does not create tables; define your user model and run manage.py migrate"
        )
