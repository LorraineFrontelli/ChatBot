import os
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIR = BASE_DIR / "data"
FAQ_PDF_PATH = DATA_DIR / "FAQ_assessor_v1.2.pdf"


class Settings(BaseSettings):
    GEMINI_API_KEY: SecretStr
    GROQ_API_KEY: SecretStr
    DATABASE_URL: SecretStr
    MONGODB_URI: SecretStr
    MONGODB_DB: str
    QDRANT_URL: str
    QDRANT_API_KEY: SecretStr
    JWT_SECRET: SecretStr
    JWT_EXPIRE_MINUTES: int = 60 * 24
    SESSION_IDLE_MINUTES: int = 30
    ALLOW_REGISTRATION: bool = True
    RATE_LIMIT_AUTH_MAX: int = 10
    RATE_LIMIT_AUTH_WINDOW_SECONDS: int = 60
    RATE_LIMIT_CHAT_MAX: int = 30
    RATE_LIMIT_CHAT_WINDOW_SECONDS: int = 60
    MCP_USER_ID: int | None = None

    LLM_SPECIALIST_MODEL: str = "gemini-2.5-flash"
    LLM_SPECIALIST_TEMPERATURE: float = 0.7
    LLM_FALLBACK_MODEL: str = "openai/gpt-oss-120b"
    LLM_FAST_MODEL: str = "openai/gpt-oss-120b"
    EMBEDDING_MODEL: str = "gemini-embedding-2-preview"

    JUDGE_URL: str = "https://api.typesafe.ai/v1/systemone"
    JUDGE_MODEL: str = "jev-latest"
    JUDGE_THRESHOLD: float = 0.70
    JUDGE_TIMEOUT_SECONDS: int = 30
    TYPESAFE_API_KEY: SecretStr = SecretStr("")

    POSTGRES_POOL_MAX: int = 10
    POSTGRES_CONNECT_TIMEOUT_SECONDS: int = 10
    MONGODB_TIMEOUT_MS: int = 15000

    LANGSMITH_TRACING: bool = False
    LANGSMITH_API_KEY: SecretStr = SecretStr("")
    LANGSMITH_PROJECT: str = "assessor-aula"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", extra="ignore", hide_input_in_errors=True
    )

    @field_validator("JWT_SECRET")
    @classmethod
    def jwt_secret_longo(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("deve ter 32 caracteres ou mais")
        return v


settings = Settings()

if settings.LANGSMITH_TRACING and settings.LANGSMITH_API_KEY.get_secret_value():
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_API_KEY", settings.LANGSMITH_API_KEY.get_secret_value())
    os.environ.setdefault("LANGSMITH_PROJECT", settings.LANGSMITH_PROJECT)


def validar_config() -> list[str]:
    problemas = []
    if not FAQ_PDF_PATH.exists():
        problemas.append(f"PDF do FAQ não encontrado em: {FAQ_PDF_PATH}")
    return problemas
