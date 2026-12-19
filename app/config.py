from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


@dataclass(frozen=True)
class Settings:
    """Runtime configuration. Values are read when Settings() is constructed."""

    hindsight_api_key: str = field(default_factory=lambda: _env("HINDSIGHT_API_KEY"))
    hindsight_base_url: str = field(default_factory=lambda: _env("HINDSIGHT_BASE_URL", "https://api.hindsight.ai"))
    groq_api_key: str = field(default_factory=lambda: _env("GROQ_API_KEY"))
    groq_model: str = field(default_factory=lambda: _env("GROQ_MODEL", "llama-3.3-70b-versatile"))
    database_path: str = field(default_factory=lambda: _env("DATABASE_PATH", "fixledger.db"))
    host: str = field(default_factory=lambda: _env("HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(_env("PORT", "8000") or "8000"))

    @property
    def hindsight_configured(self) -> bool:
        return bool(self.hindsight_api_key)

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def database_file(self) -> Path:
        return Path(self.database_path)
