"""Граничные значения id, сумм и страниц.

На выход за пределы БД API отвечает 422, а не 500.
"""

import json

import pytest
from sqlalchemy.exc import DataError

from app.main import data_error_handler
from app.schemas.common import MAX_ID
from tests.conftest import category_id

API = "/api/v1"
TOO_BIG = MAX_ID + 1


@pytest.mark.parametrize("bad_id", [0, -1, TOO_BIG, 2**40])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        # тела корректные, чтобы 422 было именно из-за id
        ("get", "/transactions/{id}", None),
        ("patch", "/transactions/{id}", {"title": "x"}),
        ("delete", "/transactions/{id}", None),
        ("patch", "/categories/{id}", {"name": "x"}),
        ("delete", "/categories/{id}", None),
        ("get", "/groups/{id}", None),
        ("patch", "/groups/{id}", {"name": "x"}),
        ("delete", "/groups/{id}", None),
        ("post", "/groups/{id}/members", {"login": "bob"}),
        ("delete", "/groups/1/members/{id}", None),
        ("get", "/groups/{id}/analytics", None),
        ("get", "/regular-payments/{id}", None),
        ("patch", "/regular-payments/{id}", {"title": "x"}),
        ("delete", "/regular-payments/{id}", None),
        ("post", "/notifications/{id}/read", None),
    ],
)
async def test_path_id_out_of_range(
    client, user_headers, method, path, body, bad_id
):
    url = API + path.format(id=bad_id)
    response = await client.request(
        method, url, json=body, headers=user_headers
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][0] == "path"


async def test_max_id_is_valid(client, user_headers):
    # граница допустима: записи нет, поэтому 404, а не 422
    response = await client.get(
        f"{API}/transactions/{MAX_ID}", headers=user_headers
    )
    assert response.status_code == 404


@pytest.mark.parametrize("field", ["category_id", "group_id"])
async def test_transaction_body_id_out_of_range(client, user_headers, field):
    body = {
        "title": "Покупка",
        "amount": "10",
        "date": "2026-03-10",
        "category_id": await category_id(client, user_headers, "Продукты"),
    }
    body[field] = TOO_BIG
    response = await client.post(
        f"{API}/transactions", json=body, headers=user_headers
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]


async def test_regular_payment_category_out_of_range(client, user_headers):
    body = {
        "title": "Интернет",
        "amount": "500",
        "category_id": TOO_BIG,
        "period": "monthly",
        "next_date": "2999-01-01",
    }
    response = await client.post(
        f"{API}/regular-payments", json=body, headers=user_headers
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"category_id": TOO_BIG},
        {"group_id": TOO_BIG},
        {"category_id": 0},
        {"max_amount": "1e30"},
        {"min_amount": "-1"},
        {"min_amount": "0.001"},
        {"page": 1_000_001},
    ],
)
async def test_list_filters_out_of_range(client, user_headers, params):
    response = await client.get(
        f"{API}/transactions", params=params, headers=user_headers
    )
    assert response.status_code == 422


async def test_amount_filter_at_column_limit(client, user_headers):
    params = {"min_amount": "0", "max_amount": "9999999999.99"}
    response = await client.get(
        f"{API}/transactions", params=params, headers=user_headers
    )
    assert response.status_code == 200


async def test_export_filters_out_of_range(client, user_headers):
    params = {"group_id": TOO_BIG}
    response = await client.get(
        f"{API}/transactions/export", params=params, headers=user_headers
    )
    assert response.status_code == 422


async def test_data_error_becomes_422():
    # страховка: значение прошло схему, но база его отвергла
    error = DataError("select 1", {}, Exception("value out of int32 range"))
    response = await data_error_handler(None, error)
    assert response.status_code == 422
    assert json.loads(response.body) == {"detail": "Invalid input data"}
