# 知识库功能实现计划

## Context

当前 RAG Proxy 只支持从对话中自动提取记忆和手动添加记忆作为 AI 的参考上下文。用户希望能直接上传文件（PDF、TXT、Markdown）作为知识库，让 AI 在回答时参考这些文档内容。

## 实现概览

- 后端：文件上传 → 文本提取 → 分块 → 向量化 → 存入独立的 ChromaDB collection
- 前端：新增"知识库"页面，支持上传、查看、删除文档
- RAG 管道：检索时同时查询 memories 和 knowledge 两个 collection，合并后重排序

## 修改文件清单

### 后端修改

1. **`app/config.py`** — DataConfig 增加 `uploads_path: str = "./data/uploads"`

2. **`app/db.py`** — _SCHEMA 增加 documents 表：
   ```sql
   CREATE TABLE IF NOT EXISTS documents (
       id TEXT PRIMARY KEY,
       filename TEXT NOT NULL,
       file_size INTEGER NOT NULL DEFAULT 0,
       chunk_count INTEGER NOT NULL DEFAULT 0,
       status TEXT NOT NULL DEFAULT 'pending',
       error TEXT,
       created_at TEXT NOT NULL
   );
   ```

3. **`app/vector_store.py`** — 新增 knowledge collection 相关函数：
   - `get_knowledge_collection()` — 独立 collection "knowledge"
   - `add_knowledge_chunks(doc_id, chunks, embeddings, metadatas)` — 批量写入
   - `query_knowledge(embedding, top_k)` — 查询，返回格式同 query_memories
   - `delete_knowledge_by_doc(doc_id)` — 通过 metadata 中的 doc_id 删除某文档所有 chunk

4. **`app/services/knowledge.py`**（新建）— 文档处理核心：
   - `extract_text(file_path)` — 按后缀分发：.txt/.md 直接读取，.pdf 用 pymupdf
   - `chunk_text(text, chunk_size=500, overlap=50)` — 按段落贪心分块
   - `process_document(doc_id, file_path)` — 异步编排：提取 → 分块 → 批量 embedding → 存入 ChromaDB，更新 SQLite 状态

5. **`app/routers/knowledge.py`**（新建）— API 端点 `/api/admin/knowledge/`：
   - `POST /upload` — 接收 multipart/form-data，保存文件，异步启动处理
   - `GET /documents` — 文档列表（limit/offset）
   - `GET /documents/{doc_id}` — 单个文档详情
   - `DELETE /documents/{doc_id}` — 删除文档（SQLite + 文件 + ChromaDB）
   - `DELETE /documents/all` — 清空所有

6. **`app/main.py`** — 注册 knowledge router，启动时创建 uploads 目录

7. **`app/services/rag.py`** — `retrieve_relevant_memories` 中同时查询 knowledge collection，合并候选列表后统一重排序

8. **`app/routers/admin.py`** — stats 端点增加 documents 和 knowledge_vectors 计数

### 前端修改

9. **`web/src/api.ts`** — 新增：
   - `uploadDocument(file)` — FormData 上传（不走 JSON request helper）
   - `getDocuments(limit, offset)` / `deleteDocument(id)` / `clearAllDocuments()`

10. **`web/src/pages/Knowledge.tsx`**（新建）— 知识库页面：
    - 文件上传区域（input[type=file] accept=".txt,.md,.pdf"）
    - 文档列表：文件名、大小、chunk 数、状态 badge、删除按钮
    - 处理中状态自动轮询刷新

11. **`web/src/App.tsx`** — 添加 /knowledge 路由和侧边栏"知识库"导航

12. **`web/src/pages/Settings.tsx`** — stats 区域增加文档数和知识向量数

### 依赖

13. **`pyproject.toml`** — 添加 `"pymupdf>=1.24"` 用于 PDF 文本提取

## 实现顺序

1. config.py + db.py + vector_store.py（基础层）
2. services/knowledge.py（处理逻辑）
3. routers/knowledge.py + main.py（API 层）
4. services/rag.py + routers/admin.py（集成）
5. pyproject.toml（依赖）
6. api.ts + Knowledge.tsx + App.tsx + Settings.tsx（前端）

## 验证方式

1. 启动后端，上传一个 .txt 文件，确认返回 pending 状态
2. 轮询文档列表，确认状态变为 done，chunk_count > 0
3. 在聊天中提问文档相关内容，确认 AI 回答引用了文档知识
4. 删除文档，确认 ChromaDB 中对应 chunk 被清除
5. 前端页面功能完整：上传、列表、状态显示、删除
