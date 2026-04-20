from __future__ import annotations

from app.config import get_config


def moderate_filter(text: str) -> tuple[str, bool, list[str]]:
    cfg = get_config()
    if not cfg.safety.enabled or not text:
        return text, False, []

    lowered = text.lower()
    hits: list[str] = []
    filtered = text

    for kw in cfg.safety.blocked_keywords:
        if kw.lower() in lowered:
            hits.append(kw)
            filtered = filtered.replace(kw, "[REDACTED]")
            filtered = filtered.replace(kw.upper(), "[REDACTED]")

    if hits and cfg.safety.mode == "moderate":
        filtered += "\n\n[部分敏感信息已隐藏]"

    return filtered, bool(hits), hits
