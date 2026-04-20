# RAG Proxy

OpenAI 兼容的 RAG 中间层代理。自动从对话中提取记忆存入向量库，支持上传文档构建知识库，后续对话通过 RAG 检索增强回答。

## 快速开始

```bash
# 安装后端
pip install -e .

# 安装并构建前端
cd web && npm install && npm run build && cd ..

# 启动
python -m app.main
```

服务默认运行在 `http://localhost:9191`。

## 功能

- **自动记忆**: 从对话中自动提取关键信息存入向量库
- **知识库**: 上传文档（.txt / .md / .pdf），自动分块、向量化，AI 对话时检索参考
- **RAG 检索**: 对话时同时检索记忆库和知识库，经重排序后注入上下文

## 使用

- **API**: 任何 OpenAI 兼容客户端指向 `http://localhost:9191/v1`，设置 API Key 为 `sk-rag-proxy-default-key`
- **WebUI**: 浏览器打开 `http://localhost:9191/`
  - 聊天 — AI 对话
  - 记录 — 对话历史
  - 记忆库 — 管理自动/手动记忆
  - 知识库 — 上传和管理文档
  - 设置 — RAG 参数和统计

## 配置

编辑 `config.yaml` 配置上游 LLM、嵌入模型、重排序模型等参数。
