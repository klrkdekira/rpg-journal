"""JSON Schema export for the Intermediate Representation (IR)."""

import json
from typing import Any

from rpg_journal.ir.models import IR


def generate_ir_schema() -> dict[str, Any]:
    """Generate JSON Schema dict from Pydantic IR model."""
    schema = IR.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "RPGJournalIR"
    schema["description"] = "JSON Schema for rpg-journal Intermediate Representation (IR)"
    return schema


def dump_ir_schema_json() -> str:
    """Generate pretty-printed JSON Schema string."""
    schema_dict = generate_ir_schema()
    return json.dumps(schema_dict, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
