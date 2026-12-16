import pytest

from tests.conftest import add_transaction, category_id, create_shared_group

URL = "/api/v1/transactions"


async def test_create_transaction(client, user_headers):
    tx = await add_transaction(client, user_headers, amount="150.5")
    assert tx["kind"] == "expense"
    assert tx["amount"] == "150.50"
    assert tx["category"]["name"] == "Продукты"
    assert tx["group_id"] is None

    income = await add_transaction(client, user_headers, category="Зарплата")
    assert income["kind"] == "income"


@pytest.mark.parametrize(
    "patch",
    [
        {"amount": "0"},
        {"amount": "-1"},
        {"amount": "1.234"},
        {"amount": "10000000000"},
        {"amount": "abc"},
        {"title": ""},
        {"title": "x" * 129},
        {"date": "2026-13-01"},
    ],
)
async def test_create_validation(client, user_headers, patch):
    body = {
        "title": "Покупка",
        "amount": "10",
        "date": "2026-03-10",
        "category_id": await category_id(client, user_headers, "Продукты"),
    }
    response = await client.post(URL, json=body | patch, headers=user_headers)
    assert response.status_code == 422


async def test_create_with_foreign_category(
    client, user_headers, other_headers
):
    own = await client.post(
        "/api/v1/categories",
        json={"name": "Хобби", "kind": "expense"},
        headers=user_headers,
    )
    body = {
        "title": "x",
        "amount": "10",
        "date": "2026-03-10",
        "category_id": own.json()["id"],
    }
    assert (
        await client.post(URL, json=body, headers=other_headers)
    ).status_code == 404
    body["category_id"] = 99999
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 404


async def test_group_transaction_access(client, user_headers, other_headers):
    gid = await create_shared_group(client, user_headers, "bob")
    tx = await add_transaction(client, user_headers, group_id=gid)
    assert tx["group_id"] == gid

    # участник группы видит общую транзакцию, но изменить её не может
    assert (
        await client.get(f"{URL}/{tx['id']}", headers=other_headers)
    ).status_code == 200
    patch = await client.patch(
        f"{URL}/{tx['id']}", json={"title": "x"}, headers=other_headers
    )
    assert patch.status_code == 404


async def test_group_transaction_requires_membership(
    client, user_headers, other_headers
):
    gid = await create_shared_group(client, user_headers, "carol-not-exists")
    body = {
        "title": "x",
        "amount": "10",
        "date": "2026-03-10",
        "category_id": await category_id(client, other_headers, "Продукты"),
        "group_id": gid,
    }
    assert (
        await client.post(URL, json=body, headers=other_headers)
    ).status_code == 404


async def test_get_foreign_personal_transaction(
    client, user_headers, other_headers
):
    tx = await add_transaction(client, user_headers)
    assert (
        await client.get(f"{URL}/{tx['id']}", headers=user_headers)
    ).status_code == 200
    assert (
        await client.get(f"{URL}/{tx['id']}", headers=other_headers)
    ).status_code == 404
    assert (
        await client.get(f"{URL}/99999", headers=user_headers)
    ).status_code == 404


