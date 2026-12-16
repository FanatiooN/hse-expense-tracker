"""Клиент для API Anthropic."""

import anthropic
from anthropic import AsyncAnthropic

from app.services.llm.base import SYSTEM_PROMPT, LLMClient, LLMError

DEFAULT_MODEL = "claude-opus-5-5"


class AnthropicClient(LLMClient):
    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        self.model = model or DEFAULT_MODEL
        self._client = AsyncAnthropic(
            api_key=api_key, timeout=timeout, max_retries=1
        )

    async def generate_advice(self, prompt: str) -> str:
        try:
            message = await self._client.messages.create(
                model=self.model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                # советы короткие, глубокое рассуждение не нужно
                output_config={"effort": "low"},
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.AnthropicError as exc:
            raise LLMError(str(exc)) from exc
        # при отказе модели вернём советы по правилам
        if message.stop_reason == "refusal":
            raise LLMError("Model refused to answer")
        text = "".join(
            block.text for block in message.content if block.type == "text"
        ).strip()
        if not text:
            raise LLMError("Empty response")
        return text
