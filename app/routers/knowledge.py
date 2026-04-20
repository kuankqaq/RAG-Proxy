from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from app.auth import verify_api_key
from app.config import get_config
from app.db import get_db
from app.services.knowledge import process_document
from app import vector_store

router = APIRouter(
    prefix="/api/admin/knowledge", dependencies=[Depends(verify_api_key)]
)

ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"不支持的文件类型: {suffix}，仅支持 .txt .md .pdf")

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(400, "文件大小超过 50MB 限制")

    doc_id = str(uuid.uuid4())
    cfg = get_config()
    uploads_dir = Path(cfg.data.uploads_path)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    file_path = uploads_dir / f"{doc_id}_{file.filename}"
    file_path.write_bytes(content)

    now = datetime.now(timezone.utc).isoformat()
    db = await get_db()
    await db.execute(
        "INSERT INTO documents (id, filename, file_size, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
        (doc_id, file.filename, len(content), now),
    )
    await db.commit()

    asyncio.create_task(process_document(doc_id, file_path))

    return {"id": doc_id, "filename": file.filename, "status": "pending"}


@router.get("/documents")
async def list_documents(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM documents ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (limit, offset),
    )
    return {"items": [dict(r) for r in rows]}


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str):
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM documents WHERE id = ?", (doc_id,)
    )
    if not rows:
        raise HTTPException(404, "Document not found")
    return dict(rows[0])


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM documents WHERE id = ?", (doc_id,)
    )
    if not rows:
        raise HTTPException(404, "Document not found")

    await db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    await db.commit()

    # 删除文件
    cfg = get_config()
    uploads_dir = Path(cfg.data.uploads_path)
    for f in uploads_dir.glob(f"{doc_id}_*"):
        f.unlink(missing_ok=True)

    # 删除向量
    try:
        vector_store.delete_knowledge_by_doc(doc_id)
    except Exception:
        pass

    return {"ok": True}


@router.delete("/documents/all")
async def clear_all_documents():
    db = await get_db()
    await db.execute("DELETE FROM documents")
    await db.commit()

    # 清空上传文件
    cfg = get_config()
    uploads_dir = Path(cfg.data.uploads_path)
    if uploads_dir.exists():
        for f in uploads_dir.iterdir():
            f.unlink(missing_ok=True)

    # 清空知识向量
    try:
        col = vector_store.get_knowledge_collection()
        if col.count() > 0:
            all_ids = col.get(include=[])["ids"]
            if all_ids:
                col.delete(ids=all_ids)
    except Exception:
        pass

    return {"ok": True, "message": "所有知识库文档已清空"}
