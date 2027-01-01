from __future__ import annotations

import os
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

    APP_ENV: str = "development"
    APP_NAME: str = "EngDoc IQ"
    APP_VERSION: str = "1.0.0"

    SECRET_KEY: str = "engdociq-dev-secret-change-in-production-7f9a2c4e"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    SEED_ADMIN_EMAIL: str = "admin@engdociq.local"
    SEED_ADMIN_PASSWORD: str = "EngDocAdmin!2026"
    DEMO_SEED: bool = False

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'engdoc.db').as_posix()}"
    STORAGE_DIR: str = str(PROJECT_ROOT / "data" / "vault")
    MAX_UPLOAD_SIZE_MB: int = 100

    # OCR
    OCR_ENABLED: bool = True
    TESSERACT_CMD: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    OCR_DPI: int = 220
    SCANNED_PAGE_CHAR_THRESHOLD: int = 60

    # Providers
    EMBEDDING_PROVIDER: str = "local"  # local | sentence-transformers | gemini | ollama
    EMBEDDING_MODEL: str = "local-tfidf-hash-384"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    ST_EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    LLM_PROVIDER: str = "auto"  # auto | groq | local | gemini | openai | ollama
    GROQ_API_KEY: str = ""
    GROQ_API_KEY_1: str = ""
    GROQ_API_KEY_2: str = ""
    GROQ_API_KEY_3: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    @property
    def groq_api_keys(self) -> list[str]:
        """Collect all configured Groq keys from GROQ_API_KEY (comma-separated) and GROQ_API_KEY_1..3."""
        raw: list[str] = []
        if self.GROQ_API_KEY:
            raw.extend(k.strip() for k in self.GROQ_API_KEY.split(",") if k.strip())
        for val in (self.GROQ_API_KEY_1, self.GROQ_API_KEY_2, self.GROQ_API_KEY_3):
            if val and val.strip():
                raw.append(val.strip())
        # Deduplicate while preserving order
        seen: set[str] = set()
        out: list[str] = []
        for k in raw:
            if k not in seen:
                seen.add(k)
                out.append(k)
        return out

    # Retrieval tuning
    RETRIEVAL_TOP_K: int = 8
    RRF_K: int = 60
    MIN_EVIDENCE_SCORE: float = 0.08
    CHUNK_SIZE_CHARS: int = 1200
    CHUNK_OVERLAP_CHARS: int = 180
    MAX_WORKERS: int = 3

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def tesseract_available(self) -> bool:
        return os.path.isfile(self.TESSERACT_CMD) or _which_tesseract()


def _which_tesseract() -> bool:
    import shutil
    return shutil.which("tesseract") is not None


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    # Ensure data dir exists for SQLite
    if settings.is_sqlite:
        db_path = settings.DATABASE_URL.replace("sqlite:///", "", 1)
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    return settings
