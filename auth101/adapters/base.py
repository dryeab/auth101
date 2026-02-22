"""
Database adapter base and field mapping.

Adapters provide storage and optional migration. User field mapping maps
auth101's internal field names to the database column/field names.
`auth101 migrate` always creates/updates the user table; mapping only customizes
the generated column names (default or your names).
"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Dict, Optional

if TYPE_CHECKING:
    from ..providers.storage.base import UserStore

# Internal field names auth101 uses (User dataclass attributes).
USER_FIELDS = ("id", "email", "password_hash", "is_active")

DEFAULT_USER_FIELD_MAPPING: Dict[str, str] = {
    "id": "id",
    "email": "email",
    "password_hash": "password_hash",
    "is_active": "is_active",
}


def normalize_field_mapping(
    mapping: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """Merge optional user mapping with defaults. Missing keys use internal name."""
    out = dict(DEFAULT_USER_FIELD_MAPPING)
    if mapping:
        for k in USER_FIELDS:
            if k in mapping:
                out[k] = mapping[k]
    return out


def has_custom_mapping(mapping: Optional[Dict[str, str]] = None) -> bool:
    """True if the user provided a non-identity mapping (custom column names)."""
    if not mapping:
        return False
    normalized = normalize_field_mapping(mapping)
    return normalized != DEFAULT_USER_FIELD_MAPPING or set(mapping) != set(USER_FIELDS)


class DatabaseAdapter(ABC):
    """
    Database adapter: provides a UserStore and optional migration.

    - get_user_store(field_mapping): returns a store that reads/writes using
      the given mapping (auth101 field name -> DB column/field name).
    - migrate_user_table: creates/updates the user table; field_mapping sets
      column names. CLI always runs migrate when supported.
    """

    @abstractmethod
    def get_user_store(
        self,
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> "UserStore":
        """Return a UserStore that uses the given field mapping (internal -> DB names)."""
        raise NotImplementedError()

    def supports_migrate(self) -> bool:
        """Whether this adapter can create/update the user table (e.g. CLI migrate)."""
        return False

    def migrate_user_table(
        self,
        table_name: str = "users",
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Create or ensure the user table exists with the given table name and column names.
        field_mapping (from user_field_mapping) customizes column names; migrate runs either way.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support migrate_user_table"
        )
