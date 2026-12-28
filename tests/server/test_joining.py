"""Players that join by themselves: the desk, the API, the answer to a player that looks for a theatre."""

from __future__ import annotations

import json
import socket

import pytest
from fastapi.testclient import TestClient

from fivedx_server.app import create_app
from fivedx_server.config import Config
from fivedx_server.joining import KEEP_S, MOST_WAITING, JoinDesk, JoinError, free_name, is_local
from fivedx_server.security import SecretStore


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_the_desk_keeps_who_waits_and_answers_once() -> None:
    clock = Clock()
    desk = JoinDesk(clock)
    first = desk.ask("1234", "Quest 3", "6.0.0", "192.168.1.20")
    second = desk.ask("9876", "PC", "6.0.0", "192.168.1.21")
    assert [r.code for r in desk.waiting()] == ["1234", "9876"]
    assert desk.answer(first.id, "VR-01").state == "accepted"
    assert [r.id for r in desk.waiting()] == [second.id]
    with pytest.raises(JoinError):
        desk.answer(first.id, "VR-02")                      # answered already
    assert desk.answer(second.id).state == "refused"
    clock.t += KEEP_S + 1
    assert desk.get(first.id) is None and desk.get(second.id) is None


def test_a_player_that_asks_again_replaces_its_own_request_only() -> None:
    desk = JoinDesk(Clock())
    old = desk.ask("1111", "Quest 3", "6.0.0", "192.168.1.20")
    desk.ask("2222", "Quest 3", "6.0.0", "192.168.1.22")
    desk.ask("3333", "Quest 3", "6.0.0", "192.168.1.20")
    assert [r.code for r in desk.waiting()] == ["2222", "3333"] and desk.get(old.id) is None


def test_the_desk_refuses_nonsense_and_crowds() -> None:
    desk = JoinDesk(Clock())
    for code in ("", "12", "12345", "12a4"):
        with pytest.raises(JoinError):
            desk.ask(code, "x", "", "10.0.0.1")
    for n in range(MOST_WAITING):
        desk.ask("0000", f"player {n}", "", "10.0.0.1")
    with pytest.raises(JoinError, match="too many"):
        desk.ask("0000", "one more", "", "10.0.0.1")


def test_names_and_networks() -> None:
    assert free_name(set()) == "VR-01"
    assert free_name({"VR-01", "VR-03", "PLATFORM-01"}) == "VR-02"
    assert is_local("192.168.10.7") and is_local("127.0.0.1") and is_local("10.1.2.3") and is_local("169.254.3.4")
    assert not is_local("8.8.8.8") and not is_local("nonsense")


def test_a_player_is_let_in(client: TestClient, admin: dict[str, str], cfg: Config) -> None:
    asked = client.post("/api/v1/join", json={"code": "4821", "device": "Meta Quest 3\n", "app_version": "6.0.0"})
    assert asked.status_code == 201
    request = asked.json()["id"]
    assert client.get(f"/api/v1/join/{request}").json() == {"state": "waiting"}
    assert client.get("/api/v1/join").status_code == 401                          # who waits is not for everybody
    listed = client.get("/api/v1/join", headers=admin).json()
    assert listed["suggested"] == "VR-01"
    assert [(p["code"], p["device"], p["app_version"]) for p in listed["waiting"]] == [("4821", "Meta Quest 3", "6.0.0")]
    assert client.post(f"/api/v1/join/{request}", json={"accept": True}).status_code == 401
    assert client.post(f"/api/v1/join/{request}", json={"accept": True, "client_id": "no spaces"}, headers=admin).status_code == 422
    answer = client.post(f"/api/v1/join/{request}", json={"accept": True, "client_id": "VR-07"}, headers=admin)
    assert answer.json() == {"state": "accepted", "client_id": "VR-07"}           # the key is for the player alone
    got = client.get(f"/api/v1/join/{request}").json()
    assert got == {"state": "accepted", "client_id": "VR-07", "device_key": SecretStore(cfg.data_path).device_key("VR-07")}
    assert client.get(f"/api/v1/join/{request}").status_code == 404                # and it gets it once
    assert client.get("/api/v1/join", headers=admin).json() == {"waiting": [], "suggested": ""}


def test_a_player_is_refused_or_gives_up(client: TestClient, admin: dict[str, str]) -> None:
    request = client.post("/api/v1/join", json={"code": "0001"}).json()["id"]
    client.post(f"/api/v1/join/{request}", json={"accept": False}, headers=admin)
    assert client.get(f"/api/v1/join/{request}").json() == {"state": "refused"}
    request = client.post("/api/v1/join", json={"code": "0002"}).json()["id"]
    assert client.delete(f"/api/v1/join/{request}").status_code == 200
    assert client.post(f"/api/v1/join/{request}", json={"accept": True}, headers=admin).status_code == 409
    assert client.post("/api/v1/join", json={"code": "12"}).status_code == 422
    assert client.post("/api/v1/join", json={"code": "abcd"}).status_code == 422


def test_joining_can_be_switched_off(cfg: Config) -> None:
    cfg.devices.joining = False
    with TestClient(create_app(cfg)) as c:
        assert c.post("/api/v1/join", json={"code": "4821"}).status_code == 403


def test_a_player_finds_the_server(cfg: Config) -> None:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    cfg.devices.finder_port = probe.getsockname()[1]
    probe.close()
    with TestClient(create_app(cfg)), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as player:
        player.settimeout(3.0)
        player.sendto(b"hello", ("127.0.0.1", cfg.devices.finder_port))            # not the question: no answer
        player.sendto(b"5DX?", ("127.0.0.1", cfg.devices.finder_port))
        reply = json.loads(player.recvfrom(1000)[0])
    assert reply["service"] == "5dx-theatre" and reply["port"] == cfg.server.port and reply["name"]


def test_a_second_server_on_the_same_computer_starts_all_the_same(cfg: Config) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        other.bind(("0.0.0.0", 0))
        cfg.devices.finder_port = other.getsockname()[1]
        with TestClient(create_app(cfg)) as c:
            assert c.get("/api/v1/health").json()["status"] == "ok"
