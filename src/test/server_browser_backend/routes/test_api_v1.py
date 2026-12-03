from datetime import datetime
import json

import pytest
from fastapi.testclient import TestClient

from server_browser_backend.routes.shared import ADMIN_KEY_HEADER, KEY_HEADER
from server_browser_backend.server_list import ServerList
from ipaddress import ip_network

from . import prepare_test_state

test_ports = {"game": 1234, "ping": 1235, "a2s": 1236}

test_mods = [
    {
        "organization": "Active mod",
        "name": "Test Mod",
        "version": "1.0.0",
        "active": True,
    },
    {
        "organization": "Inactive mod",
        "name": "Test Mod 2",
        "version": "1.0.0",
        "active": False,
    }
]

test_server_json = {
    "name": "Test Server",
    "description": "Test Description",
    "ports": test_ports,
    "player_count": 0,
    "max_players": 100,
    "current_map": "Test Map",
    "mods": test_mods
}


def test_registration_capacity_returns_429_without_evicting_existing_servers(app_factory):
    app = app_factory(server_list=ServerList(max_servers=2, max_servers_per_ip=1))
    with TestClient(app, client=("192.0.2.1", 1234)) as client:
        first = client.post("/api/v1/servers", json=test_server_json)
        assert first.status_code == 201
        assert client.post("/api/v1/servers", json=test_server_json).status_code == 429
        # An untrusted peer cannot evade its quota using a forged source header.
        assert client.post("/api/v1/servers", json=test_server_json, headers={"X-Forwarded-For": "192.0.2.2"}).status_code == 429
    with TestClient(app, client=("192.0.2.2", 1234)) as client:
        assert client.post("/api/v1/servers", json=test_server_json).status_code == 201
    with TestClient(app, client=("192.0.2.3", 1234)) as client:
        response = client.post("/api/v1/servers", json=test_server_json)
        assert response.status_code == 429
        assert response.json()["status"] == "registration_capacity"
    assert app.browser_api.server_list.exists(first.json()["server"]["unique_id"])


@pytest.mark.parametrize("field,limit", [("name", 256), ("description", 4096), ("current_map", 256)])
def test_registration_text_limits_are_enforced_by_contract(client, browser, field, limit):
    body = {**test_server_json, field: "x" * limit}
    assert client.post("/api/v1/servers", json=body).status_code == 201
    body[field] += "x"
    assert client.post("/api/v1/servers", json=body).status_code == 400
    assert len(browser.server_list.get_all()) == 1


@pytest.mark.parametrize("field,limit", [("name", 128), ("organization", 128), ("version", 64)])
def test_mod_text_limits_are_enforced_on_registration_and_update(client, browser, field, limit):
    mod = {**test_mods[0], field: "x" * limit}
    body = {**test_server_json, "mods": [mod]}
    registration = client.post("/api/v1/servers", json=body)
    assert registration.status_code == 201
    server_id = registration.json()["server"]["unique_id"]
    original = browser.server_list.get(server_id)
    oversized = {**mod, field: "x" * (limit + 1)}
    assert client.post("/api/v1/servers", json={**body, "mods": [oversized]}).status_code == 400
    response = client.put(f"/api/v1/servers/{server_id}", json={**body, "mods": [oversized]}, headers={KEY_HEADER: registration.json()["key"]})
    assert response.status_code == 400
    assert browser.server_list.get(server_id) == original


def test_registration_and_update_cannot_persist_oversized_mod_lists(client, browser):
    body = {**test_server_json, "mods": [test_mods[0]] * 64}
    registration = client.post("/api/v1/servers", json=body)
    assert registration.status_code == 201
    server_id = registration.json()["server"]["unique_id"]
    original = browser.server_list.get(server_id)
    body["mods"].append(test_mods[0])
    assert client.post("/api/v1/servers", json=body).status_code == 400
    assert client.put(f"/api/v1/servers/{server_id}", json=body, headers={KEY_HEADER: registration.json()["key"]}).status_code == 400
    assert browser.server_list.get(server_id) == original


def test_update_cannot_persist_an_oversized_map(client, browser):
    registration = client.post("/api/v1/servers", json=test_server_json).json()
    server_id = registration["server"]["unique_id"]
    original = browser.server_list.get(server_id)
    response = client.put(f"/api/v1/servers/{server_id}", json={**test_server_json, "current_map": "x" * 257}, headers={KEY_HEADER: registration["key"]})
    assert response.status_code == 400
    assert browser.server_list.get(server_id) == original


