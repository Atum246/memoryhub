"""MemoryHub configuration management."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """MemoryHub server settings."""

    # Server
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=7860, description="Server port")
    debug: bool = Field(default=False, description="Debug mode")
    workers: int = Field(default=1, description="Number of workers")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./memoryhub.db",
        description="Database connection URL",
    )
    db_echo: bool = Field(default=False, description="Echo SQL queries")

    # Auth
    secret_key: str = Field(
        default_factory=lambda: os.getenv("MEMORYHUB_SECRET_KEY", "change-me-in-production-" + os.urandom(32).hex()),
        description="Secret key for JWT tokens",
    )
    access_token_expire_minutes: int = Field(default=43200, description="Token expiry (30 days)")
    api_key_prefix: str = Field(default="mhub_", description="API key prefix")

    # Embeddings
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Sentence transformer model for embeddings",
    )
    embedding_dim: int = Field(default=384, description="Embedding dimension")
    embedding_batch_size: int = Field(default=64, description="Embedding batch size")

    # Memory settings
    max_memory_size_kb: int = Field(default=512, description="Max memory content size in KB")
    default_recall_limit: int = Field(default=20, description="Default number of memories to recall")
    max_recall_limit: int = Field(default=100, description="Maximum recall limit")
    consolidation_interval_hours: int = Field(default=24, description="Hours between auto-consolidation")
    importance_decay_days: int = Field(default=90, description="Days before importance starts decaying")

    # Sensitive data
    enable_sensitive_detection: bool = Field(default=True, description="Auto-detect sensitive data")
    redact_on_store: bool = Field(default=False, description="Auto-redact sensitive content on store")

    # Storage
    data_dir: Path = Field(default=Path("./data"), description="Data directory for files")
    enable_wal: bool = Field(default=True, description="Enable WAL mode for SQLite")

    # Embeddings cache
    embedding_cache_size: int = Field(default=10000, description="Max cached embeddings")

    # Dashboard
    enable_dashboard: bool = Field(default=True, description="Enable web dashboard")

    model_config = {"env_prefix": "MEMORYHUB_", "env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
