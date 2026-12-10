"""Settings from the environment (.env in development). The only place secrets are read."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_base_url: str
    # LLM gateway (ADR-0007): any OpenAI-compatible endpoint. Gemini's free tier by default.
    llm_base_url: str
    llm_model: str
    llm_api_key: str | None
    llm_reasoning_effort: str | None = None


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///data/appointment_os.db"),
        api_base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
        llm_base_url=os.getenv(
            "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
        ),
        llm_model=os.getenv("LLM_MODEL", "gemini-3.8-flash"),
        llm_api_key=os.getenv("LLM_API_KEY") or None,
        llm_reasoning_effort=os.getenv("LLM_REASONING_EFFORT") or None,
    )
