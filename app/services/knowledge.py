from __future__ import annotations

import asyncio
from pathlib import Path

from app.db import get_db
from app.services.embedding import embed_texts
from app import vector_store

_process_semaphore = asyncio.Semaphore(1)

EMBED_BATCH_SIZE = 20


def extract_text(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix in (".txt", ".md"):
        return file_path.read_text(encoding="utf-8")
    if suffix == ".pdf":
        import pymupdf
        text_parts = []
        with pymupdf.open(str(file_path)) as doc:
            for page in doc:
                text_parts.append(page.get_text())
        return "\n".join(text_parts)
    raise ValueError(f"Unsupported file type: {suffix}")


def _estimate_tokens(text: str) -> int:
    return max(len(text) // 2, 1)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if not paragraphs:
        return []

    chunks: list[str] = []
    current_parts: list[str] = []
    current_tokens = 0

    for para in paragraphs:
        para_tokens = _estimate_tokens(para)
        if current_tokens + para_tokens > chunk_size and current_parts:
            chunks.append("\n\n".join(current_parts))
            # overlap: keep tail parts
            overlap_parts: list[str] = []
            overlap_tokens = 0
            for p in reversed(current_parts):
                t = _estimate_tokens(p)
                if overlap_tokens + t > overlap:
                    break
                overlap_parts.insert(0, p)
                overlap_tokens += t
            current_parts = overlap_parts
            current_tokens = overlap_tokens
        current_parts.append(para)
        current_tokens += para_tokens

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return [c for c in chunks if c.strip()]


async def process_document(doc_id: str, file_path: Path) -> None:
    async with _process_semaphore:
        db = await get_db()
        try:
            await db.execute(
                "UPDATE documents SET status = 'processing' WHERE id = ?", (doc_id,)
            )
            await db.commit()

            text = extract_text(file_path)
            chunks = chunk_text(text)
            if not chunks:
                await db.execute(
                    "UPDATE documents SET status = 'done', chunk_count = 0 WHERE id = ?",
                    (doc_id,),
                )
                await db.commit()
                return

            # batch embedding
            all_embeddings: list[list[float]] = []
            for i in range(0, len(chunks), EMBED_BATCH_SIZE):
                batch = chunks[i : i + EMBED_BATCH_SIZE]
                embs = await embed_texts(batch)
                all_embeddings.extend(embs)

            vector_store.add_knowledge_chunks(doc_id, chunks, all_embeddings)

            await db.execute(
                "UPDATE documents SET status = 'done', chunk_count = ? WHERE id = ?",
                (len(chunks), doc_id),
            )
            await db.commit()
        except Exception as e:
            await db.execute(
                "UPDATE documents SET status = 'error', error = ? WHERE id = ?",
                (str(e)[:500], doc_id),
            )
            await db.commit()
