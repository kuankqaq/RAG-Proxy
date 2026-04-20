from __future__ import annotations

from app.config import get_config
from app.services.embedding import embed_text
from app.services.reranker import rerank
from app import vector_store


async def retrieve_relevant_memories(query: str) -> list[dict]:
    """RAG 检索管道：embedding → ChromaDB 检索(memories + knowledge) → reranker 重排序。"""
    cfg = get_config()
    if not cfg.rag.enabled:
        return []
    if not cfg.rag.vector_search_enabled:
        return []

    # 1. 向量化查询
    query_emb = await embed_text(query)

    # 2. ChromaDB 检索 memories top_k
    candidates = vector_store.query_memories(query_emb, top_k=cfg.rag.top_k)

    # 3. ChromaDB 检索 knowledge top_k
    knowledge_candidates = vector_store.query_knowledge(query_emb, top_k=cfg.rag.top_k)
    candidates.extend(knowledge_candidates)

    if not candidates:
        return []

    documents = [c["document"] for c in candidates]

    # 3. 重排序
    if cfg.reranker.api_key:
        try:
            reranked = await rerank(query, documents, top_n=cfg.rag.top_n)
            return [
                {"content": r["document"], "score": r["relevance_score"]}
                for r in reranked
            ]
        except Exception:
            pass

    # reranker 不可用时直接截断
    return [{"content": d, "score": None} for d in documents[: cfg.rag.top_n]]


def format_memories_for_prompt(memories: list[dict]) -> str:
    """将检索到的记忆格式化为注入 prompt 的文本。"""
    if not memories:
        return ""
    lines = [m["content"] for m in memories]
    cfg = get_config()
    return cfg.rag.system_prompt_template.format(memories="\n".join(lines))
