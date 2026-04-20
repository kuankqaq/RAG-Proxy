# RAG 中间层实现方案

## Context

用户需要一个 LLM 中间层代理，对外暴露 OpenAI 兼容 API，内部接入上游 OpenAI 兼容 API，自动从聊天记录中提取记忆存入向量库，并在后续对话中通过 RAG 检索增强回答。同时提供 WebUI 管理聊天记录和知识库。

## 技术选型

- 后端: Python + FastAPI
- 向量库: ChromaDB (嵌入式)
- 数据库: SQLite (聊天记录/配置持久化)
- 上游 LLM: OpenAI 兼容云端 API (主模型 + 小模型)
- 嵌入: 云端 OpenAI 兼容 embedding API
- 重排序: 云端 reranker API (Cohere/Jina 等)
- 前端: React + Vite (独立 SPA，通过 FastAPI 静态托管)
- 鉴权: API Key

## 架构概览

```
Client (任何 OpenAI 兼容客户端)
    │
    ▼
┌─────────────────────────────────┐
│  FastAPI 中间层                  │
│  ├─ /v1/chat/completions (代理) │
│  ├─ /v1/models (模型列表)       │
│  ├─ /api/admin/* (管理接口)     │
│  └─ / (WebUI 静态文件)          │
│                                  │
│  核心流程:                       │
│  1. 收到请求 → RAG 检索相关记忆  │
│  2. 注入上下文 → 转发上游 LLM   │
│  3. 返回响应 → 异步提取记忆      │
└──────┬──────────┬───────────────┘
       │          │
       ▼          ▼
  上游 LLM API   ChromaDB + SQLite
```

## 项目结构

```
rag/
├── pyproject.toml
├── config.yaml              # 配置文件
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 入口, 挂载路由
│   ├── config.py            # 配置加载
│   ├── auth.py              # API Key 鉴权
│   ├── db.py                # SQLite 初始化 (aiosqlite)
│   ├── models.py            # Pydantic 数据模型
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── openai_proxy.py  # /v1/chat/completions, /v1/models
│   │   └── admin.py         # /api/admin/* 管理接口
│   ├── services/
│   │   ├── __init__.py
│   │   ├── llm.py           # 上游 LLM 调用 (httpx async)
│   │   ├── embedding.py     # 嵌入模型调用
│   │   ├── reranker.py      # 重排序调用
│   │   ├── memory.py        # 记忆提取与管理 (小模型)
│   │   └── rag.py           # RAG 检索管道
│   └── vector_store.py      # ChromaDB 封装
├── web/                     # React 前端
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx
│       ├── pages/
│       │   ├── Chat.tsx     # 聊天界面
│       │   ├── History.tsx  # 聊天记录管理
│       │   ├── Memory.tsx   # 知识库/记忆管理
│       │   └── Settings.tsx # 配置管理
│       └── components/
└── data/                    # 运行时数据 (gitignore)
    ├── rag.db               # SQLite
    └── chroma/              # ChromaDB 持久化
```

## 核心模块实现

### 1. OpenAI 兼容代理 (`routers/openai_proxy.py`)

- `POST /v1/chat/completions` — 核心端点
  - 验证 API Key
  - 从请求中提取最近的用户消息
  - 调用 RAG 管道检索相关记忆
  - 将检索到的记忆作为 system message 注入
  - 转发到上游 LLM API (支持 streaming)
  - 异步触发记忆提取 (不阻塞响应)
  - 将完整对话存入 SQLite
- `GET /v1/models` — 返回可用模型列表 (从上游获取或配置)
- 支持 SSE streaming 透传

### 2. 记忆提取 (`services/memory.py`)

- 对话完成后，异步调用小模型 (如 gpt-4o-mini)
- Prompt: "从以下对话中提取值得记住的关键信息、用户偏好、事实..."
- 小模型返回结构化的记忆条目 (JSON)
- 每条记忆通过 embedding API 向量化后存入 ChromaDB
- 同时在 SQLite 中记录元数据 (来源对话ID、时间、类别)

### 3. RAG 检索 (`services/rag.py`)

- 输入: 用户最新消息
- 步骤:
  1. 调用 embedding API 将查询向量化
  2. ChromaDB 相似度检索 top-K (默认 20)
  3. 调用 reranker API 重排序，取 top-N (默认 5)
  4. 格式化为 system message 注入上下文

### 4. 管理 API (`routers/admin.py`)

- `GET/DELETE /api/admin/conversations` — 聊天记录 CRUD
- `GET/POST/DELETE /api/admin/memories` — 记忆条目管理
- `GET/PUT /api/admin/config` — 运行时配置
- `POST /api/admin/memories/add` — 手动添加记忆
- `POST /api/admin/memories/rebuild` — 重建向量索引

### 5. WebUI (`web/`)

React SPA，4 个页面:
- **Chat**: 直接与中间层对话测试，实时 streaming
- **History**: 聊天记录列表，搜索/查看/删除
- **Memory**: 知识库条目浏览，手动添加/编辑/删除，搜索
- **Settings**: API Key、上游地址、模型选择、RAG 参数配置

构建后的静态文件由 FastAPI 托管在 `/` 路径。

### 6. 配置 (`config.yaml`)

```yaml
server:
  host: "0.0.0.0"
  port: 8000
  api_keys: ["sk-your-key-here"]

upstream:
  base_url: "https://api.openai.com/v1"
  api_key: "sk-xxx"
  default_model: "gpt-4o"

summarizer:
  base_url: "https://api.openai.com/v1"  # 可以不同于主模型
  api_key: "sk-xxx"
  model: "gpt-4o-mini"

embedding:
  base_url: "https://api.openai.com/v1"
  api_key: "sk-xxx"
  model: "text-embedding-3-small"

reranker:
  provider: "cohere"  # 或 "jina"
  api_key: "xxx"
  model: "rerank-v3.5"

rag:
  enabled: true
  top_k: 20          # 初始检索数量
  top_n: 5           # 重排序后保留数量
  auto_memory: true  # 自动从对话提取记忆

data:
  db_path: "./data/rag.db"
  chroma_path: "./data/chroma"
```

## 实现顺序

1. 项目骨架 — pyproject.toml, config, FastAPI 入口, SQLite 初始化
2. 上游 LLM 代理 — 先跑通 /v1/chat/completions 的透传 (含 streaming)
3. 聊天记录持久化 — SQLite 存储对话
4. 嵌入 + ChromaDB — embedding 调用 + 向量存储
5. 记忆提取 — 小模型异步提取 + 存入向量库
6. RAG 检索 + 重排序 — 检索管道完整串通
7. 管理 API — admin 路由
8. WebUI — React 前端

## 验证方式

1. 启动服务后，用 `curl` 或任何 OpenAI 客户端发送聊天请求，验证代理转发正常
2. 检查 SQLite 中聊天记录是否正确存储
3. 发送几轮对话后，检查 ChromaDB 中是否自动生成了记忆条目
4. 在后续对话中提及之前的内容，验证 RAG 是否正确检索并注入上下文
5. 打开 WebUI 验证聊天、记录管理、记忆管理功能
