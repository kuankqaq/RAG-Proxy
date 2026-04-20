from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

from app.auth import verify_api_key
from app.config import get_config
from app.db import get_db
from app.models import ChatCompletionRequest
from app.services.llm import call_chat_completion, list_upstream_models
from app.services.memory import extract_and_store_memories
from app.services.rag import retrieve_relevant_memories, format_memories_for_prompt

router = APIRouter()


@router.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    _key: str = Depends(verify_api_key),
):
    cfg = get_config()
    messages = [m.model_dump(exclude_none=True) for m in request.messages]

    # RAG: 检索相关记忆并注入
    last_user_msg = ""
    for m in reversed(messages):
        if m["role"] == "user" and m.get("content"):
            last_user_msg = m["content"]
            break

    if last_user_msg and cfg.rag.enabled:
        try:
            memories = await retrieve_relevant_memories(last_user_msg)
            memory_text = format_memories_for_prompt(memories)
            if memory_text:
                messages.insert(0, {"role": "system", "content": memory_text})
        except Exception:
            pass  # RAG 失败不阻塞主流程

    # 构建上游请求参数
    kwargs: dict[str, Any] = {}
    for field in ("temperature", "top_p", "max_tokens", "stop", "presence_penalty", "frequency_penalty"):
        val = getattr(request, field, None)
        if val is not None:
            kwargs[field] = val
    # 透传额外字段
    if request.model_extra:
        kwargs.update(request.model_extra)

    conv_id = str(uuid.uuid4())

    if request.stream:
        return EventSourceResponse(
            _stream_and_save(conv_id, request.model, messages, kwargs),
            media_type="text/event-stream",
        )
    else:
        result = await call_chat_completion(messages, model=request.model, stream=False, **kwargs)
        # 异步保存对话和提取记忆
        full_messages = messages + [result["choices"][0]["message"]]
        asyncio.create_task(_save_and_extract(conv_id, request.model, full_messages))
        return JSONResponse(content=result)


async def _stream_and_save(
    conv_id: str, model: str, messages: list[dict], kwargs: dict
):
    collected_content = ""
    gen = await call_chat_completion(messages, model=model, stream=True, **kwargs)
    async for chunk in gen:
        line = chunk.decode().strip()
        if line.startswith("data: "):
            data_str = line[6:]
            if data_str.strip() == "[DONE]":
                yield {"data": "[DONE]"}
                break
            try:
                data = json.loads(data_str)
                delta = data.get("choices", [{}])[0].get("delta", {})
                if "content" in delta and delta["content"]:
                    collected_content += delta["content"]
            except (json.JSONDecodeError, IndexError, KeyError):
                pass
            yield {"data": data_str}

    # streaming 结束后保存
    if collected_content:
        full_messages = messages + [{"role": "assistant", "content": collected_content}]
        asyncio.create_task(_save_and_extract(conv_id, model, full_messages))


async def _save_and_extract(conv_id: str, model: str, messages: list[dict]):
    """保存对话到 SQLite 并异步提取记忆。"""
    try:
        db = await get_db()
        now = datetime.now(timezone.utc).isoformat()
        # 用第一条用户消息作为标题
        title = ""
        for m in messages:
            if m.get("role") == "user" and m.get("content"):
                title = m["content"][:100]
                break

        await db.execute(
            "INSERT INTO conversations (id, title, model, messages, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (conv_id, title, model, json.dumps(messages, ensure_ascii=False), now, now),
        )
        await db.commit()
    except Exception:
        pass

    # 提取记忆 - 只在满足条件时触发
    try:
        await extract_and_store_memories(conv_id, messages)
    except Exception:
        pass


@router.get("/v1/models")
async def models(_key: str = Depends(verify_api_key)):
    data = await list_upstream_models()
    return {"object": "list", "data": data}
