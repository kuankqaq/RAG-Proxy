from nonebot import on_message
from nonebot.adapters.onebot.v11 import Bot, MessageEvent, GroupMessageEvent, MessageSegment
from nonebot.rule import to_me
import httpx

import os

BASE_URL = os.getenv("RAG_PROXY_BASE_URL", "http://localhost:9191/v1")
API_KEY = os.getenv("RAG_PROXY_API_KEY", "")
MODEL = os.getenv("RAG_PROXY_MODEL", "Qwen/Qwen3-8B")

rag_chat = on_message(rule=to_me(), priority=99, block=True)


@rag_chat.handle()
async def handle(bot: Bot, event: MessageEvent):
    text = event.get_plaintext().strip()
    if not text or text.startswith("/"):
        return

    # 构建用户标识作为隔离 key
    user_id = event.get_user_id()

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": text}],
                "user": user_id,
            },
        )
        data = resp.json()

    content = data["choices"][0]["message"].get("content", "")
    # 去掉 Qwen3 的 thinking 标签
    if "</think>" in content:
        content = content.split("</think>")[-1]
    content = content.strip()

    if content:
        await rag_chat.finish(content)
