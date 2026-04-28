# RAG Proxy

OpenAI 兼容的低延迟 RAG 中间层（支持 Agent 编排）。

> 请复制 `config.yaml.example` 为 `config.yaml` 后按需修改。

## 核心能力

- OpenAI 兼容接口：`/v1/chat/completions`、`/v1/models`
- 自动记忆：从对话提取长期信息并写入向量库
- 知识库：上传 `.txt/.md/.pdf` 并做分块向量化
- 低延迟编排：默认单 Agent（Responder），按需升级 Planner
- 安全治理：敏感信息脱敏日志 + 中等安全过滤
- Chroma 自愈：向量库异常时自动隔离损坏目录并重建

## 快速开始

```bash
# 1. 安装后端
pip install -e .

# 2. 创建配置文件
cp config.yaml.example config.yaml   # Linux/macOS
# Copy-Item config.yaml.example config.yaml  # Windows PowerShell

# 3. 安装并构建前端
cd web && npm install && npm run build && cd ..

# 4. 启动
python -m app.main
```

服务默认地址：`http://localhost:9191`

Windows PowerShell 如遇 `npm.ps1` 执行策略限制，可用：

```powershell
npm.cmd run build
```

## 使用

- API 基址：`http://localhost:9191/v1`
- 默认 API Key：`sk-rag-proxy-default-key`
- WebUI：`http://localhost:9191/`
- CLI：`rag-proxy`（或 `python -m app.main`）

## 管理 API

所有管理接口需在 Header 中携带 API Key：`Authorization: Bearer <your-key>`

### 聊天记录
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/admin/conversations` | 列出会话（支持 `limit`/`offset`/`search`） |
| GET | `/api/admin/conversations/{id}` | 获取会话详情及消息 |
| DELETE | `/api/admin/conversations/{id}` | 删除指定会话 |
| DELETE | `/api/admin/conversations/all` | 清空所有聊天记录 |

### 记忆管理
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/admin/memories` | 列出记忆（支持 `limit`/`offset`/`search`） |
| POST | `/api/admin/memories` | 手动添加记忆（body: `{content, category}`） |
| DELETE | `/api/admin/memories/{id}` | 删除指定记忆（同步清空向量） |
| DELETE | `/api/admin/memories/all` | 清空所有记忆（SQLite + ChromaDB） |

### 知识库
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/admin/knowledge/upload` | 上传文件（`.txt/.md/.pdf`，≤50MB） |
| GET | `/api/admin/knowledge/documents` | 列出文档 |
| GET | `/api/admin/knowledge/documents/{id}` | 获取文档详情 |
| DELETE | `/api/admin/knowledge/documents/{id}` | 删除文档（同步清空文件与向量） |
| DELETE | `/api/admin/knowledge/documents/all` | 清空所有知识库文档 |

### 配置与统计
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/admin/config` | 查看当前配置（不暴露密钥） |
| PUT | `/api/admin/config/rag` | 动态更新 RAG 参数（`enabled`/`top_k` 等） |
| GET | `/api/admin/stats` | 统计（会话数/记忆数/文档数）

## 配置说明

配置通过 `config.yaml`（复制 `config.yaml.example` 后修改，已被 `.gitignore` 忽略）。

主要配置项：

- `upstream/summarizer/embedding/reranker`：模型与上游服务
- `agents`：可用 Agent 白名单与超时策略
- `orchestrator`：编排策略（主 Agent、升级预算、总超时）
- `rag.vector_search_enabled`：是否启用向量检索（默认 `true`）
- `safety.blocked_keywords`：输出脱敏关键词列表

建议仅通过环境变量注入密钥（`config.yaml` 中的密钥字段留空即可）：

- `RAG_PROXY_API_KEYS`（逗号分隔）
- `UPSTREAM_API_KEY`
- `SUMMARIZER_API_KEY`
- `EMBEDDING_API_KEY`
- `RERANKER_API_KEY`

## Chroma 自愈机制

启动时会对子进程执行 Chroma 健康检查：

- 强制使用 `SegmentAPI`（非 Rust 后端），规避 Windows 下 `RustBindingsAPI` 的 `upsert` 崩溃
- 进行真实写入探针（`upsert + query + delete`）而不仅是 `count()`
- 若检测通过：正常使用现有 `data/chroma`
- 若检测失败：自动将损坏目录移动到 `data/chroma_broken_<timestamp>`，并重建新库

> 这能避免 Windows 下向量写入触发 `0xc0000005` 导致主进程崩溃。

## 常见问题

- `/v1/chat/completions` 返回 `502 upstream_error`
  - 一般是上游模型凭据或权限问题，请检查 `UPSTREAM_API_KEY` 和模型可用性。
- 本地用 `TestClient` 时偶发 `Cannot operate on a closed database`
  - 常见于测试结束时后台任务仍在写入，不影响线上服务主链路。
- Windows 出现 `python.exe` 崩溃（事件日志 `MSVCP140.dll / 0xc0000005`）
  - 当前版本默认已切到 Chroma `SegmentAPI` 稳定路径；如需重新安装依赖，请确保使用 `chromadb==1.3.7` 与 `chroma-hnswlib==0.7.3`。
