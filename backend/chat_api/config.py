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
    embedding_api_key: str
    embedding_base_url: str
    embedding_model: str


def get_model_config() -> ModelConfig:
    return ModelConfig(
        chat_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
        chat_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip(),
        chat_model=os.getenv("DEEPSEEK_CHAT_MODEL", "deepseek-flash").strip(),
        embedding_api_key=os.getenv("EMBEDDING_API_KEY", "").strip(),
        embedding_base_url=os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1").strip(),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip(),
    )
