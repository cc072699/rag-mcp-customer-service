from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "深域租机 · 数码影像同城租赁智能客服平台"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000

    # Database (SQLite WAL by default; switch to PostgreSQL via DATABASE_URL)
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'shoppulse.db').as_posix()}"

    # LLM Router (OpenAI-compatible)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_fast_model: str = "deepseek-chat"
    llm_strong_model: str = "deepseek-chat"
    llm_fallback_api_key: str = ""
    llm_fallback_base_url: str = ""
    llm_fallback_model: str = ""
    llm_timeout_seconds: int = 25

    # Embedding & Rerank (Zero local PyTorch footprint for 2C2G)
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.siliconflow.cn/v1"
    embedding_model: str = "BAAI/bge-m3"
    rerank_api_key: str = ""
    rerank_base_url: str = ""
    rerank_model: str = ""

    # Guardrails & Cost Control
    daily_token_budget: int = 200_000
    rate_limit_per_minute: int = 30
    rag_confidence_threshold: float = 0.21
    hitl_refund_threshold_cny: float = 500.0

    # Amap Official MCP (Streamable HTTP: https://mcp.amap.com/mcp?key=...)
    amap_api_key: str = ""

    # Optional Feishu integration (use new personal Feishu app credentials only)
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_wiki_space_id: str = ""
    feishu_bitable_base_token: str = ""
    feishu_bitable_table_id: str = ""
    feishu_bitable_url: str = ""
    feishu_webhook_url: str = ""

    # Production hardening
    admin_password: str = ""  # empty = open dev mode; set to enable operator login + protected admin APIs
    chat_rate_limit_per_min: int = 30
    cors_origins: str = "*"
    backup_keep: int = 7

    @property
    def project_root(self) -> Path:
        return PROJECT_ROOT

    @property
    def wiki_dir(self) -> Path:
        return PROJECT_ROOT / "data" / "wiki"

    @property
    def skills_dir(self) -> Path:
        return PROJECT_ROOT / "skills"

    @property
    def has_live_llm(self) -> bool:
        return bool(self.llm_api_key.strip())

    @property
    def has_feishu_wiki(self) -> bool:
        return bool(self.feishu_app_id.strip() and self.feishu_app_secret.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
