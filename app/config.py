from __future__ import annotations

import yaml
from pathlib import Path
from pydantic import BaseModel


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    api_keys: list[str] = []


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
    top_k: int = 20
    top_n: int = 5
    auto_memory: bool = True
    system_prompt_template: str = (
        "浠ヤ笅鏄粠璁板繂搴撲腑妫€绱㈠埌鐨勭浉鍏充俊鎭紝璇峰湪鍥炵瓟鏃跺弬鑰冿細\n---\n{memories}\n---"
    )


class DataConfig(BaseModel):
    db_path: str = "./data/rag.db"
    chroma_path: str = "./data/chroma"
    uploads_path: str = "./data/uploads"


class AppConfig(BaseModel):
    server: ServerConfig = ServerConfig()
    upstream: UpstreamConfig = UpstreamConfig()
    summarizer: SummarizerConfig = SummarizerConfig()
    embedding: EmbeddingConfig = EmbeddingConfig()
    reranker: RerankerConfig = RerankerConfig()
    rag: RAGConfig = RAGConfig()
    data: DataConfig = DataConfig()


_config: AppConfig | None = None


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    global _config
    p = Path(path)
    if p.exists():
        with open(p, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        _config = AppConfig(**raw)
    else:
        _config = AppConfig()
    return _config


def get_config() -> AppConfig:
    if _config is None:
        return load_config()
    return _config
