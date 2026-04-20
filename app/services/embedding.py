from __future__ import annotations

from typing import Any

import httpx

from app.config import get_config


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """调用云端 embedding API 获取向量。"""
    cfg = get_config()
    url = f"{cfg.embedding.base_url.rstrip('/')}/embeddings"

    headers = {"Content-Type": "application/json"}
    if cfg.embedding.api_key:
        headers["Authorization"] = f"Bearer {cfg.embedding.api_key}"

    body: dict[str, Any] = {"model": cfg.embedding.model, "input": texts}
    if cfg.embedding.dimensions:
        body["dimensions"] = cfg.embedding.dimensions

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=body, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    # OpenAI 格式: data[].embedding
    sorted_data = sorted(data["data"], key=lambda x: x["index"])
    return [item["embedding"] for item in sorted_data]


async def embed_text(text: str) -> list[float]:
    """嵌入单条文本。"""
    result = await embed_texts([text])
    return result[0]
