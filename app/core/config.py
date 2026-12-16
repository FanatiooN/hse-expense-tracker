"""Настройки приложения из переменных окружения."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLM_PROVIDERS = ("none", "openai", "openrouter", "anthropic")


class Settings(BaseSettings):
    """Конфигурация сервиса из окружения или файла .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+asyncpg://expense:expense@localhost:5432/expense"
    )
    # В тестах пул отключён: у каждого теста свой event loop.
    db_null_pool: bool = False
    redis_url: str = "redis://localhost:6379/0"

    secret_key: str = "dev-secret-key-change-me-in-production"
    jwt_algorithm: str = "HS256"
    bcrypt_rounds: int = 12
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    reminder_poll_seconds: float = 5.0
    reminder_hour_utc: int = 9

    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 20.0
    advice_cache_seconds: int = 3600

    @field_validator("llm_provider")
    @classmethod
    def check_provider(cls, value: str) -> str:
        """Ошибка в имени провайдера видна сразу при старте."""
        value = value.strip().lower()
        if value not in LLM_PROVIDERS:
            raise ValueError(
                f"LLM_PROVIDER must be one of: {', '.join(LLM_PROVIDERS)}"
            )
        return value


@lru_cache
def get_settings() -> Settings:
    """Возвращает единственный экземпляр настроек."""
    return Settings()
