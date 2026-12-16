"""Выбор клиента LLM по настройкам."""

from app.core.config import Settings
from app.services.llm.anthropic_client import AnthropicClient
from app.services.llm.base import LLMClient
from app.services.llm.openai_compat import OpenAICompatibleClient

# пресеты OpenAI-совместимых провайдеров: отличаются только адресом
PRESET_URLS = {
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}


def get_llm_client(settings: Settings) -> LLMClient | None:
    """Клиент выбранного провайдера или None, если LLM не настроен."""
    provider = settings.llm_provider
    if provider == "none" or not settings.llm_api_key:
        return None
    if provider == "anthropic":
        return AnthropicClient(
            settings.llm_api_key,
            settings.llm_model,
            settings.llm_timeout_seconds,
        )
    # у OpenAI и OpenRouter нет модели по умолчанию: без неё LLM нет
    if not settings.llm_model:
        return None
    return OpenAICompatibleClient(
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        base_url=settings.llm_base_url or PRESET_URLS[provider],
        timeout=settings.llm_timeout_seconds,
    )
