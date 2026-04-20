from __future__ import annotations

from typing import Any, AsyncIterator

import httpx

from app.config import get_config


async def call_chat_completion(
    messages: list[dict[str, Any]],
    model: str | None = None,
    stream: bool = False,
    **kwargs: Any,
) -> dict[str, Any] | AsyncIterator[bytes]:
    """调用上游 OpenAI 兼容 chat/completions 接口。"""
    cfg = get_config()
    url = f"{cfg.upstream.base_url.rstrip('/')}/chat/completions"
    model = model or cfg.upstream.default_model

    body: dict[str, Any] = {"model": model, "messages": messages, "stream": stream}
    body.update(kwargs)

    headers = {"Content-Type": "application/json"}
    if cfg.upstream.api_key:
        headers["Authorization"] = f"Bearer {cfg.upstream.api_key}"

    if stream:
        return _stream_response(url, headers, body)
    else:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(url, json=body, headers=headers)
            resp.raise_for_status()
            return resp.json()


async def _stream_response(
    url: str, headers: dict, body: dict
) -> AsyncIterator[bytes]:
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", url, json=body, headers=headers) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    yield (line + "\n").encode()


async def call_summarizer(messages: list[dict[str, Any]]) -> str:
    """调用小模型进行摘要/记忆提取。"""
    cfg = get_config()
    url = f"{cfg.summarizer.base_url.rstrip('/')}/chat/completions"

    headers = {"Content-Type": "application/json"}
    if cfg.summarizer.api_key:
        headers["Authorization"] = f"Bearer {cfg.summarizer.api_key}"

    body = {"model": cfg.summarizer.model, "messages": messages, "temperature": 0.2}

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, json=body, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def list_upstream_models() -> list[dict[str, Any]]:
    """获取上游模型列表。"""
    cfg = get_config()
    url = f"{cfg.upstream.base_url.rstrip('/')}/models"
    headers = {}
    if cfg.upstream.api_key:
        headers["Authorization"] = f"Bearer {cfg.upstream.api_key}"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            return resp.json().get("data", [])
    except Exception:
        return [{"id": cfg.upstream.default_model, "object": "model"}]
