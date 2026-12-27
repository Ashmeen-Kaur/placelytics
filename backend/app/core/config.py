from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_SECRET = "dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / ".env"), extra="ignore")

    APP_NAME: str = "Placelytics API"
    DATABASE_URL: str = f"sqlite:///{(ROOT / 'placelytics.db').as_posix()}"
    JWT_SECRET: str = DEFAULT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    MODEL_PATH: str = str(ROOT / "ml" / "models" / "placement_model.joblib")
    METRICS_PATH: str = str(ROOT / "ml" / "models" / "metrics.json")
    HISTORICAL_BATCH_MAX: int = 2026   # batches <= this have known placement outcomes
    READY_THRESHOLD: float = 75.0
    AT_RISK_THRESHOLD: float = 50.0
    LOG_LEVEL: str = "INFO"

    # --- Phase 2: AI / documents (all optional; the platform works without any key) ---
    LLM_PROVIDER: str = "none"          # none | openai | anthropic
    LLM_MODEL: str = ""                 # set in .env, e.g. a current OpenAI or Anthropic model name
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    LLM_TIMEOUT_SECONDS: int = 30
    ASSISTANT_RATE_LIMIT_PER_HOUR: int = 30
    VECTOR_BACKEND: str = "numpy"       # numpy | faiss
    RESUME_DIR: str = str(ROOT / "storage" / "resumes")
    MAX_RESUME_MB: int = 5
    RESUME_RETENTION_DAYS: int = 365
    MAX_DOCUMENT_MB: int = 10

    @model_validator(mode="after")
    def _resolve_paths(self):
        """Resolve relative paths against the repository root so the app works from any working directory."""
        if not self.DATABASE_URL.strip():
            self.DATABASE_URL = f"sqlite:///{(ROOT / 'placelytics.db').as_posix()}"
        if self.DATABASE_URL.startswith("sqlite:///./"):
            self.DATABASE_URL = f"sqlite:///{(ROOT / self.DATABASE_URL[len('sqlite:///./'):]).as_posix()}"
        for attr in ("MODEL_PATH", "METRICS_PATH", "RESUME_DIR"):
            val = Path(getattr(self, attr))
            if not val.is_absolute():
                setattr(self, attr, str(ROOT / val))
        return self

    @property
    def cors_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
