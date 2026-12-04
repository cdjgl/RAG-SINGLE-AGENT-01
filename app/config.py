"""配置层：默认值、YAML、.env 与环境变量。"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

import yaml
from dotenv import dotenv_values
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .paths import CONFIG_DIR, PROJECT_ROOT, resolve_path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(
        default="https://api-inference.modelscope.cn/v1",
        alias="OPENAI_BASE_URL",
    )
    llm_model: str = Field(
        default="Qwen/Qwen3.5-35B-A3B",
        alias="LLM_MODEL",
    )
    embedding_model: str = Field(
        default="Qwen/Qwen3-Embedding-0.6B",
        alias="EMBEDDING_MODEL",
    )
    embedding_backend: str = Field(default="api", alias="EMBEDDING_BACKEND")
    embedding_local_dir: str = Field(
        default="models/Qwen3-Embedding-0.6B",
        alias="EMBEDDING_LOCAL_DIR",
    )
    rerank_model: str = Field(default="", alias="RERANK_MODEL")

    temperature: float = 0.1
    max_tokens: int = 2048
    enable_thinking: bool = Field(default=False, alias="LLM_ENABLE_THINKING")

    chunk_size: int = 800
    chunk_overlap: int = 120
    retrieval_k: int = 6
    similarity_threshold: float = 0.30
    use_hybrid: bool = True
    bm25_weight: float = 0.35
    use_rerank: bool = False

    session_id: str = "default"
    agent_recursion_limit: int = 12
    max_tool_output_chars: int = 4000
    enable_skills: bool = True
    enable_mcp: bool = True

    mcp_config: str = "config/mcp_servers.yaml"
    log_level: str = "INFO"
    log_file: str = "data/logs/rag.log"

    @model_validator(mode="after")
    def _validate_ranges(self) -> "Settings":
        if self.chunk_size <= 0:
            raise ValueError("chunk_size 必须大于 0")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("chunk_overlap 必须 >=0 且 < chunk_size")
        if self.retrieval_k <= 0:
            raise ValueError("retrieval_k 必须大于 0")
        if not 0 <= self.similarity_threshold <= 1:
            raise ValueError("similarity_threshold 必须在 0~1 之间")
        if not 0 <= self.bm25_weight <= 1:
            raise ValueError("bm25_weight 必须在 0~1 之间")
        if self.agent_recursion_limit <= 0:
            raise ValueError("agent_recursion_limit 必须大于 0")
        return self

    @property
    def mcp_config_path(self) -> Path:
        return resolve_path(self.mcp_config)

    @property
    def log_path(self) -> Path:
        return resolve_path(self.log_file)


def load_yaml_settings() -> dict[str, Any]:
    """读取非敏感 YAML 配置；文件不存在时返回空字典。"""
    path = CONFIG_DIR / "settings.yaml"
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    yaml_data = load_yaml_settings()

    # 显式出现在 .env 或环境变量中的键不被 YAML 覆盖，保证环境变量优先级最高。
    env_keys = {key.upper() for key in os.environ}
    env_keys.update(key.upper() for key in dotenv_values(str(PROJECT_ROOT / ".env")))

    for field_name, value in yaml_data.items():
        if field_name not in Settings.model_fields:
            continue
        alias = Settings.model_fields[field_name].alias or field_name
        if field_name.upper() in env_keys or str(alias).upper() in env_keys:
            continue
        setattr(settings, field_name, value)

    return settings


def api_key_configured() -> bool:
    return bool(get_settings().openai_api_key.strip())


def reload_settings() -> Settings:
    """仅供测试使用：清空缓存后重新加载配置。"""
    get_settings.cache_clear()
    return get_settings()
