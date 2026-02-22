"""
Auth101 CLI. Use `auth101 migrate` to create or update the user table.

Config module must export:
  - database: DatabaseAdapter instance
  - user_field_mapping: optional dict (maps auth101 field names to your column names;
    migrate still runs and creates/updates the table using those names)

Example config module (e.g. myapp/auth_config.py):

  from auth101.adapters import SQLAlchemyAdapter
  database = SQLAlchemyAdapter("sqlite:///auth.db")
  user_field_mapping = None   # default column names

  # Or custom column names (migrate still creates/updates the table):
  # user_field_mapping = {"id": "userId", "password_hash": "passwordHash"}

Then: auth101 migrate --config myapp.auth_config
"""

import importlib
import sys
from typing import Optional


def _load_config(config_path: str):
    """Load database and optional user_field_mapping from a module path."""
    try:
        mod = importlib.import_module(config_path)
    except ModuleNotFoundError as e:
        sys.stderr.write(f"auth101: Config module not found: {config_path}\n")
        sys.stderr.write("Use a dotted path, e.g. myapp.auth_config\n")
        sys.exit(1)
    database = getattr(mod, "database", None)
    if database is None:
        # Allow config that only has auth (Auth101 instance)
        auth = getattr(mod, "auth", None)
        if auth is not None and hasattr(auth, "_adapter"):
            database = auth._adapter
            user_field_mapping = getattr(auth, "_user_field_mapping", None)
            return database, user_field_mapping
        sys.stderr.write(
            f"auth101: Config module '{config_path}' must define 'database' (DatabaseAdapter) or 'auth' (Auth101)\n"
        )
        sys.exit(1)
    user_field_mapping = getattr(mod, "user_field_mapping", None)
    return database, user_field_mapping


def _cmd_migrate(config_path: str, table_name: str = "users") -> None:
    """Create or update user table; uses user_field_mapping for column names."""
    from .adapters.base import normalize_field_mapping

    database, user_field_mapping = _load_config(config_path)
    mapping = normalize_field_mapping(user_field_mapping)

    if not database.supports_migrate():
        sys.stderr.write(
            f"auth101: Adapter {type(database).__name__} does not support migrate. "
            "Use your ORM's migration (e.g. manage.py migrate) or an SQL adapter.\n"
        )
        sys.exit(1)

    database.migrate_user_table(table_name=table_name, field_mapping=mapping)
    print(f"auth101: User table '{table_name}' ensured.")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(prog="auth101", description="Auth101 CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    migrate_parser = subparsers.add_parser("migrate", help="Create or update user table (uses config field mapping)")
    migrate_parser.add_argument(
        "--config",
        "-c",
        required=True,
        metavar="MODULE",
        help="Dotted path to config module that defines 'database' and optionally 'user_field_mapping'",
    )
    migrate_parser.add_argument(
        "--table",
        default="users",
        metavar="NAME",
        help="User table name (default: users)",
    )

    args = parser.parse_args()
    if args.command == "migrate":
        _cmd_migrate(args.config, table_name=args.table)


def run_cli() -> None:
    """Entry point for console_scripts."""
    main()


if __name__ == "__main__":
    main()
