"""Settings from the environment (.env in development). The only place secrets are read."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_base_url: str


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///data/appointment_os.db"),
        api_base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
    )
