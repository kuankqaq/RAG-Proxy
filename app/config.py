from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    api_keys: list[str] = Field(default_factory=list)


class UpstreamConfig(BaseModel):
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    default_model: str = "gpt-4o"


class SummarizerConfig(BaseModel):
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-4o-mini"


class EmbeddingConfig(BaseModel):
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "text-embedding-3-small"
    dimensions: int = 1536


class RerankerConfig(BaseModel):
    provider: str = "cohere"
    base_url: str = "https://api.cohere.com/v2"
    api_key: str = ""
    model: str = "rerank-v3.5"


class RAGConfig(BaseModel):
    enabled: bool = True
    vector_search_enabled: bool = True
    top_k: int = 20
    top_n: int = 5
    auto_memory: bool = True
    system_prompt_template: str = (
        "以下是从记忆库中检索到的相关信息，请在回答时参考：\n---\n{memories}\n---"
    )


class DataConfig(BaseModel):
    db_path: str = "./data/rag.db"
    chroma_path: str = "./data/chroma"
    uploads_path: str = "./data/uploads"


class AgentConfig(BaseModel):
    name: str
    role: str = "responder"  # responder | planner
    model: str
    enabled: bool = True
    timeout_seconds: int = 30
    retries: int = 0
    allowed_tools: list[str] = Field(default_factory=list)


class OrchestratorConfig(BaseModel):
    primary_agent: str = "responder"
    planner_agent: str = "planner"
    max_upgrades: int = 1
    total_timeout_seconds: int = 40
    complex_input_chars: int = 1200


class SafetyConfig(BaseModel):
    enabled: bool = True
    mode: str = "moderate"
    blocked_keywords: list[str] = Field(
        default_factory=lambda: ["api_key", "access_token", "authorization", "password", "密码"]
    )


class AppConfig(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    upstream: UpstreamConfig = Field(default_factory=UpstreamConfig)
    summarizer: SummarizerConfig = Field(default_factory=SummarizerConfig)
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    reranker: RerankerConfig = Field(default_factory=RerankerConfig)
    rag: RAGConfig = Field(default_factory=RAGConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    agents: list[AgentConfig] = Field(
        default_factory=lambda: [
            AgentConfig(name="responder", role="responder", model="Qwen/Qwen3-8B"),
            AgentConfig(name="planner", role="planner", model="Qwen/Qwen3-8B"),
        ]
    )
    orchestrator: OrchestratorConfig = Field(default_factory=OrchestratorConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)

    def validate_runtime(self) -> None:
        if not self.server.api_keys:
            raise ValueError("server.api_keys is required. Set in config.yaml or RAG_PROXY_API_KEYS")
        if not self.upstream.base_url.strip():
            raise ValueError("upstream.base_url is required")
        if not self.upstream.default_model.strip():
            raise ValueError("upstream.default_model is required")
        if not self.agents:
            raise ValueError("agents is required")

        enabled_agents = [a for a in self.agents if a.enabled]
        if not enabled_agents:
            raise ValueError("at least one enabled agent is required")

        names = {a.name for a in self.agents}
        if self.orchestrator.primary_agent not in names:
            raise ValueError("orchestrator.primary_agent must exist in agents")
        if self.orchestrator.planner_agent not in names:
            raise ValueError("orchestrator.planner_agent must exist in agents")

        for a in self.agents:
            if not a.name.strip():
                raise ValueError("agent.name cannot be empty")
            if a.role not in {"responder", "planner"}:
                raise ValueError(f"agent.role must be responder/planner: {a.name}")
            if not a.model.strip():
                raise ValueError(f"agent.model cannot be empty: {a.name}")
            if a.timeout_seconds <= 0:
                raise ValueError(f"agent.timeout_seconds must be > 0: {a.name}")
            if a.retries < 0:
                raise ValueError(f"agent.retries must be >= 0: {a.name}")

        if self.orchestrator.max_upgrades < 0:
            raise ValueError("orchestrator.max_upgrades must be >= 0")
        if self.orchestrator.total_timeout_seconds <= 0:
            raise ValueError("orchestrator.total_timeout_seconds must be > 0")


_config: AppConfig | None = None


def _parse_keys(value: str) -> list[str]:
    if not value:
        return []
    return [k.strip() for k in value.split(",") if k.strip()]


def _apply_env(raw: dict) -> dict:
    raw.setdefault("server", {})
    raw.setdefault("upstream", {})
    raw.setdefault("summarizer", {})
    raw.setdefault("embedding", {})
    raw.setdefault("reranker", {})

    if not raw["server"].get("api_keys"):
        raw["server"]["api_keys"] = _parse_keys(os.getenv("RAG_PROXY_API_KEYS", ""))

    raw["upstream"]["api_key"] = os.getenv("UPSTREAM_API_KEY", raw["upstream"].get("api_key", ""))
    raw["summarizer"]["api_key"] = os.getenv("SUMMARIZER_API_KEY", raw["summarizer"].get("api_key", ""))
    raw["embedding"]["api_key"] = os.getenv("EMBEDDING_API_KEY", raw["embedding"].get("api_key", ""))
    raw["reranker"]["api_key"] = os.getenv("RERANKER_API_KEY", raw["reranker"].get("api_key", ""))
    return raw


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    global _config
    p = Path(path)
    if p.exists():
        with open(p, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    else:
        raw = {}

    _config = AppConfig(**_apply_env(raw))
    _config.validate_runtime()
    return _config


def get_config() -> AppConfig:
    if _config is None:
        return load_config()
    return _config
