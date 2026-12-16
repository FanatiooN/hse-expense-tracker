import pytest

from tests.conftest import register_and_login

URL = "/api/v1/groups"


async def _create(client, headers, name="Семья") -> dict:
    response = await client.post(URL, json={"name": name}, headers=headers)
    assert response.status_code == 201
    return response.json()


async def _bob_id(client, other_headers) -> int:
    return (
        await client.get("/api/v1/users/me", headers=other_headers)
    ).json()["id"]


async def test_create_group(client, user_headers):
    group = await _create(client, user_headers)
    assert group["name"] == "Семья"
    assert [(m["login"], m["role"]) for m in group["members"]] == [
        ("alice", "owner")
    ]


@pytest.mark.parametrize("name", ["", "   ", "x" * 65])
async def test_create_validation(client, user_headers, name):
    response = await client.post(
        URL, json={"name": name}, headers=user_headers
    )
    assert response.status_code == 422


async def test_list_only_own_groups(client, user_headers, other_headers):
    await _create(client, user_headers)
    assert len((await client.get(URL, headers=user_headers)).json()) == 1
    assert (await client.get(URL, headers=other_headers)).json() == []


async def test_get_group_access(client, user_headers, other_headers):
    group = await _create(client, user_headers)
    url = f"{URL}/{group['id']}"
    assert (await client.get(url, headers=other_headers)).status_code == 404
    await client.post(
        f"{url}/members", json={"login": "bob"}, headers=user_headers
    )
    response = await client.get(url, headers=other_headers)
    assert response.status_code == 200
    assert {m["login"] for m in response.json()["members"]} == {"alice", "bob"}


async def test_get_missing_group(client, user_headers):
    assert (
        await client.get(f"{URL}/999", headers=user_headers)
    ).status_code == 404


async def test_update_group(client, user_headers, other_headers):
    group = await _create(client, user_headers)
    url = f"{URL}/{group['id']}"
    assert (
        await client.patch(url, json={"name": "X"}, headers=other_headers)
    ).status_code == 404

    await client.post(
        f"{url}/members", json={"login": "bob"}, headers=user_headers
    )
    assert (
        await client.patch(url, json={"name": "X"}, headers=other_headers)
    ).status_code == 403

    response = await client.patch(
        url, json={"name": "Дом"}, headers=user_headers
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Дом"


async def test_add_member(client, user_headers, other_headers):
    group = await _create(client, user_headers)
    url = f"{URL}/{group['id']}/members"

    response = await client.post(
        url, json={"login": "bob"}, headers=user_headers
    )
    assert response.status_code == 201
    assert len(response.json()["members"]) == 2

    again = await client.post(url, json={"login": "bob"}, headers=user_headers)
    assert again.status_code == 409
    missing = await client.post(
        url, json={"login": "nobody"}, headers=user_headers
    )
    assert missing.status_code == 404

    await register_and_login(client, "carol")
    by_member = await client.post(
        url, json={"login": "carol"}, headers=other_headers
    )
    assert by_member.status_code == 403


async def test_remove_members(client, user_headers, other_headers):
    group = await _create(client, user_headers)
    gid = group["id"]
    bob_id = await _bob_id(client, other_headers)
    alice_id = group["members"][0]["user_id"]
    carol_headers = await register_and_login(client, "carol")
    for login in ("bob", "carol"):
        await client.post(
            f"{URL}/{gid}/members", json={"login": login}, headers=user_headers
        )

    # участник не может исключить другого
    forbidden = await client.delete(
        f"{URL}/{gid}/members/{bob_id}", headers=carol_headers
    )
    assert forbidden.status_code == 403
    # владелец не может выйти
    owner_leave = await client.delete(
        f"{URL}/{gid}/members/{alice_id}", headers=user_headers
    )
    assert owner_leave.status_code == 409
    # владелец исключает bob
    kick = await client.delete(
        f"{URL}/{gid}/members/{bob_id}", headers=user_headers
    )
    assert kick.status_code == 204
    again = await client.delete(
        f"{URL}/{gid}/members/{bob_id}", headers=user_headers
    )
    assert again.status_code == 404
    # bob больше не видит группу
    assert (
        await client.get(f"{URL}/{gid}", headers=other_headers)
    ).status_code == 404

    # carol выходит сама
    carol_id = (
        await client.get("/api/v1/users/me", headers=carol_headers)
    ).json()["id"]
    leave = await client.delete(
        f"{URL}/{gid}/members/{carol_id}", headers=carol_headers
    )
    assert leave.status_code == 204


async def test_remove_member_from_foreign_group(
    client, user_headers, other_headers
):
    group = await _create(client, user_headers)
    bob_id = await _bob_id(client, other_headers)
    response = await client.delete(
        f"{URL}/{group['id']}/members/{bob_id}", headers=other_headers
    )
    assert response.status_code == 404


async def test_delete_group(client, user_headers, other_headers):
    group = await _create(client, user_headers)
    url = f"{URL}/{group['id']}"
    await client.post(
        f"{url}/members", json={"login": "bob"}, headers=user_headers
    )

    assert (await client.delete(url, headers=other_headers)).status_code == 403
    assert (await client.delete(url, headers=user_headers)).status_code == 204
    assert (await client.get(url, headers=user_headers)).status_code == 404
