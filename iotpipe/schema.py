"""Validation of messages against schemas/reading.schema.json (no external dependency)."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "reading.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text())


# The staging SQL buckets and de-duplicates on the raw text, so only one spelling of UTC is allowed.
TS_FORMAT = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def _is_number(v) -> bool:
    # v == v rejects NaN, which json.loads accepts and PostgreSQL JSONB refuses
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse(payload: bytes) -> tuple[object, list[str]]:
    """Decode and validate one message. Returns (obj, errors); errors is ['invalid_json'] for non-JSON."""
    try:
        obj = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        return None, ["invalid_json"]
    return obj, validate(obj)


def validate(obj) -> list[str]:
    """Return a list of error strings (empty list = valid)."""
    if not isinstance(obj, dict):
        return ["payload is not a JSON object"]
    errors: list[str] = []
    props = SCHEMA["properties"]
    for name in SCHEMA["required"]:
        if name not in obj:
            errors.append(f"missing required field '{name}'")
    for name, value in obj.items():
        spec = props.get(name)
        if spec is None:
            if SCHEMA.get("additionalProperties") is False:
                errors.append(f"unexpected field '{name}'")
            continue
        if spec["type"] == "string":
            if not isinstance(value, str):
                errors.append(f"'{name}' must be a string")
                continue
            if len(value) < spec.get("minLength", 0) or len(value) > spec.get("maxLength", 10**9):
                errors.append(f"'{name}' has invalid length")
        elif spec["type"] == "number":
            if not _is_number(value):
                errors.append(f"'{name}' must be a number")
                continue
            if value < spec.get("minimum", float("-inf")) or value > spec.get("maximum", float("inf")):
                errors.append(f"'{name}' out of physical range ({value})")
    if isinstance(obj.get("ts"), str):
        try:
            if not TS_FORMAT.fullmatch(obj["ts"]):
                raise ValueError
            parse_ts(obj["ts"])
        except ValueError:
            errors.append("'ts' must be ISO-8601 UTC like 2026-01-01T10:00:00Z")
    return errors
