from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path

import chromadb
from chromadb.config import Settings

from app.config import get_config

_client: chromadb.ClientAPI | None = None
_collection: chromadb.Collection | None = None
_knowledge_collection: chromadb.Collection | None = None

COLLECTION_NAME = "memories"
KNOWLEDGE_COLLECTION_NAME = "knowledge"
HEALTHCHECK_TIMEOUT_SECONDS = 20
CHROMA_API_IMPL = "chromadb.api.segment.SegmentAPI"

logger = logging.getLogger(__name__)
_health_checked = False


def _build_chroma_settings() -> Settings:
    # Rust backend upsert is unstable on some Windows envs; force SegmentAPI for stability.
    return Settings(
        chroma_api_impl=CHROMA_API_IMPL,
        anonymized_telemetry=False,
        allow_reset=True,
    )


def _run_healthcheck(chroma_path: Path) -> bool:
    script = (
        "import chromadb\n"
        "from chromadb.config import Settings\n"
        f"p = {str(chroma_path)!r}\n"
        f"api_impl = {CHROMA_API_IMPL!r}\n"
        "settings = Settings(chroma_api_impl=api_impl, anonymized_telemetry=False, allow_reset=True)\n"
        "client = chromadb.PersistentClient(path=p, settings=settings)\n"
        "try:\n"
        "    client.delete_collection(name='healthcheck_probe')\n"
        "except Exception:\n"
        "    pass\n"
        "probe = client.get_or_create_collection(name='healthcheck_probe', metadata={'hnsw:space': 'cosine'})\n"
        "v = [0.0, 0.0, 1.0, 0.0]\n"
        "probe.upsert(ids=['probe'], embeddings=[v], documents=['probe'])\n"
        "probe.query(query_embeddings=[v], n_results=1)\n"
        "probe.delete(ids=['probe'])\n"
        "for name in ('memories', 'knowledge'):\n"
        "    col = client.get_or_create_collection(name=name, metadata={'hnsw:space': 'cosine'})\n"
        "    col.count()\n"
    )
    try:
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=HEALTHCHECK_TIMEOUT_SECONDS,
        )
    except Exception:
        return False
    return result.returncode == 0


def _quarantine_chroma_dir(chroma_path: Path) -> None:
    if not chroma_path.exists():
        return
    backup = chroma_path.with_name(f"{chroma_path.name}_broken_{int(time.time())}")
    shutil.move(str(chroma_path), str(backup))
    logger.warning("Detected broken Chroma data. Moved to backup: %s", backup)


def _ensure_chroma_healthy(chroma_path: Path) -> None:
    global _health_checked
    if _health_checked:
        return

    chroma_path.mkdir(parents=True, exist_ok=True)
    if not _run_healthcheck(chroma_path):
        _quarantine_chroma_dir(chroma_path)
        chroma_path.mkdir(parents=True, exist_ok=True)
        if not _run_healthcheck(chroma_path):
            raise RuntimeError("Chroma healthcheck failed after auto-recovery")
    _health_checked = True


def get_chroma_client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        cfg = get_config()
        chroma_path = Path(cfg.data.chroma_path)
        _ensure_chroma_healthy(chroma_path)
        _client = chromadb.PersistentClient(
            path=str(chroma_path),
            settings=_build_chroma_settings(),
        )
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
    try:
        results = col.query(query_embeddings=[embedding], n_results=max(1, top_k))
    except Exception:
        return []
    if not results.get("ids") or not results["ids"] or not results["ids"][0]:
        return []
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
    try:
        results = col.get(limit=limit, offset=offset, include=["documents", "metadatas"])
    except Exception:
        return []
    if not results.get("ids"):
        return []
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
    try:
        results = col.query(query_embeddings=[embedding], n_results=max(1, top_k))
    except Exception:
        return []
    if not results.get("ids") or not results["ids"] or not results["ids"][0]:
        return []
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
