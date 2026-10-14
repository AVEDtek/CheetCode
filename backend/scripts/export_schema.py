"""Write the protocol as JSON Schema; the frontend generates its message types from it.

    python scripts/export_schema.py ../frontend/src/protocol/schema.json

CI regenerates the file and fails if the committed copy is out of date.
"""
import json
import sys
from pathlib import Path

from pydantic import TypeAdapter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cheetcode import protocol as p

REF_TEMPLATE = "#/$defs/{model}"


def _union(name: str, schema: dict, defs: dict) -> dict:
    for key, value in schema.pop("$defs", {}).items():
        if key in defs and defs[key] != value:
            raise ValueError(f"conflicting definitions for {key}")
        defs[key] = value
    variants = schema.get("oneOf") or schema["anyOf"]
    return {"title": name, "oneOf": variants}


def build_schema() -> dict:
    defs: dict = {}
    client = TypeAdapter(p.InboundMessage).json_schema(
        by_alias=True, mode="validation", ref_template=REF_TEMPLATE)
    server = TypeAdapter(p.OutboundMessage).json_schema(
        by_alias=True, mode="serialization", ref_template=REF_TEMPLATE)
    defs["ClientMessage"] = _union("ClientMessage", client, defs)
    defs["ServerMessage"] = _union("ServerMessage", server, defs)

    for definition in defs.values():
        props = definition.get("properties", {})
        # Property titles ("Playerlist") would become needless TypeScript aliases.
        for prop in props.values():
            prop.pop("title", None)
        # Outbound models default `type`, so Pydantic marks it optional; it is always sent.
        if "const" in props.get("type", {}):
            required = definition.setdefault("required", [])
            if "type" not in required:
                required.insert(0, "type")

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Protocol",
        "description": "Generated from backend/cheetcode/protocol.py. Do not edit.",
        "type": "object",
        "properties": {
            "client": {"$ref": "#/$defs/ClientMessage"},
            "server": {"$ref": "#/$defs/ServerMessage"},
        },
        "required": ["client", "server"],
        "additionalProperties": False,
        "$defs": dict(sorted(defs.items())),
    }


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    Path(sys.argv[1]).write_text(json.dumps(build_schema(), indent=2) + "\n")


if __name__ == "__main__":
    main()
