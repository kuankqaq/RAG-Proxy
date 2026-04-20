# RAG Proxy

OpenAI 兼容的低延迟 RAG 中间层（支持 Agent 编排）。

## 核心能力

- OpenAI 兼容接口：`/v1/chat/completions`、`/v1/models`
- 自动记忆：从对话提取长期信息并写入向量库
- 知识库：上传 `.txt/.md/.pdf` 并做分块向量化
- 低延迟编排：默认单 Agent（Responder），按需升级 Planner
- 安全治理：敏感信息脱敏日志 + 中等安全过滤
- Chroma 自愈：向量库异常时自动隔离损坏目录并重建

## 快速开始

```bash
# 安装后端
pip install -e .

# 安装并构建前端
cd web && npm install && npm run build && cd ..

# 启动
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

## 配置说明

主要配置在 `config.yaml`：

- `upstream/summarizer/embedding/reranker`：模型与上游服务
- `agents`：可用 Agent 白名单与超时策略
- `orchestrator`：编排策略（主 Agent、升级预算、总超时）
- `rag.vector_search_enabled`：是否启用向量检索（默认 `true`）

建议通过环境变量注入密钥：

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
