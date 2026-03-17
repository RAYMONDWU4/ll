from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = Field(default="https://api.example.com/v1/chat/completions")
    llm_api_key: str = Field(default="")
    llm_model: str = Field(default="qwen-max")
    llm_timeout_seconds: int = Field(default=60)
    llm_max_retries: int = Field(default=2)
    llm_temperature: float = Field(default=0.1)

    fuzzy_match_threshold: int = Field(default=85)
    history_sheet_name: Optional[str] = Field(default=None)
    hscode_sheet_name: Optional[str] = Field(default=None)
    log_level: str = Field(default="INFO")

    @staticmethod
    def ensure_directory(path: Path) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
