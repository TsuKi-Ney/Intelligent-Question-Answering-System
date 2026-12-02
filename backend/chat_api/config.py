"""External model configuration for chat and optional document embeddings."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class ModelConfig:
    chat_api_key: str
    chat_base_url: str
    chat_model: str
    reasoning_effort: str
    embedding_api_key: str
    embedding_base_url: str
    embedding_model: str


def get_model_config() -> ModelConfig:
    reasoning_effort = os.getenv("DEEPSEEK_REASONING_EFFORT", "low").strip().lower()
    if reasoning_effort not in {"low", "high", "max"}:
        reasoning_effort = "low"
    return ModelConfig(
        chat_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
        chat_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip(),
        chat_model=os.getenv("DEEPSEEK_CHAT_MODEL", "deepseek-flash").strip(),
        reasoning_effort=reasoning_effort,
        embedding_api_key=os.getenv("EMBEDDING_API_KEY", "").strip(),
        embedding_base_url=os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1").strip(),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip(),
    )
