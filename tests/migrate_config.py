"""Config module for CLI migrate tests. Must define database and optionally user_field_mapping (custom column names)."""

from auth101.adapters import SQLAlchemyAdapter

database = SQLAlchemyAdapter("sqlite:///:memory:")
user_field_mapping = None
