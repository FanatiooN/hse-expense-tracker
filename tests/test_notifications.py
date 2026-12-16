import datetime as dt

import pytest

from app.db.session import session_maker
from app.worker import process_due_reminders
from tests.test_worker import FIRES_AT, create_payment

URL = "/api/v1/notifications"


@pytest.fixture
async def two_notes(client, user_headers, redis):
    """Два уведомления alice: о двух платежах на завтра."""
    await create_payment(client, user_headers)
    await create_payment(client, user_headers, period="weekly")
    assert await process_due_reminders(redis, session_maker, FIRES_AT) == 2
    return (await client.get(URL, headers=user_headers)).json()["items"]


async def test_list(client, user_headers, two_notes):
    data = (await client.get(URL, headers=user_headers)).json()
    assert data["total"] == 2
    assert all(not n["is_read"] for n in data["items"])
    ids = [n["id"] for n in data["items"]]
    assert ids == sorted(ids, reverse=True)
    assert dt.datetime.fromisoformat(data["items"][0]["created_at"])


async def test_mark_read(client, user_headers, two_notes):
    note_id = two_notes[0]["id"]
    response = await client.post(f"{URL}/{note_id}/read", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["is_read"] is True

    unread = (
        await client.get(URL, params={"is_read": False}, headers=user_headers)
    ).json()
    assert [n["id"] for n in unread["items"]] == [two_notes[1]["id"]]
    read = (
        await client.get(URL, params={"is_read": True}, headers=user_headers)
    ).json()
    assert [n["id"] for n in read["items"]] == [note_id]


async def test_mark_read_foreign_or_missing(
    client, user_headers, other_headers, two_notes
):
    note_id = two_notes[0]["id"]
    assert (
        await client.post(f"{URL}/{note_id}/read", headers=other_headers)
    ).status_code == 404
    assert (
        await client.post(f"{URL}/999999/read", headers=user_headers)
    ).status_code == 404


async def test_read_all(client, user_headers, other_headers, two_notes):
    assert (
        await client.post(f"{URL}/read-all", headers=other_headers)
    ).json() == {"updated": 0}
    assert (
        await client.post(f"{URL}/read-all", headers=user_headers)
    ).json() == {"updated": 2}
    unread = (
        await client.get(URL, params={"is_read": False}, headers=user_headers)
    ).json()
    assert unread["items"] == [] and unread["total"] == 0


async def test_other_user_sees_nothing(client, other_headers, two_notes):
    assert (await client.get(URL, headers=other_headers)).json()["total"] == 0


async def test_deleting_payment_keeps_notification(
    client, user_headers, two_notes
):
    payments = (
        await client.get("/api/v1/regular-payments", headers=user_headers)
    ).json()
    for p in payments["items"]:
        await client.delete(
            f"/api/v1/regular-payments/{p['id']}", headers=user_headers
        )
    data = (await client.get(URL, headers=user_headers)).json()
    assert data["total"] == 2
    assert all(n["regular_payment_id"] is None for n in data["items"])
