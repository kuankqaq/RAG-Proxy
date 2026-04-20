from __future__ import annotations

from typing import Any

SENSITIVE_KEYS = {"authorization", "api_key", "access_token", "password", "token"}


def redact_value(value: str) -> str:
    if not value:
        return value
    if len(value) <= 8:
        return "***"
    return value[:3] + "***" + value[-3:]


def redact_obj(data: Any) -> Any:
    if isinstance(data, dict):
        out: dict[str, Any] = {}
        for k, v in data.items():
            if k.lower() in SENSITIVE_KEYS:
                out[k] = "***"
            else:
                out[k] = redact_obj(v)
        return out
    if isinstance(data, list):
        return [redact_obj(x) for x in data]
    if isinstance(data, str):
        low = data.lower()
        if "bearer " in low:
            return "***"
        return data
    return data
