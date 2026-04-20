# RAG Proxy

OpenAI 兼容的低延迟 RAG 中间层。

- 自动从对话中提取记忆并写入向量库
- 支持文档上传构建知识库
- 对话时融合记忆检索 + 知识检索
- v1 引入 Agent 编排（默认单 Agent，按需升级 Planner）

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

## 使用

- API 基址：`http://localhost:9191/v1`
- 默认 API Key：`sk-rag-proxy-default-key`
- WebUI：`http://localhost:9191/`

## 配置说明

编辑 `config.yaml` 配置模型、RAG 参数、Agent 白名单和调度策略。

敏感信息建议通过环境变量注入：

- `RAG_PROXY_API_KEYS`（逗号分隔）
- `UPSTREAM_API_KEY`
- `SUMMARIZER_API_KEY`
- `EMBEDDING_API_KEY`
- `RERANKER_API_KEY`
