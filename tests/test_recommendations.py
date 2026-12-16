import asyncio
import datetime as dt

from app.core.config import get_settings
from app.services.llm.base import LLMClient, LLMError
from tests.conftest import add_transaction

URL = "/api/v1/analytics/recommendations"


class FakeLLM(LLMClient):
    def __init__(self, answer="Совет от модели", error=None, delay=0.0):
        self.answer, self.error, self.delay = answer, error, delay
        self.prompts: list[str] = []

    async def generate_advice(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.answer


def today() -> str:
    return dt.date.today().isoformat()


async def test_no_data(client, user_headers):
    response = await client.get(URL, headers=user_headers)
    assert response.status_code == 200
    body = response.json()
    assert [r["code"] for r in body["recommendations"]] == ["no_data"]
    assert body["source"] == "rules"
    assert body["period_start"] == dt.date.today().replace(day=1).isoformat()


async def test_overspending(client, user_headers):
    await add_transaction(
        client, user_headers, amount="1000", day=today(), category="Зарплата"
    )
    await add_transaction(client, user_headers, amount="1500", day=today())
    body = (await client.get(URL, headers=user_headers)).json()
    first = body["recommendations"][0]
    assert (first["code"], first["severity"]) == ("overspending", "critical")
    assert body["metrics"]["balance"] == "-500.00"
    assert first["message"] in body["advice_text"]


async def test_large_expense_detected(client, user_headers):
    for _ in range(5):
        await add_transaction(client, user_headers, amount="100", day=today())
    await add_transaction(
        client, user_headers, amount="5000", day=today(), title="Ноутбук"
    )
    body = (await client.get(URL, headers=user_headers)).json()
    assert "large_expense" in [r["code"] for r in body["recommendations"]]


async def test_llm_advice_and_cache(app, client, user_headers):
    llm = FakeLLM()
    app.state.llm = llm
    await add_transaction(
        client,
        user_headers,
        amount="100",
        day=today(),
        title="Секретная покупка",
    )

    body = (await client.get(URL, headers=user_headers)).json()
    assert (body["source"], body["advice_text"]) == ("llm", "Совет от модели")
    # правила считаются всегда
    assert body["recommendations"]

    again = (await client.get(URL, headers=user_headers)).json()
    assert again["source"] == "llm"
    assert len(llm.prompts) == 1  # второй ответ взят из кэша Redis

    # в модель уходят только агрегаты
    prompt = llm.prompts[0]
    assert "alice" not in prompt and "Секретная покупка" not in prompt
    assert "100.00" in prompt


async def test_llm_not_called_without_data(app, client, user_headers):
    llm = FakeLLM()
    app.state.llm = llm
    body = (await client.get(URL, headers=user_headers)).json()
    assert body["source"] == "rules"
    assert llm.prompts == []


async def test_llm_error_falls_back_to_rules(app, client, user_headers):
    app.state.llm = FakeLLM(error=LLMError("boom"))
    await add_transaction(client, user_headers, amount="100", day=today())
    response = await client.get(URL, headers=user_headers)
    assert response.status_code == 200
    assert response.json()["source"] == "rules"


async def test_llm_timeout_falls_back_to_rules(
    app, client, user_headers, monkeypatch
):
    monkeypatch.setattr(get_settings(), "llm_timeout_seconds", 0.05)
    app.state.llm = FakeLLM(delay=1)
    await add_transaction(client, user_headers, amount="100", day=today())
    body = (await client.get(URL, headers=user_headers)).json()
    assert body["source"] == "rules"


async def test_requires_auth(client):
    assert (await client.get(URL)).status_code == 401
