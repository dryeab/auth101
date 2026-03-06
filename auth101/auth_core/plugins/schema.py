"""Plugin schema DSL. Optional schema for plugin tables."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


# Field type: string, number, boolean, date
PluginFieldType = Literal["string", "number", "boolean", "date"]

_VALID_FIELD_TYPES = ("string", "number", "boolean", "date")


class FieldDef(TypedDict, total=False):
    """Definition of a single plugin table field."""

    type: PluginFieldType
    required: bool
    unique: bool
    references: dict[str, Any]  # model, field, onDelete?


class TableDef(TypedDict, total=False):
    """Definition of a single plugin table."""

    fields: dict[str, FieldDef]
    model_name: str | None
    disable_migration: bool


# Plugin schema: table_name -> TableDef
PluginSchemaDict = dict[str, TableDef]


def normalize_plugin_schema(schema: dict[str, Any]) -> PluginSchemaDict:
    """Validate and normalize a plugin schema dict. Returns a copy."""
    if not isinstance(schema, dict):
        raise TypeError("plugin schema must be a dict")
    out: PluginSchemaDict = {}
    for table_name, table_def in schema.items():
        if not isinstance(table_def, dict):
            raise TypeError(f"table definition for {table_name!r} must be a dict")
        fields = table_def.get("fields")
        if not isinstance(fields, dict):
            raise TypeError(f"table {table_name!r} must have a 'fields' dict")
        normalized_fields: dict[str, FieldDef] = {}
        for field_name, field_def in fields.items():
            if not isinstance(field_def, dict):
                raise TypeError(f"field {field_name!r} must be a dict")
            ft = field_def.get("type")
            if ft not in _VALID_FIELD_TYPES:
                raise ValueError(
                    f"field {field_name!r} type must be one of "
                    f"{', '.join(_VALID_FIELD_TYPES)}"
                )
            normalized: FieldDef = {
                "type": ft,
                "required": field_def.get("required", True),
                "unique": field_def.get("unique", False),
            }
            if "references" in field_def:
                normalized["references"] = field_def["references"]
            normalized_fields[field_name] = normalized
        out[table_name] = {
            "fields": normalized_fields,
            "model_name": table_def.get("model_name"),
            "disable_migration": table_def.get("disable_migration", False),
        }
    return out


class PluginSchemaManager:
    """Manages per-plugin table schemas, normalizing and registering them."""

    def __init__(self) -> None:
        self.schemas: dict[str, PluginSchemaDict] = {}

    def register_schema(self, plugin_id: str, schema: PluginSchemaDict) -> None:
        """Normalize and store the schema for the given plugin."""
        self.schemas[plugin_id] = normalize_plugin_schema(schema)