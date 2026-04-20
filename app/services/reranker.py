from __future__ import annotations

import httpx

from app.config import get_config


async def rerank(query: str, documents: list[str], top_n: int | None = None) -> list[dict]:
    """调用云端 reranker API 对文档重排序。

    返回: [{"index": int, "relevance_score": float, "document": str}, ...]
    """
    cfg = get_config()
    top_n = top_n or cfg.rag.top_n

    if cfg.reranker.provider == "cohere":
        return await _rerank_cohere(query, documents, top_n)
    elif cfg.reranker.provider in ("jina", "siliconflow"):
        return await _rerank_jina(query, documents, top_n)
    else:
        # 无 reranker，按原始顺序截断
        return [
            {"index": i, "relevance_score": 1.0, "document": d}
            for i, d in enumerate(documents[:top_n])
        ]


async def _rerank_cohere(query: str, documents: list[str], top_n: int) -> list[dict]:
    cfg = get_config()
    url = f"{cfg.reranker.base_url.rstrip('/')}/rerank"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg.reranker.api_key}",
    }
    body = {
        "model": cfg.reranker.model,
        "query": query,
        "documents": documents,
        "top_n": top_n,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=body, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    results = []
    for r in data.get("results", []):
        idx = r["index"]
        results.append({
            "index": idx,
            "relevance_score": r["relevance_score"],
            "document": documents[idx],
        })
    return results


async def _rerank_jina(query: str, documents: list[str], top_n: int) -> list[dict]:
    cfg = get_config()
    url = f"{cfg.reranker.base_url.rstrip('/')}/rerank"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg.reranker.api_key}",
    }
    body = {
        "model": cfg.reranker.model,
        "query": query,
        "documents": documents,
        "top_n": top_n,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=body, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    results = []
    for r in data.get("results", []):
        idx = r["index"]
        results.append({
            "index": idx,
            "relevance_score": r["relevance_score"],
            "document": documents[idx] if "document" not in r else r["document"]["text"],
        })
    return results
