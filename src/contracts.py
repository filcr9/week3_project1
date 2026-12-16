from __future__ import annotations

from datetime import datetime
from typing import Any

INPUT_REQUIRED = ("email_id", "received_at", "sender_email", "subject", "body")
LLM_FIELDS = ("destination", "travel_dates_text", "travellers_text", "budget_text", "trip_type", "special_requests", "summary")
TRIP_TYPES = {"beach", "city", "adventure", "business", "family", "other"}

class ContractError(ValueError):
    pass

def validate_input(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError("input must be a JSON object")
    for key in INPUT_REQUIRED:
        if key not in value:
            raise ContractError(f"missing required input field: {key}")
        if not isinstance(value[key], str):
            raise ContractError(f"invalid input type for {key}: expected string")
        if key not in {"subject", "body"} and not value[key].strip():
            raise ContractError(f"required input field is empty: {key}")
    try:
        dt = datetime.fromisoformat(value["received_at"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise ContractError("received_at must be ISO-8601 datetime") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ContractError("received_at must include a timezone")
    for key in ("sender_name", "thread_id"):
        if key in value and value[key] is not None and not isinstance(value[key], str):
            raise ContractError(f"invalid input type for optional field {key}")
    return value

def validate_extraction(value: Any) -> dict[str, str]:
    if isinstance(value, str):
        import json
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ContractError("LLM response is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ContractError("LLM response must be a JSON object")
    if set(value) != set(LLM_FIELDS):
        missing = sorted(set(LLM_FIELDS) - set(value))
        extra = sorted(set(value) - set(LLM_FIELDS))
        if missing:
            raise ContractError(f"LLM response missing required field: {missing[0]}")
        raise ContractError(f"LLM response has unexpected field: {extra[0]}")
    for field in LLM_FIELDS:
        if not isinstance(value[field], str) or not value[field].strip():
            raise ContractError(f"LLM field {field} must be a non-empty string")
    if value["trip_type"] not in TRIP_TYPES:
        raise ContractError("invalid trip_type")
    if len([s for s in value["summary"].split(".") if s.strip()]) > 2:
        raise ContractError("summary must be at most two sentences")
    return value
