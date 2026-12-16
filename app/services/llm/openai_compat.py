"""Клиент OpenAI и совместимых API (OpenRouter, Ollama, LM Studio)."""

import openai
from openai import AsyncOpenAI

from app.services.llm.base import SYSTEM_PROMPT, LLMClient, LLMError


class OpenAICompatibleClient(LLMClient):
    def __init__(
        self, api_key: str, model: str, base_url: str, timeout: float
    ) -> None:
        self.model = model
        self.base_url = base_url
        self._client = AsyncOpenAI(
            api_key=api_key, base_url=base_url, timeout=timeout, max_retries=1
        )

    async def generate_advice(self, prompt: str) -> str:
        try:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
        except openai.OpenAIError as exc:
            raise LLMError(str(exc)) from exc
        text = ""
        if response.choices:
            text = (response.choices[0].message.content or "").strip()
        if not text:
            raise LLMError("Empty response")
        return text
