from types import SimpleNamespace

import anthropic
import httpx
import openai
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.llm.anthropic_client import DEFAULT_MODEL, AnthropicClient
from app.services.llm.base import SYSTEM_PROMPT, LLMError
from app.services.llm.factory import PRESET_URLS, get_llm_client
from app.services.llm.openai_compat import OpenAICompatibleClient


def settings(**kw) -> Settings:
    return Settings(_env_file=None, **kw)


@pytest.mark.parametrize(
    "kw",
    [
        {"llm_provider": "none", "llm_api_key": "k", "llm_model": "m"},
        {"llm_provider": "openai", "llm_api_key": "", "llm_model": "m"},
        {"llm_provider": "openai", "llm_api_key": "k"},
        {"llm_provider": "openrouter", "llm_api_key": "k"},
    ],
)
def test_factory_returns_none_when_not_configured(kw):
    assert get_llm_client(settings(**kw)) is None


@pytest.mark.parametrize("provider", ["openai", "openrouter"])
def test_factory_openai_compatible_presets(provider):
    client = get_llm_client(
        settings(llm_provider=provider, llm_api_key="k", llm_model="m")
    )
    assert isinstance(client, OpenAICompatibleClient)
    assert client.base_url == PRESET_URLS[provider]
    assert client.model == "m"


def test_factory_base_url_override():
    client = get_llm_client(
        settings(
            llm_provider="openai",
            llm_api_key="k",
            llm_model="llama3",
            llm_base_url="http://ollama:11434/v1",
        )
    )
    assert client.base_url == "http://ollama:11434/v1"


def test_factory_anthropic_default_model():
    client = get_llm_client(
        settings(llm_provider="anthropic", llm_api_key="k")
    )
    assert isinstance(client, AnthropicClient)
    assert client.model == DEFAULT_MODEL


def test_unknown_provider_rejected():
    with pytest.raises(ValidationError):
        settings(llm_provider="gemini")


def test_provider_is_case_insensitive():
    assert settings(llm_provider=" OpenRouter ").llm_provider == "openrouter"


class Recorder:
    """Заглушка метода SDK: запоминает аргументы, отдаёт ответ."""

    def __init__(self, result=None, error=None):
        self.result, self.error, self.kwargs = result, error, None

    async def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result


def openai_client(recorder) -> OpenAICompatibleClient:
    client = OpenAICompatibleClient("k", "m", "http://x", 5)
    client._client = SimpleNamespace(
        chat=SimpleNamespace(completions=recorder)
    )
    return client


def openai_response(text):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))]
    )


async def test_openai_success():
    recorder = Recorder(openai_response("  Совет 1\nСовет 2 "))
    assert (
        await openai_client(recorder).generate_advice("сводка")
        == "Совет 1\nСовет 2"
    )
    assert recorder.kwargs["model"] == "m"
    assert recorder.kwargs["messages"][0] == {
        "role": "system",
        "content": SYSTEM_PROMPT,
    }
    assert recorder.kwargs["messages"][1]["content"] == "сводка"


@pytest.mark.parametrize(
    "response",
    [openai_response(""), openai_response(None), SimpleNamespace(choices=[])],
)
async def test_openai_empty_response(response):
    with pytest.raises(LLMError):
        await openai_client(Recorder(response)).generate_advice("x")


async def test_openai_sdk_error():
    request = httpx.Request("POST", "http://x")
    error = openai.APIConnectionError(request=request)
    with pytest.raises(LLMError):
        await openai_client(Recorder(error=error)).generate_advice("x")


def anthropic_client(recorder) -> AnthropicClient:
    client = AnthropicClient("k", "", 5)
    client._client = SimpleNamespace(messages=recorder)
    return client


def anthropic_response(blocks, stop_reason="end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, content=blocks)


def text_block(text):
    return SimpleNamespace(type="text", text=text)


async def test_anthropic_success():
    recorder = Recorder(
        anthropic_response(
            [SimpleNamespace(type="thinking"), text_block("Совет")]
        )
    )
    assert (
        await anthropic_client(recorder).generate_advice("сводка") == "Совет"
    )
    assert recorder.kwargs["model"] == DEFAULT_MODEL
    assert recorder.kwargs["system"] == SYSTEM_PROMPT
    assert recorder.kwargs["messages"] == [
        {"role": "user", "content": "сводка"}
    ]


@pytest.mark.parametrize(
    "response",
    [
        anthropic_response([text_block("Совет")], stop_reason="refusal"),
        anthropic_response([text_block("  ")]),
        anthropic_response([]),
    ],
)
async def test_anthropic_refusal_and_empty(response):
    with pytest.raises(LLMError):
        await anthropic_client(Recorder(response)).generate_advice("x")


async def test_anthropic_sdk_error():
    request = httpx.Request("POST", "http://x")
    error = anthropic.APIConnectionError(request=request)
    with pytest.raises(LLMError):
        await anthropic_client(Recorder(error=error)).generate_advice("x")
