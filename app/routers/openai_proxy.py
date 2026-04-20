from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

from app.auth import verify_api_key
from app.config import get_config
from app.db import get_db
from app.models import ChatCompletionRequest
from app.services.llm import list_upstream_models
from app.services.logging_utils import redact_obj
from app.services.memory import extract_and_store_memories
from app.services.orchestrator import run_chat
from app.services.rag import retrieve_relevant_memories, format_memories_for_prompt
from app.services.safety import moderate_filter

router = APIRouter()
logger = logging.getLogger(__name__)


def _build_request_kwargs(request: ChatCompletionRequest) -> dict[str, Any]:
    kwargs: dict[str, Any] = {}
    for field in (
        "temperature",
        "top_p",
        "max_tokens",
        "stop",
        "presence_penalty",
        "frequency_penalty",
    ):
        val = getattr(request, field, None)
        if val is not None:
            kwargs[field] = val

    if request.model_extra:
        kwargs.update(request.model_extra)
    return kwargs


async def _inject_rag(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cfg = get_config()
    if not cfg.rag.enabled:
        return messages

    last_user_msg = ""
    for m in reversed(messages):
        if m.get("role") == "user" and m.get("content"):
            last_user_msg = str(m["content"])
            break

    if not last_user_msg:
        return messages

    try:
        memories = await retrieve_relevant_memories(last_user_msg)
        memory_text = format_memories_for_prompt(memories)
        if memory_text:
            return [{"role": "system", "content": memory_text}, *messages]
    except Exception as exc:
        logger.warning("rag injection failed: %s", exc)
    return messages


@router.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    _key: str = Depends(verify_api_key),
):
    user_tag = request.user or "anonymous"
    conv_id = f"{user_tag}-{uuid.uuid4()}"

    messages = [m.model_dump(exclude_none=True) for m in request.messages]
    messages = await _inject_rag(messages)

    kwargs = _build_request_kwargs(request)
    logger.info(
        "chat request user=%s model=%s stream=%s payload=%s",
        user_tag,
        request.model,
        request.stream,
        redact_obj({"messages_count": len(messages), "kwargs": kwargs}),
    )

    try:
        orchestration = await run_chat(
            messages=messages,
            requested_model=request.model,
            stream=request.stream,
            **kwargs,
        )
    except Exception as exc:
        logger.exception("chat orchestration failed user=%s: %s", user_tag, exc)
        return JSONResponse(
            status_code=502,
            content={
                "error": {
                    "message": "Upstream model request failed. Check model provider credentials and configuration.",
                    "type": "upstream_error",
                }
            },
        )

    logger.info(
        "chat orchestration user=%s used_agents=%s upgraded=%s reason=%s",
        user_tag,
        orchestration["used_agents"],
        orchestration["upgraded"],
        orchestration["upgrade_reason"],
    )

    if request.stream:
        return EventSourceResponse(
            _stream_and_save(conv_id, orchestration["model"], orchestration["messages"], orchestration["response"]),
            media_type="text/event-stream",
        )

    result = orchestration["response"]
    final_msg = result["choices"][0]["message"]
    filtered, blocked, hits = moderate_filter(final_msg.get("content", ""))
    if blocked:
        final_msg["content"] = filtered
        logger.info("safety filtered user=%s hits=%s", user_tag, hits)

    full_messages = orchestration["messages"] + [final_msg]
    asyncio.create_task(_save_and_extract(conv_id, orchestration["model"], full_messages))
    return JSONResponse(content=result)


async def _stream_and_save(conv_id: str, model: str, messages: list[dict], stream_gen: Any):
    collected_content = ""

    async for chunk in stream_gen:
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

    if collected_content:
        filtered, blocked, _ = moderate_filter(collected_content)
        content = filtered if blocked else collected_content
        full_messages = messages + [{"role": "assistant", "content": content}]
        asyncio.create_task(_save_and_extract(conv_id, model, full_messages))


async def _save_and_extract(conv_id: str, model: str, messages: list[dict]):
    try:
        db = await get_db()
        now = datetime.now(timezone.utc).isoformat()

        title = ""
        for m in messages:
            if m.get("role") == "user" and m.get("content"):
                title = str(m["content"])[:100]
                break

        await db.execute(
            "INSERT INTO conversations (id, title, model, messages, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (conv_id, title, model, json.dumps(messages, ensure_ascii=False), now, now),
        )
        await db.commit()
    except Exception as exc:
        logger.warning("save conversation failed: %s", exc)

    try:
        await extract_and_store_memories(conv_id, messages)
    except Exception as exc:
        logger.warning("extract memories failed: %s", exc)


@router.get("/v1/models")
async def models(_key: str = Depends(verify_api_key)):
    data = await list_upstream_models()
    return {"object": "list", "data": data}
