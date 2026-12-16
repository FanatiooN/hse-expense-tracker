import pytest

from app.services import categories

URL = "/api/v1/categories"


async def test_list_system_categories(client, user_headers):
    response = await client.get(URL, headers=user_headers)
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 15
    assert all(c["is_system"] for c in items)

    incomes = await client.get(
        URL, params={"kind": "income"}, headers=user_headers
    )
    assert len(incomes.json()) == 5


async def test_list_bad_kind(client, user_headers):
    response = await client.get(
        URL, params={"kind": "bad"}, headers=user_headers
    )
    assert response.status_code == 422


async def test_create_own_category_is_private(
    client, user_headers, other_headers
):
    response = await client.post(
        URL, json={"name": "Хобби", "kind": "expense"}, headers=user_headers
    )
    assert response.status_code == 201
    assert response.json()["is_system"] is False

    alice = await client.get(URL, headers=user_headers)
    bob = await client.get(URL, headers=other_headers)
    assert len(alice.json()) == 16
    # своя категория идёт после системных
    assert alice.json()[-1]["name"] == "Хобби"
    assert len(bob.json()) == 15


async def test_create_duplicates(client, user_headers):
    body = {"name": "Хобби", "kind": "expense"}
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 201
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 409
    other_kind = await client.post(
        URL, json={"name": "Хобби", "kind": "income"}, headers=user_headers
    )
    assert other_kind.status_code == 201
    # повтор системного имени или своего в другом регистре дал бы два
    # одинаковых пункта
    same_as_system = await client.post(
        URL, json={"name": "Продукты", "kind": "expense"}, headers=user_headers
    )
    assert same_as_system.status_code == 409
    other_case = await client.post(
        URL, json={"name": "хобби", "kind": "expense"}, headers=user_headers
    )
    assert other_case.status_code == 409
    # системное имя с другим типом не мешает: «Продукты» как доход —
    # отдельный пункт
    system_name_other_kind = await client.post(
        URL, json={"name": "Продукты", "kind": "income"}, headers=user_headers
    )
    assert system_name_other_kind.status_code == 201


@pytest.mark.parametrize(
    "body",
    [
        {"name": "", "kind": "expense"},
        {"name": "x" * 65, "kind": "expense"},
        {"name": "x"},
    ],
)
async def test_create_validation(client, user_headers, body):
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 422


async def _system_id(client, headers, name="Продукты") -> int:
    items = (await client.get(URL, headers=headers)).json()
    return next(c["id"] for c in items if c["name"] == name)


async def test_update_category(client, user_headers, other_headers):
    created = await client.post(
        URL, json={"name": "Хобби", "kind": "expense"}, headers=user_headers
    )
    cid = created.json()["id"]
    await client.post(
        URL, json={"name": "Спорт", "kind": "expense"}, headers=user_headers
    )

    ok = await client.patch(
        f"{URL}/{cid}", json={"name": "Увлечения"}, headers=user_headers
    )
    assert ok.status_code == 200
    assert ok.json()["name"] == "Увлечения"

    dup = await client.patch(
        f"{URL}/{cid}", json={"name": "Спорт"}, headers=user_headers
    )
    assert dup.status_code == 409
    system_dup = await client.patch(
        f"{URL}/{cid}", json={"name": "продукты"}, headers=user_headers
    )
    assert system_dup.status_code == 409
    # смена регистра у самой категории — не конфликт
    same = await client.patch(
        f"{URL}/{cid}", json={"name": "увлечения"}, headers=user_headers
    )
    assert same.status_code == 200

    foreign = await client.patch(
        f"{URL}/{cid}", json={"name": "X"}, headers=other_headers
    )
    assert foreign.status_code == 404

    system_id = await _system_id(client, user_headers)
    system = await client.patch(
        f"{URL}/{system_id}", json={"name": "X"}, headers=user_headers
    )
    assert system.status_code == 403


async def test_delete_category(client, user_headers, other_headers):
    created = await client.post(
        URL, json={"name": "Хобби", "kind": "expense"}, headers=user_headers
    )
    cid = created.json()["id"]

    assert (
        await client.delete(f"{URL}/{cid}", headers=other_headers)
    ).status_code == 404
    assert (
        await client.delete(f"{URL}/{cid}", headers=user_headers)
    ).status_code == 204
    assert (
        await client.delete(f"{URL}/{cid}", headers=user_headers)
    ).status_code == 404

    system_id = await _system_id(client, user_headers)
    assert (
        await client.delete(f"{URL}/{system_id}", headers=user_headers)
    ).status_code == 403


async def test_requires_auth(client):
    assert (await client.get(URL)).status_code == 401


async def test_duplicate_race_still_conflicts(
    client, user_headers, monkeypatch
):
    # два одновременных запроса оба проходят проверку имени; второй
    # ловит уникальный индекс
    async def skip_check(*args, **kwargs):
        return None

    monkeypatch.setattr(categories, "_check_name_free", skip_check)
    body = {"name": "Хобби", "kind": "expense"}
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 201
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 409
