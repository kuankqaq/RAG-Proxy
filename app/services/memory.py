from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from threading import Lock

from app.config import get_config
from app.services.llm import call_summarizer
from app.services.embedding import embed_text
from app.db import get_db
from app import vector_store

# 累积计数器：跟踪未总结的 token 数和轮数
_counter_lock = Lock()
_accumulated_tokens = 0
_accumulated_rounds = 0
TOKEN_THRESHOLD = 50000  # 5w token
ROUND_THRESHOLD = 20     # 20 轮对话

EXTRACT_PROMPT = """你是一个记忆提取助手。请从以下对话中提取值得长期记住的关键信息。

提取规则：
1. 提取用户的偏好、习惯、个人信息
2. 提取重要的事实、决定、结论
3. 提取技术方案、架构决策等专业信息
4. 忽略闲聊、问候等无实质内容
5. 每条记忆应该是独立的、自包含的

请以 JSON 数组格式返回，每个元素包含：
- "content": 记忆内容（一句话概括）
- "category": 分类（preference/fact/decision/technical/other）

如果没有值得记住的内容，返回空数组 []。

对话内容：
{conversation}"""


def _estimate_tokens(text: str) -> int:
    """粗略估算 token 数（中文约 1.5 字/token，英文约 4 字符/token）。"""
    return max(len(text) // 2, 1)


def _should_extract(messages: list[dict]) -> bool:
    """判断是否达到总结阈值，达到则重置计数器。"""
    global _accumulated_tokens, _accumulated_rounds

    # 计算本次对话的 token 和轮数
    total_text = "".join(m.get("content", "") or "" for m in messages)
    tokens = _estimate_tokens(total_text)
    rounds = sum(1 for m in messages if m.get("role") == "user")

    with _counter_lock:
        _accumulated_tokens += tokens
        _accumulated_rounds += rounds

        if _accumulated_tokens >= TOKEN_THRESHOLD or _accumulated_rounds >= ROUND_THRESHOLD:
            _accumulated_tokens = 0
            _accumulated_rounds = 0
            return True
    return False


async def extract_and_store_memories(
    conversation_id: str,
    messages: list[dict],
) -> list[str]:
    """从对话中提取记忆并存入向量库。返回新增记忆的 ID 列表。"""
    cfg = get_config()
    if not cfg.rag.auto_memory:
        return []

    # 判断是否达到阈值
    if not _should_extract(messages):
        return []

    # 格式化对话
    conv_text = "\n".join(
        f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages if m.get("content")
    )
    if not conv_text.strip():
        return []

    # 调用小模型提取
    prompt = EXTRACT_PROMPT.format(conversation=conv_text)
    result = await call_summarizer([{"role": "user", "content": prompt}])

    # 解析 JSON
    try:
        # 处理可能的 markdown 代码块包裹
        text = result.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0]
        entries = json.loads(text)
    except (json.JSONDecodeError, IndexError):
        return []

    if not isinstance(entries, list) or not entries:
        return []

    # 存入向量库和 SQLite
    db = await get_db()
    memory_ids = []
    now = datetime.now(timezone.utc).isoformat()

    for entry in entries:
        content = entry.get("content", "").strip()
        if not content:
            continue
        category = entry.get("category", "other")
        mid = str(uuid.uuid4())

        # 嵌入
        emb = await embed_text(content)

        # 存入 ChromaDB
        vector_store.add_memory(
            memory_id=mid,
            text=content,
            embedding=emb,
            metadata={"category": category, "source": conversation_id, "created_at": now},
        )

        # 存入 SQLite
        await db.execute(
            "INSERT INTO memories (id, content, category, source_conversation_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (mid, content, category, conversation_id, now),
        )
        memory_ids.append(mid)

    await db.commit()
    return memory_ids


async def add_manual_memory(content: str, category: str = "manual") -> str:
    """手动添加一条记忆。"""
    mid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    emb = await embed_text(content)
    vector_store.add_memory(
        memory_id=mid,
        text=content,
        embedding=emb,
        metadata={"category": category, "source": "manual", "created_at": now},
    )

    db = await get_db()
    await db.execute(
        "INSERT INTO memories (id, content, category, source_conversation_id, created_at) VALUES (?, ?, ?, ?, ?)",
        (mid, content, category, None, now),
    )
    await db.commit()
    return mid
