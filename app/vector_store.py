from __future__ import annotations

from pathlib import Path

import chromadb

from app.config import get_config

_client: chromadb.ClientAPI | None = None
_collection: chromadb.Collection | None = None
_knowledge_collection: chromadb.Collection | None = None

COLLECTION_NAME = "memories"
KNOWLEDGE_COLLECTION_NAME = "knowledge"


def get_chroma_client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        cfg = get_config()
        chroma_path = Path(cfg.data.chroma_path)
        chroma_path.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(chroma_path))
    return _client


def get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = get_chroma_client()
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def add_memory(
    memory_id: str,
    text: str,
    embedding: list[float],
    metadata: dict | None = None,
) -> None:
    col = get_collection()
    col.upsert(
        ids=[memory_id],
        embeddings=[embedding],
        documents=[text],
        metadatas=[metadata or {}],
    )


def query_memories(
    embedding: list[float],
    top_k: int = 20,
) -> list[dict]:
    col = get_collection()
    if col.count() == 0:
        return []
    actual_k = min(top_k, col.count())
    results = col.query(query_embeddings=[embedding], n_results=actual_k)
    items = []
    for i in range(len(results["ids"][0])):
        items.append({
            "id": results["ids"][0][i],
            "document": results["documents"][0][i],
            "distance": results["distances"][0][i] if results.get("distances") else None,
            "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
        })
    return items


def delete_memory(memory_id: str) -> None:
    col = get_collection()
    col.delete(ids=[memory_id])


def get_all_memories(limit: int = 100, offset: int = 0) -> list[dict]:
    col = get_collection()
    count = col.count()
    if count == 0:
        return []
    results = col.get(limit=limit, offset=offset, include=["documents", "metadatas"])
    items = []
    for i in range(len(results["ids"])):
        items.append({
            "id": results["ids"][i],
            "document": results["documents"][i],
            "metadata": results["metadatas"][i] if results.get("metadatas") else {},
        })
    return items


# ---- Knowledge collection ----

def get_knowledge_collection() -> chromadb.Collection:
    global _knowledge_collection
    if _knowledge_collection is None:
        client = get_chroma_client()
        _knowledge_collection = client.get_or_create_collection(
            name=KNOWLEDGE_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _knowledge_collection


def add_knowledge_chunks(
    doc_id: str,
    chunks: list[str],
    embeddings: list[list[float]],
    metadatas: list[dict] | None = None,
) -> None:
    col = get_knowledge_collection()
    ids = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]
    metas = metadatas or [{"doc_id": doc_id} for _ in chunks]
    for m in metas:
        m["doc_id"] = doc_id
    col.upsert(ids=ids, embeddings=embeddings, documents=chunks, metadatas=metas)


def query_knowledge(
    embedding: list[float],
    top_k: int = 20,
) -> list[dict]:
    col = get_knowledge_collection()
    if col.count() == 0:
        return []
    actual_k = min(top_k, col.count())
    results = col.query(query_embeddings=[embedding], n_results=actual_k)
    items = []
    for i in range(len(results["ids"][0])):
        items.append({
            "id": results["ids"][0][i],
            "document": results["documents"][0][i],
            "distance": results["distances"][0][i] if results.get("distances") else None,
            "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
        })
    return items


def delete_knowledge_by_doc(doc_id: str) -> None:
    col = get_knowledge_collection()
    results = col.get(where={"doc_id": doc_id}, include=[])
    if results["ids"]:
        col.delete(ids=results["ids"])