async def test_update_transaction(client, user_headers):
    tx = await add_transaction(client, user_headers)
    salary = await category_id(client, user_headers, "Зарплата")
    response = await client.patch(
        f"{URL}/{tx['id']}",
        json={"amount": "99.9", "category_id": salary, "title": "Аванс"},
        headers=user_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert (body["amount"], body["kind"], body["title"]) == (
        "99.90",
        "income",
        "Аванс",
    )


@pytest.mark.parametrize(
    "body", [{}, {"title": None}, {"amount": "0"}, {"category_id": 99999}]
)
async def test_update_invalid(client, user_headers, body):
    tx = await add_transaction(client, user_headers)
    response = await client.patch(
        f"{URL}/{tx['id']}", json=body, headers=user_headers
    )
    assert response.status_code in (404, 422)
    expected = 404 if body.get("category_id") else 422
    assert response.status_code == expected


async def test_delete_transaction(client, user_headers, other_headers):
    tx = await add_transaction(client, user_headers)
    url = f"{URL}/{tx['id']}"
    assert (await client.delete(url, headers=other_headers)).status_code == 404
    assert (await client.delete(url, headers=user_headers)).status_code == 204
    assert (await client.get(url, headers=user_headers)).status_code == 404


async def test_pagination(client, user_headers):
    for i in range(25):
        await add_transaction(client, user_headers, amount=str(i + 1))

    first = (
        await client.get(URL, params={"size": 10}, headers=user_headers)
    ).json()
    assert (first["total"], len(first["items"]), first["page"]) == (25, 10, 1)
    third = (
        await client.get(
            URL, params={"size": 10, "page": 3}, headers=user_headers
        )
    ).json()
    assert len(third["items"]) == 5
    beyond = (
        await client.get(
            URL, params={"size": 10, "page": 4}, headers=user_headers
        )
    ).json()
    assert beyond["items"] == [] and beyond["total"] == 25

    # страницы не пересекаются
    ids = set()
    for page in (1, 2, 3):
        data = (
            await client.get(
                URL, params={"size": 10, "page": page}, headers=user_headers
            )
        ).json()
        ids |= {t["id"] for t in data["items"]}
    assert len(ids) == 25


@pytest.mark.parametrize(
    "params",
    [
        {"size": 101},
        {"size": 0},
        {"page": 0},
        {"sort": "bad"},
        {"kind": "bad"},
        {"date_from": "2026-03-10", "date_to": "2026-03-01"},
        {"min_amount": "10", "max_amount": "1"},
    ],
)
async def test_list_validation(client, user_headers, params):
    assert (
        await client.get(URL, params=params, headers=user_headers)
    ).status_code == 422


async def test_filters(client, user_headers):
    h = user_headers
    await add_transaction(client, h, amount="100", day="2026-03-01")
    await add_transaction(
        client,
        user_headers,
        amount="200",
        day="2026-03-10",
        category="Транспорт",
    )
    await add_transaction(
        client,
        user_headers,
        amount="5000",
        day="2026-03-20",
        category="Зарплата",
    )

    async def amounts(**params) -> list[str]:
        data = (
            await client.get(URL, params=params, headers=user_headers)
        ).json()
        return sorted(t["amount"] for t in data["items"])

    assert await amounts(kind="income") == ["5000.00"]
    assert await amounts(kind="expense") == ["100.00", "200.00"]
    transport = await category_id(client, user_headers, "Транспорт")
    assert await amounts(category_id=transport) == ["200.00"]
    assert await amounts(date_from="2026-03-10", date_to="2026-03-10") == [
        "200.00"
    ]
    assert await amounts(date_from="2026-03-05") == ["200.00", "5000.00"]
    assert await amounts(date_to="2026-03-05") == ["100.00"]
    assert await amounts(min_amount="150", max_amount="300") == ["200.00"]


async def test_sorting(client, user_headers):
    h = user_headers
    await add_transaction(
        client,
        user_headers,
        amount="300",
        day="2026-03-01",
        category="Транспорт",
    )
    await add_transaction(client, h, amount="100", day="2026-03-03")
    await add_transaction(
        client,
        user_headers,
        amount="200",
        day="2026-03-02",
        category="Здоровье",
    )

    async def order(sort: str, field: str) -> list:
        data = (
            await client.get(URL, params={"sort": sort}, headers=user_headers)
        ).json()
        return [
            t[field] if field != "category" else t["category"]["name"]
            for t in data["items"]
        ]

    assert await order("-date", "date") == [
        "2026-03-03",
        "2026-03-02",
        "2026-03-01",
    ]
    assert await order("date", "date") == [
        "2026-03-01",
        "2026-03-02",
        "2026-03-03",
    ]
    assert await order("amount", "amount") == ["100.00", "200.00", "300.00"]
    assert await order("-amount", "amount") == ["300.00", "200.00", "100.00"]
    assert await order("category", "category") == [
        "Здоровье",
        "Продукты",
        "Транспорт",
    ]


async def test_personal_and_group_lists_are_separate(
    client, user_headers, other_headers
):
    gid = await create_shared_group(client, user_headers, "bob")
    await add_transaction(client, user_headers, amount="1")
    await add_transaction(client, user_headers, amount="2", group_id=gid)
    await add_transaction(client, other_headers, amount="3", group_id=gid)

    personal = (await client.get(URL, headers=user_headers)).json()
    assert [t["amount"] for t in personal["items"]] == ["1.00"]

    shared = (
        await client.get(URL, params={"group_id": gid}, headers=other_headers)
    ).json()
    assert sorted(t["amount"] for t in shared["items"]) == ["2.00", "3.00"]


async def test_foreign_group_list(client, user_headers, other_headers):
    gid = (
        await client.post(
            "/api/v1/groups", json={"name": "A"}, headers=user_headers
        )
    ).json()
    response = await client.get(
        URL, params={"group_id": gid["id"]}, headers=other_headers
    )
    assert response.status_code == 404


async def test_category_in_use_cannot_be_deleted(client, user_headers):
    own = await client.post(
        "/api/v1/categories",
        json={"name": "Хобби", "kind": "expense"},
        headers=user_headers,
    )
    await add_transaction(client, user_headers, category="Хобби")
    response = await client.delete(
        f"/api/v1/categories/{own.json()['id']}", headers=user_headers
    )
    assert response.status_code == 409


async def test_group_deletion_removes_shared_transactions(
    client, user_headers, other_headers
):
    gid = await create_shared_group(client, user_headers, "bob")
    tx = await add_transaction(client, other_headers, group_id=gid)
    await client.delete(f"/api/v1/groups/{gid}", headers=user_headers)
    assert (
        await client.get(f"{URL}/{tx['id']}", headers=other_headers)
    ).status_code == 404
