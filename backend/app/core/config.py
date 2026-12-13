from __future__ import annotations

from functools import lru_cache
from pydantic import Field

try:
    from pydantic_settings import BaseSettings
except Exception:  # pragma: no cover - keeps deterministic core tests light
    from pydantic import BaseModel as BaseSettings

DEFAULT_JWT_SECRET = "change-me-in-production"
INSECURE_JWT_SECRETS = {
    DEFAULT_JWT_SECRET,
    "change-me-for-local-demo-only",
    "changeme",
    "demo",
}


class Settings(BaseSettings):
    app_name: str = "WorkflowOps AI"
    environment: str = "local"
    database_url: str = "sqlite:///./workflowops.db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = Field(default=DEFAULT_JWT_SECRET)
    jwt_expire_minutes: int = 1440
    llm_provider: str = "mock"
    llm_model: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    auto_create_tables: bool = True
    local_sync_worker: bool = True
    max_upload_mb: int = 10
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    ollama_base_url: str = "http://localhost:11434"
    demo_mode: bool = True
    max_workflow_cost_usd: float = 2.0
    workflow_timeout_seconds: int = 180

    class Config:
        env_file = ".env"
        extra = "ignore"

    def validate_runtime_security(self) -> None:
        """Fail closed instead of starting production with demo credentials or mock AI."""
        if self.environment.lower() not in {"production", "prod"}:
            return
        if self.jwt_secret in INSECURE_JWT_SECRETS or len(self.jwt_secret) < 32:
            raise ValueError(
                "production requires a unique JWT secret of at least 32 characters."
            )
        if self.demo_mode:
            raise ValueError("production requires demo_mode=false.")
        provider = self.llm_provider.strip().lower()
        if provider not in {"openai", "ollama"}:
            raise ValueError(
                "production requires llm_provider to be one of: openai, ollama."
            )
        if provider == "openai" and not (self.openai_api_key or "").strip():
            raise ValueError(
                "production requires OPENAI_API_KEY for the openai provider."
            )
        if provider == "ollama":
            if not self.ollama_base_url.strip():
                raise ValueError(
                    "production requires OLLAMA_BASE_URL for the ollama provider."
                )
            if not (self.llm_model or "").strip():
                raise ValueError(
                    "production requires LLM_MODEL for the ollama provider."
                )
        if not 1 <= self.jwt_expire_minutes <= 60:
            raise ValueError("production JWT expiry must be between 1 and 60 minutes.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
