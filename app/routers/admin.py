from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth import verify_api_key
from app.db import get_db
from app.services.memory import add_manual_memory
from app import vector_store

router = APIRouter(prefix="/api/admin", dependencies=[Depends(verify_api_key)])


# ---- 聊天记录 ----

@router.get("/conversations")
async def list_conversations(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    search: str = Query("", description="搜索标题"),
):
    db = await get_db()
    if search:
        rows = await db.execute_fetchall(
            "SELECT id, title, model, created_at, updated_at FROM conversations WHERE title LIKE ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (f"%{search}%", limit, offset),
        )
    else:
        rows = await db.execute_fetchall(
            "SELECT id, title, model, created_at, updated_at FROM conversations ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
    return {"items": [dict(r) for r in rows]}


@router.get("/conversations/{conv_id}")
async def get_conversation(conv_id: str):
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM conversations WHERE id = ?", (conv_id,)
    )
    if not rows:
        raise HTTPException(404, "Conversation not found")
    row = dict(rows[0])
    row["messages"] = json.loads(row["messages"])
    return row


@router.delete("/conversations/{conv_id}")
async def delete_conversation(conv_id: str):
    db = await get_db()
    await db.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
    await db.commit()
    return {"ok": True}


# ---- 记忆管理 ----

@router.get("/memories")
async def list_memories(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    search: str = Query("", description="搜索内容"),
):
    db = await get_db()
    if search:
        rows = await db.execute_fetchall(
            "SELECT * FROM memories WHERE content LIKE ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (f"%{search}%", limit, offset),
        )
    else:
        rows = await db.execute_fetchall(
            "SELECT * FROM memories ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
    return {"items": [dict(r) for r in rows]}


class AddMemoryRequest(BaseModel):
    content: str
    category: str = "manual"


@router.post("/memories")
async def create_memory(req: AddMemoryRequest):
    mid = await add_manual_memory(req.content, req.category)
    return {"id": mid, "ok": True}


@router.delete("/memories/{memory_id}")
async def delete_memory(memory_id: str):
    db = await get_db()
    await db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    await db.commit()
    try:
        vector_store.delete_memory(memory_id)
    except Exception:
        pass
    return {"ok": True}


# ---- 配置 (只读展示，不暴露 API Key) ----

@router.get("/config")
async def get_config_info():
    from app.config import get_config
    cfg = get_config()
    return {
        "upstream_base_url": cfg.upstream.base_url,
        "upstream_model": cfg.upstream.default_model,
        "summarizer_model": cfg.summarizer.model,
        "embedding_model": cfg.embedding.model,
        "reranker_provider": cfg.reranker.provider,
        "reranker_model": cfg.reranker.model,
        "rag_enabled": cfg.rag.enabled,
        "rag_vector_search_enabled": cfg.rag.vector_search_enabled,
        "rag_top_k": cfg.rag.top_k,
        "rag_top_n": cfg.rag.top_n,
        "auto_memory": cfg.rag.auto_memory,
    }


class UpdateRAGConfig(BaseModel):
    enabled: bool | None = None
    vector_search_enabled: bool | None = None
    top_k: int | None = None
    top_n: int | None = None
    auto_memory: bool | None = None


@router.put("/config/rag")
async def update_rag_config(req: UpdateRAGConfig):
    from app.config import get_config
    cfg = get_config()
    if req.enabled is not None:
        cfg.rag.enabled = req.enabled
    if req.vector_search_enabled is not None:
        cfg.rag.vector_search_enabled = req.vector_search_enabled
    if req.top_k is not None:
        cfg.rag.top_k = req.top_k
    if req.top_n is not None:
        cfg.rag.top_n = req.top_n
    if req.auto_memory is not None:
        cfg.rag.auto_memory = req.auto_memory
    return {"ok": True}


# ---- 统计 ----

@router.get("/stats")
async def stats():
    db = await get_db()
    conv_count = (await db.execute_fetchall("SELECT COUNT(*) as c FROM conversations"))[0]["c"]
    mem_count = (await db.execute_fetchall("SELECT COUNT(*) as c FROM memories"))[0]["c"]
    doc_count = (await db.execute_fetchall("SELECT COUNT(*) as c FROM documents"))[0]["c"]
    # Avoid direct vector count calls here. Certain Chroma data/layout mismatches
    # can crash the process at count() level. Keep stats endpoint resilient.
    vec_count = None
    knowledge_vec_count = None
    return {
        "conversations": conv_count,
        "memories_db": mem_count,
        "memories_vector": vec_count,
        "documents": doc_count,
        "knowledge_vectors": knowledge_vec_count,
    }


# ---- 一键清空 ----

@router.delete("/conversations/all")
async def clear_all_conversations():
    """清空所有聊天记录。"""
    db = await get_db()
    await db.execute("DELETE FROM conversations")
    await db.commit()
    return {"ok": True, "message": "所有聊天记录已清空"}


@router.delete("/memories/all")
async def clear_all_memories():
    """清空所有记忆（SQLite + ChromaDB）。"""
    db = await get_db()
    await db.execute("DELETE FROM memories")
    await db.commit()

    # 清空 ChromaDB
    try:
        col = vector_store.get_collection()
        col.delete(where={})  # 删除所有
    except Exception:
        pass

    return {"ok": True, "message": "所有记忆已清空"}
