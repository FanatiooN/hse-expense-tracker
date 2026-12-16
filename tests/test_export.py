import csv
import io

from openpyxl import load_workbook

from tests.conftest import add_transaction

URL = "/api/v1/transactions/export"


async def _seed(client, headers):
    await add_transaction(
        client, headers, amount="100", day="2026-03-01", title="Хлеб"
    )
    await add_transaction(
        client, headers, amount="200", day="2026-03-02", category="Транспорт"
    )
    await add_transaction(
        client, headers, amount="5000", day="2026-03-03", category="Зарплата"
    )


async def test_export_csv(client, user_headers):
    await _seed(client, user_headers)
    response = await client.get(URL, headers=user_headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert (
        'filename="transactions.csv"'
        in response.headers["content-disposition"]
    )

    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows[0] == ["date", "title", "kind", "category", "amount"]
    assert len(rows) == 4
    assert ["2026-03-01", "Хлеб", "expense", "Продукты", "100.00"] in rows


async def test_export_with_filter(client, user_headers):
    await _seed(client, user_headers)
    response = await client.get(
        URL, params={"kind": "income"}, headers=user_headers
    )
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert len(rows) == 2
    assert rows[1][2] == "income"


async def test_export_xlsx(client, user_headers):
    await _seed(client, user_headers)
    response = await client.get(
        URL, params={"format": "xlsx"}, headers=user_headers
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    sheet = load_workbook(io.BytesIO(response.content)).active
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0] == ("date", "title", "kind", "category", "amount")
    assert len(rows) == 4
    assert 5000 in [r[4] for r in rows[1:]]


async def test_export_empty(client, user_headers):
    response = await client.get(URL, headers=user_headers)
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows == [["date", "title", "kind", "category", "amount"]]


async def test_export_bad_format(client, user_headers):
    response = await client.get(
        URL, params={"format": "pdf"}, headers=user_headers
    )
    assert response.status_code == 422


async def test_export_requires_auth(client):
    assert (await client.get(URL)).status_code == 401