@pytest.mark.parametrize("field", ["player_count", "max_players"])
@pytest.mark.parametrize("value", [-1, 1025, 2**31 - 1])
def test_player_count_limits_reject_registration_and_update(client, browser, field, value):
    rejected = client.post("/api/v1/servers", json={**test_server_json, field: value})
    assert rejected.status_code == 400
    assert browser.server_list.get_all() == []
    registration = client.post("/api/v1/servers", json=test_server_json).json()
    server_id = registration["server"]["unique_id"]
    original = browser.server_list.get(server_id)
    rejected = client.put(f"/api/v1/servers/{server_id}", json={**test_server_json, field: value}, headers={KEY_HEADER: registration["key"]})
    assert rejected.status_code == 400
    assert browser.server_list.get(server_id) == original


@pytest.mark.parametrize("value", [0, 1024])
def test_player_count_boundaries_preserve_tbio_listing(client, value):
    registration = client.post("/api/v1/servers", json={**test_server_json, "player_count": value, "max_players": value})
    assert registration.status_code == 201
    listing = client.post("/api/tbio/GetCurrentGames")
    assert listing.status_code == 200
    game = listing.json()["Data"]["Games"][0]
    assert len(game["PlayerUserIds"]) == value


@pytest.mark.parametrize("invalid", [
    {"name": "\ud800"},
    {"description": "\udc00"},
    {"current_map": "\ud800"},
    {"mods": [{"name": "\ud800", "organization": "org", "version": "1"}]},
])
def test_invalid_unicode_cannot_poison_registered_listings(client, browser, invalid):
    body = json.dumps({**test_server_json, **invalid})
    response = client.post("/api/v1/servers", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert browser.server_list.get_all() == []
    assert client.get("/api/v1/servers").status_code == 200


def test_invalid_unicode_update_cannot_poison_existing_listings(client, browser):
    registration = client.post("/api/v1/servers", json=test_server_json).json()
    server_id = registration["server"]["unique_id"]
    original = browser.server_list.get(server_id)
    body = json.dumps({**test_server_json, "current_map": "\ud800"})
    response = client.put(f"/api/v1/servers/{server_id}", content=body, headers={KEY_HEADER: registration["key"], "Content-Type": "application/json"})
    assert response.status_code == 400
    assert browser.server_list.get(server_id) == original
    assert client.get("/api/v1/servers").status_code == 200


@pytest.mark.parametrize("escaped", [False, True])
def test_valid_unicode_metadata_round_trips(client, escaped):
    name = "Server \u00e9 \U0001f680"
    body = json.dumps({**test_server_json, "name": name}, ensure_ascii=escaped).encode("utf-8")
    response = client.post("/api/v1/servers", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 201
    assert response.json()["server"]["name"] == name
    assert client.get("/api/v1/servers").json()["servers"][0]["name"] == name


def test_register(client: TestClient, browser):
    response = client.post("/api/v1/servers", json=test_server_json)
    response_json = response.json()
    refresh_before = response_json["refresh_before"]

    assert response.status_code == 201
    assert "key" in response_json
    assert "server" in response_json
    assert "unique_id" in response_json["server"]
    assert browser.server_list.exists(response_json["server"]["unique_id"])
    assert [x.is_verified for x in browser.server_list.get_all()][0] == True
    assert refresh_before > datetime.now().timestamp()
    assert len(response_json["server"]["mods"]) == 2
    assert response_json["server"]["mods"][0]["active"] == True
    assert response_json["server"]["mods"][1]["active"] == False

def test_register_unauthorized(client: TestClient, browser, admin_key):
    prepare_test_state(browser, admin_key, verified_list=[])

    response = client.post("/api/v1/servers", json=test_server_json)

    assert response.status_code == 201
    assert [x.is_verified for x in browser.server_list.get_all()][0] == False


def test_register_invalid_local_ip(client: TestClient, browser):
    response = client.post(
        "/api/v1/servers", json={**test_server_json, "local_ip_address": "invalid"}
    )
    assert response.status_code == 400
    assert response.json()["status"] == "invalid_json_body"
    assert "local_ip_address" in response.json()["message"]
    assert browser.server_list.get_all() == []

def test_metadata_updates_renew_lease_and_expire_after_activity_stops(app_factory, monkeypatch):
    class Clock(datetime):
        timestamp_now = 100.0

        @classmethod
        def now(cls, tz=None):
            return cls.fromtimestamp(cls.timestamp_now, tz)

    monkeypatch.setattr("server_browser_backend.routes.api_v1.datetime", Clock)
    monkeypatch.setattr("server_browser_backend.server_list.datetime", Clock)
    registry = ServerList(heartbeat_timeout=10)
    app = app_factory(server_list=registry)
    with TestClient(app, client=("192.0.2.1", 1234)) as client:
        registration = client.post("/api/v1/servers", json=test_server_json).json()
        server_id = registration["server"]["unique_id"]
        path = f"/api/v1/servers/{server_id}"
        headers = {KEY_HEADER: registration["key"]}
        assert registration["refresh_before"] == 110.0
        original = registry.get(server_id)
        for now in (109.0, 118.0, 127.0):
            Clock.timestamp_now = now
            body = {"player_count": 10, "max_players": 32, "current_map": str(now)}
            response = client.put(path, headers=headers, json=body)
            assert response.status_code == 200
            assert response.json()["refresh_before"] == now + 10
            assert response.json()["server"]["last_heartbeat"] == now
            stored = registry.get(server_id)
            assert stored.last_heartbeat == now
            assert stored.unique_id == server_id
            assert stored.current_map == str(now)
            assert stored.player_count == 10
            assert stored.max_players == 32
            assert stored.mods == original.mods
            assert stored.ports == original.ports
            assert client.get("/api/v1/servers").json()["servers"][0]["unique_id"] == server_id

        Clock.timestamp_now = 136.0
        accepted = registry.get(server_id)
        for rejected_headers, body, status_code in (
            ({KEY_HEADER: "wrong"}, body, 403),
            ({}, body, 400),
            (headers, {**body, "player_count": -1}, 400),
        ):
            assert client.put(path, headers=rejected_headers, json=body).status_code == status_code
            assert registry.get(server_id) == accepted
        Clock.timestamp_now = 137.0
        assert len(client.get("/api/v1/servers").json()["servers"]) == 1
        Clock.timestamp_now = 137.001
        assert client.get("/api/v1/servers").json()["servers"] == []


def test_update(client: TestClient, browser):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.put(
        f"/api/v1/servers/{server_id}",
        headers={
            KEY_HEADER: registration_response.json()["key"],
        },
        json={"player_count": 10, "max_players": 100, "current_map": "Test Map", "mods": [{"organization": "Active mod", "name": "Updated Mod", "version": "1.0.0", "active": True}]}
    )

    response_json = response.json()
    unique_id = response_json["server"]["unique_id"]
    server = browser.server_list.get(unique_id)


    assert response.status_code == 200

    assert server is not None
    assert server.player_count == 10
    assert server.max_players == 100
    assert len(server.mods) == 1
    assert server.mods[0].name == "Updated Mod"

@pytest.mark.parametrize("heartbeat", [False, True])
@pytest.mark.parametrize(
    "registered_ip, requester_ip, allowed",
    [
        ("127.0.0.1", "127.0.0.1", True),
        ("127.0.0.1", "127.0.0.2", False),
        ("2001:db8::1", "2001:0db8:0:0:0:0:0:1", True),
        ("2001:db8::1", "2001:db8::2", False),
        ("127.0.0.1", "2001:db8::1", False),
    ],
)
def test_update_requester_ip(client_for_ip, browser, heartbeat, registered_ip, requester_ip, allowed):
    registered_client = client_for_ip(registered_ip)
    registration_response = registered_client.post(
        "/api/v1/servers",
        json=test_server_json,
    ).json()
    server_id = registration_response["server"]["unique_id"]
    path = f"/api/v1/servers/{server_id}"
    if heartbeat:
        path += "/heartbeat"

    response = client_for_ip(requester_ip).request(
        "POST" if heartbeat else "PUT", path,
        headers={KEY_HEADER: registration_response["key"]},
        json={"player_count": 10, "max_players": 100, "current_map": "Updated Map"},
    )

    if allowed:
        assert response.status_code == 200
    else:
        assert response.status_code == 401
        assert response.json() == {
            "status": "unauthorized",
            "message": "Invalid IP address",
            "context": None,
        }
        assert browser.server_list.get(server_id) is None
        retry_response = registered_client.request(
            "POST" if heartbeat else "PUT", path,
            headers={KEY_HEADER: registration_response["key"]},
            json={"player_count": 10, "max_players": 100, "current_map": "Test Map"},
        )
        assert retry_response.status_code == 404


@pytest.mark.parametrize("heartbeat", [False, True])
def test_changed_ip_invalid_key_preserves_registration(client: TestClient, client_for_ip, browser, heartbeat):
    registration = client.post("/api/v1/servers", json=test_server_json).json()
    server_id = registration["server"]["unique_id"]
    original_server = browser.server_list.get(server_id)
    path = f"/api/v1/servers/{server_id}"
    if heartbeat:
        path += "/heartbeat"

    response = client_for_ip("127.0.0.2").request(
        "POST" if heartbeat else "PUT", path,
        headers={KEY_HEADER: registration["key"] + "invalid"},
        json={"player_count": 10, "max_players": 100, "current_map": "Updated Map"},
    )

    assert response.status_code == 403
    assert response.json()["message"] == "Invalid secret key"
    assert browser.server_list.get(server_id) == original_server


def test_update_no_mods(client: TestClient, browser):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.put(
        f"/api/v1/servers/{server_id}",
        headers={
            KEY_HEADER: registration_response.json()["key"],
        },
        json={"player_count": 10, "max_players": 100, "current_map": "Test Map"}
    )

    response_json = response.json()
    unique_id = response_json["server"]["unique_id"]
    server = browser.server_list.get(unique_id)


    assert response.status_code == 200

    assert server is not None
    assert server.player_count == 10
    assert server.max_players == 100

    # Mods should be unchanged
    assert len(server.mods) == 2


def test_update_non_existent(client: TestClient):
    server_id = 'foo'
    response = client.put(
        f"/api/v1/servers/{server_id}",
        headers={
            KEY_HEADER: 'bar',
        },
        json={"player_count": 10, "max_players": 100, "current_map": "Test Map"},
    )

    assert response.status_code == 404


def test_delete(client: TestClient, browser):
    
    createResponse = client.post("/api/v1/servers", json=test_server_json).json()
    id, key = createResponse["server"]["unique_id"], createResponse["key"]

    deleteResponse = client.delete(
        "/api/v1/servers/{}".format(id), headers={KEY_HEADER: key}
    )

    response_json = deleteResponse.json()
    assert deleteResponse.status_code == 200
    assert response_json["status"] == "deleted"
    assert not browser.server_list.exists(id)


def test_delete_nonexistant_server(client: TestClient):
    deleteResponse = client.delete(
        "/api/v1/servers/not-registered", headers={KEY_HEADER: "Invalid-unused"}
    )

    assert deleteResponse.status_code == 404

def test_register_no_json(client: TestClient):
    response = client.post("/api/v1/servers", headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert response.json()["status"] == "missing_json_body"

def test_update_no_json(client: TestClient):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.put(
        f"/api/v1/servers/{server_id}",
        headers={
            KEY_HEADER: registration_response.json()["key"],
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert response.json()["status"] == "missing_json_body"


def test_delete_no_key(client: TestClient):
    createResponse = client.post("/api/v1/servers", json=test_server_json).json()
    id, key = createResponse["server"]["unique_id"], createResponse["key"]

    deleteResponse = client.delete("/api/v1/servers/{}".format(id))

    assert deleteResponse.status_code == 400


def test_delete_invalid_key(client: TestClient):
    createResponse = client.post("/api/v1/servers", json=test_server_json).json()
    id, key = createResponse["server"]["unique_id"], createResponse["key"]

    deleteResponse = client.delete(
        "/api/v1/servers/{}".format(id), headers={KEY_HEADER: key + "Invalid"}
    )

    assert deleteResponse.status_code == 403


def test_update_no_key(client: TestClient):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.put(f"/api/v1/servers/{server_id}", json={})
    assert response.status_code == 400


def test_update_invalid_key(client: TestClient):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.put(
        f"/api/v1/servers/{server_id}",
        headers={
            KEY_HEADER: registration_response.json()["key"] + "invalid",
        },
        json={"player_count": 10, "max_players": 100, "current_map": "Test Map"},
    )

    assert response.status_code == 403


def test_heartbeat(client: TestClient):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.post(
        f"/api/v1/servers/{server_id}/heartbeat",
        headers={
            KEY_HEADER: registration_response.json()["key"],
        },
        json={"port": 1234},
    )

    assert response.status_code == 200
    assert response.json()["refresh_before"] > datetime.now().timestamp()


def test_heartbeat_no_key(client: TestClient):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.post(f"/api/v1/servers/{server_id}/heartbeat")
    assert response.status_code == 400


def test_heartbeat_invalid_key(client: TestClient):
    registration_response = client.post("/api/v1/servers", json=test_server_json)
    server_id = registration_response.json()["server"]["unique_id"]
    response = client.post(
        f"/api/v1/servers/{server_id}/heartbeat",
        headers={KEY_HEADER: "invalid", "Content-Type": "application/json"},
    )

    assert response.status_code == 403


def test_get_servers(client: TestClient):
    response = client.get("/api/v1/servers")
    assert response.status_code == 200
    assert len(response.json()["servers"]) == 0

    client.post(
        "/api/v1/servers",
        json={
            "name": "Test Server",
            "description": "Test Description",
            "ports": test_ports,
            "player_count": 0,
            "max_players": 100,
            "current_map": "Test Map",
        },
    )

    client.post(
        "/api/v1/servers",
        json={
            "name": "Test Server",
            "description": "Test Description",
            "ports": test_ports,
            "player_count": 0,
            "max_players": 100,
            "password_protected": True,
            "current_map": "Test Map",
        },
    )

    response = client.get("/api/v1/servers")
    assert response.status_code == 200
    assert len(response.json()["servers"]) == 2

    # Make sure 1 is password protected and 1 isnt
    assert response.json()["servers"][0]["password_protected"] != response.json()["servers"][1]["password_protected"]


def test_heartbeat_timeout(client: TestClient, browser):
    registration_response = client.post(
        "/api/v1/servers",
        json={
            "name": "Test Server",
            "description": "Test Description",
            "ports": test_ports,
            "player_count": 0,
            "max_players": 100,
            "current_map": "Test Map",
        },
    )

    response_json = registration_response.json()
    unique_id = response_json["server"]["unique_id"]

    # Force expiration.
    result = browser.server_list.update(
        unique_id,
        response_json["key"],
        lambda server: server.with_heartbeat(
            datetime.now().timestamp() - browser.server_list.heartbeat_timeout - 1
        ),
    )

    assert result is not None

    response = client.get("/api/v1/servers")
    assert response.status_code == 200
    assert len(response.json()["servers"]) == 0


def test_bad_json_missing_key(client: TestClient):
    response = client.post(
        "/api/v1/servers",
        json={
            "name": "Test Server",
            "description": "Test Description",
            "ports": test_ports,
            "player_count": 0,
            "max_players": 100,
        },
    )

    assert response.status_code == 400
    assert (
        "current_map" in response.json()["message"]
    ), "Error response did not contain the missing key"


def test_bad_json_invalid_type(client: TestClient):
    response = client.post(
        "/api/v1/servers",
        json={
            "name": "Test Server",
            "description": "Test Description",
            "ports": test_ports,
            "player_count": "0",
            "max_players": 100,
            "current_map": "Test Map",
        },
    )

    response_json = response.json()
    assert response.status_code == 400
    assert (
        "player_count" in response_json["message"]
    ), "Error response did not contain the key of the invalid type"
    assert (
        "int" in response_json["message"]
    ), "Error response did not contain the correct type of the invalid key"
    assert (
        "str" in response_json["message"]
    ), "Error response did not contain the actual type of the invalid key"


@pytest.mark.parametrize("list_name,field,attribute", [
    ("ban-list", "banned_ips", "ban_list"),
    ("verified-list", "verified_ips", "verified_list"),
])
@pytest.mark.parametrize("remove", [False, True])
@pytest.mark.parametrize("valid_key", [False, True])
def test_change_ip_list(client: TestClient, browser, admin_key, list_name, field, attribute, remove, valid_key):
    target = "12.34.56.78"
    if remove:
        prepare_test_state(browser, admin_key, **{attribute: [target]})
    ip_list = browser.ban_list.ips if attribute == "ban_list" else browser.verified_list
    before = ip_list.get_all(admin_key).copy()

    response = client.request(
        "DELETE" if remove else "PUT", f"/api/v1/admin/{list_name}",
        json={field: [target]},
        headers={ADMIN_KEY_HEADER: admin_key if valid_key else "beep"},
    )

    assert response.status_code == (200 if valid_key else 403)
    expected = before
    if valid_key:
        network = ip_network(target)
        expected = before - {network} if remove else before | {network}
        assert {ip_network(ip) for ip in response.json()[field]} == expected
    assert ip_list.get_all(admin_key) == expected

def test_admin_can_add_list_and_remove_playfab_bans(client, admin_key):
    path = "/api/v1/admin/ban-list"
    headers = {ADMIN_KEY_HEADER: admin_key}
    body = {"banned_playfab_ids": ["abc123", "ABC123"]}
    assert client.put(path, json=body, headers={ADMIN_KEY_HEADER: "wrong"}).status_code == 403
    added = client.put(path, json=body, headers=headers)
    assert added.status_code == 200
    assert added.json()["banned_playfab_ids"] == ["ABC123"]
    assert client.get(path, headers=headers).json() == added.json()
    removed = client.request("DELETE", path, json=body, headers=headers)
    assert removed.status_code == 200
    assert removed.json()["banned_playfab_ids"] == []


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize("body,valid", [
    ({}, False),
    ({"unknown": []}, False),
    ({"banned_ips": [], "unknown": {"ignored": True}}, True),
    ({"banned_playfab_ids": []}, True),
    ({"banned_ips": ["192.0.2.1"], "banned_playfab_ids": ["a", "F" * 64]}, True),
    ({"banned_ips": [], "banned_playfab_ids": ["abc\n"]}, False),
    ({"banned_playfab_ids": [""]}, False),
    ({"banned_playfab_ids": ["A" * 65]}, False),
    ({"banned_ips": [], "banned_playfab_ids": "abc"}, False),
    ({"banned_ips": [], "banned_playfab_ids": [123]}, False),
    ({"banned_ips": [123], "banned_playfab_ids": []}, False),
    ({"banned_ips": None, "banned_playfab_ids": []}, False),
])
def test_ban_list_wire_contract(client, admin_key, method, body, valid):
    from server_browser_models.runtime import validator

    assert validator("BanListRequest").is_valid(body) == valid
    path = "/api/v1/admin/ban-list"
    headers = {ADMIN_KEY_HEADER: admin_key}
    before = client.get(path, headers=headers).json()
    response = client.request(method, path, json=body, headers=headers)
    assert response.status_code == (200 if valid else 400)
    if not valid:
        assert client.get(path, headers=headers).json() == before
    if not ({"banned_ips", "banned_playfab_ids"} & body.keys()):
        assert response.json()["status"] == "invalid_request"


@pytest.mark.parametrize("method,code,error", [
    ("PUT", 400, "invalid_ip"),
    ("DELETE", 403, "forbidden"),
])
def test_ban_list_legacy_invalid_ip_error(client, admin_key, method, code, error):
    response = client.request(
        method, "/api/v1/admin/ban-list",
        json={"banned_ips": ["not-an-ip"]},
        headers={ADMIN_KEY_HEADER: admin_key},
    )
    assert response.status_code == code
    assert response.json()["status"] == error


def test_is_banned_true(client: TestClient, browser, admin_key):
    ban_target = "12.34.56.78"
    prepare_test_state(browser, admin_key, ban_list=[ban_target])

    response = client.get(f"/api/v1/check-banned/{ban_target}")

    assert response.status_code == 200
    assert response.json()["banned"] == True


def test_is_banned_false(client: TestClient, browser, admin_key):
    ban_target = "12.34.56.78"
    
    prepare_test_state(browser, admin_key, ban_list=[ban_target])

    response = client.get(
        f"/api/v1/check-banned/127.0.0.1"
    )

    assert response.status_code == 200
    assert response.json()["banned"] == False

def test_jwks(client: TestClient):
    response = client.get("/api/v1/auth/jwks.json")
    assert response.status_code == 200
    data = response.json()
    assert "keys" in data
    assert data["keys"] == []
    assert response.headers["cache-control"] == "no-store"
