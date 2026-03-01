"""Plugin schema DSL. Optional schema for plugin tables."""

from __future__ import annotations

from typing import Any, Dict, Literal

# Field type: string, number, boolean, date
PluginFieldType = Literal["string", "number", "boolean", "date"]

# Optional references for foreign keys
ReferencesDef = Dict[str, Any]  # model, field, onDelete?

# Single field definition
FieldDef = Dict[str, Any]  # type, required?, unique?, references?

# Table definition: fields dict, optional model_name, optional disable_migration
TableDef = Dict[str, Any]

# Plugin schema: table_name -> TableDef
PluginSchemaDict = Dict[str, TableDef]


def normalize_plugin_schema(schema: Dict[str, Any]) -> PluginSchemaDict:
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
        normalized_fields: Dict[str, FieldDef] = {}
        for field_name, field_def in fields.items():
            if not isinstance(field_def, dict):
                raise TypeError(f"field {field_name!r} must be a dict")
            ft = field_def.get("type")
            if ft not in ("string", "number", "boolean", "date"):
                raise ValueError(
                    f"field {field_name!r} type must be one of string, number, boolean, date"
                )
            normalized_fields[field_name] = {
                "type": ft,
                "required": field_def.get("required", True),
                "unique": field_def.get("unique", False),
                **(
                    {"references": field_def["references"]}
                    if "references" in field_def
                    else {}
                ),
            }
        out[table_name] = {
            "fields": normalized_fields,
            "model_name": table_def.get("model_name"),
            "disable_migration": table_def.get("disable_migration", False),
        }
    return out


class PluginSchemaManager:
    def __init__(self):
        self.schemas: Dict[str, PluginSchemaDict] = {}
        
    def register_schema(self, plugin_id: str, schema: PluginSchemaDict):
        self.schemas[plugin_id] = normalize_plugin_schema(schema)