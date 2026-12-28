from __future__ import annotations

from fastapi.testclient import TestClient

from fivedx_server.config import Config
from server_helpers import FIXTURES, add_user, create_programme, login, sha256


def test_health_and_time_are_public(client: TestClient) -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.json()["protocol"] == "5dx/1"
    assert client.get("/api/v1/time").json()["master_time"] > 1e9


def test_admin_apis_require_authentication(client: TestClient) -> None:
    for method, path in [
        ("GET", "/api/v1/programmes"),
        ("POST", "/api/v1/programmes"),
        ("GET", "/api/v1/users"),
        ("POST", "/api/v1/playback/PLAY"),
        ("GET", "/api/v1/devices"),
        ("GET", "/api/v1/audit"),
        ("GET", "/api/v1/devices/VR-01/key"),
    ]:
        r = client.request(method, path, json={})
        assert r.status_code == 401, (method, path, r.status_code)
    r = client.get("/api/v1/programmes", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401


def test_login_logout_and_lockout(client: TestClient) -> None:
    h = login(client)
    assert client.get("/api/v1/auth/me", headers=h).json()["role"] == "ADMIN"
    client.post("/api/v1/auth/logout", headers=h)
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin-password-123"})
    assert r.status_code == 429


def test_role_permissions(client: TestClient, admin: dict[str, str]) -> None:
    viewer = add_user(client, admin, "viewer1", "VIEWER")
    operator = add_user(client, admin, "operator1", "OPERATOR")
    tech = add_user(client, admin, "tech1", "TECHNICIAN")
    # everyone can read state
    for h in (viewer, operator, tech, admin):
        assert client.get("/api/v1/playback/state", headers=h).status_code == 200
    # viewer cannot command playback
    assert client.post("/api/v1/playback/STOP", headers=viewer).status_code == 403
    assert client.post("/api/v1/playback/STOP", headers=operator).status_code == 200
    # operator cannot create programmes
    body = {"programme_id": 9, "name": "x"}
    assert client.post("/api/v1/programmes", headers=operator, json=body).status_code == 403
    assert client.post("/api/v1/programmes", headers=tech, json=body).status_code == 201
    # technician cannot delete or manage users; admin can
    assert client.delete("/api/v1/programmes/9", headers=tech).status_code == 403
    assert client.get("/api/v1/users", headers=tech).status_code == 403
    assert client.delete("/api/v1/programmes/9", headers=admin).status_code == 200
    assert client.get("/api/v1/devices/VR-01/key", headers=tech).status_code == 403
    assert len(client.get("/api/v1/devices/VR-01/key", headers=admin).json()["device_key"]) == 40


def test_user_management(client: TestClient, admin: dict[str, str]) -> None:
    add_user(client, admin, "bob", "OPERATOR")
    users = client.get("/api/v1/users", headers=admin).json()
    bob = next(u for u in users if u["username"] == "bob")
    r = client.patch(f"/api/v1/users/{bob['id']}", headers=admin, json={"enabled": False})
    assert r.status_code == 200 and r.json()["enabled"] is False
    assert client.post("/api/v1/auth/login", json={"username": "bob", "password": "password-123"}).status_code == 401
    assert (
        client.post(
            "/api/v1/users", headers=admin, json={"username": "bob", "password": "password-123", "role": "VIEWER"}
        ).status_code
        == 409
    )
    me = client.get("/api/v1/auth/me", headers=admin).json()
    assert client.patch(f"/api/v1/users/{me['id']}", headers=admin, json={"role": "VIEWER"}).status_code == 400


def test_programme_lifecycle_and_validation(client: TestClient, admin: dict[str, str]) -> None:
    prog = create_programme(client, admin, 1)
    assert prog["published"] is True and prog["validation"]["status"] == "passed"
    assert prog["video"]["version"] == 1 and prog["motion"]["version"] == 1
    assert prog["duration_s"] == 3.0 and prog["video"]["width"] == 128
    checks = {c["check"]: c["status"] for c in prog["validation"]["report"]}
    for name in (
        "video_exists",
        "video_checksum",
        "duration",
        "motion_format",
        "motion_video_match",
        "motion_duration",
    ):
        assert checks[name] == "pass", name

    # replacing the video unpublishes the programme and makes the old motion file stale
    video_b = (FIXTURES / "sample_b.mp4").read_bytes()
    r = client.put("/api/v1/programmes/1/video?filename=sample_b.mp4", headers=admin, content=video_b)
    assert r.status_code == 200 and r.json()["published"] is False and r.json()["video"]["version"] == 2
    r = client.post("/api/v1/programmes/1/validate", headers=admin)
    report = {c["check"]: c for c in r.json()["checks"]}
    assert r.json()["passed"] is False
    assert report["motion_video_match"]["status"] == "fail"
    assert "different video version" in report["motion_video_match"]["detail"]
    assert report["motion_duration"]["status"] == "fail"
    r = client.post("/api/v1/programmes/1/publish", headers=admin)
    assert r.status_code == 409


def test_programme_id_mismatch_and_bad_uploads(client: TestClient, admin: dict[str, str]) -> None:
    from server_helpers import motion_bytes

    create_programme(client, admin, 2, publish=False)
    video = (FIXTURES / "sample_a.mp4").read_bytes()
    wrong = motion_bytes(5, video, 3.0)
    client.put("/api/v1/programmes/2/motion?filename=x.motion", headers=admin, content=wrong)
    r = client.post("/api/v1/programmes/2/validate", headers=admin)
    assert {c["check"]: c["status"] for c in r.json()["checks"]}["motion_programme_id"] == "fail"
    assert (
        client.put("/api/v1/programmes/2/motion?filename=x.motion", headers=admin, content=b"garbage").status_code
        == 422
    )
    assert client.put("/api/v1/programmes/2/video?filename=x.mkv", headers=admin, content=b"x").status_code == 415
    assert client.put("/api/v1/programmes/2/video?filename=x.mp4", headers=admin, content=b"x" * 100).status_code == 422


def test_3d_mp4_plays_on_every_player_and_the_rule_can_be_tightened(client: TestClient, admin: dict[str, str], cfg: Config) -> None:
    client.post(
        "/api/v1/programmes",
        headers=admin,
        json={"programme_id": 3, "name": "3D", "projection": "360", "stereo": "sbs"},
    )
    video = (FIXTURES / "sample_a.mp4").read_bytes()
    client.put("/api/v1/programmes/3/video?filename=a.mp4", headers=admin, content=video)
    r = client.post("/api/v1/programmes/3/validate", headers=admin)
    assert {c["check"]: c for c in r.json()["checks"]}["player_support"]["status"] == "pass"       # 5Dx Player 6.0
    cfg.content.stereo_containers = ["ogv"]                                                          # older players
    r = client.post("/api/v1/programmes/3/validate", headers=admin)
    check = {c["check"]: c for c in r.json()["checks"]}["player_support"]
    assert check["status"] == "fail" and ".ogv" in check["detail"]


def test_content_download_with_range_and_auth(client: TestClient, admin: dict[str, str]) -> None:
    create_programme(client, admin, 1)
    video = (FIXTURES / "sample_a.mp4").read_bytes()
    url = f"/content/v1/video/{sha256(video)}"
    assert client.get(url).status_code == 401
    operator = add_user(client, admin, "op2", "OPERATOR")
    assert client.get(url, headers=operator).status_code == 401
    r = client.get(url, headers=admin)
    assert r.status_code == 200 and r.content == video
    r = client.get(url, headers={**admin, "Range": "bytes=100-199"})
    assert r.status_code == 206 and r.content == video[100:200]
    assert r.headers["content-range"].startswith("bytes 100-199/")


def test_delete_programme_collects_garbage(client: TestClient, admin: dict[str, str], cfg) -> None:
    create_programme(client, admin, 1)
    videos = cfg.data_path / "content" / "videos"
    assert len(list(videos.iterdir())) == 1
    assert client.delete("/api/v1/programmes/1", headers=admin).status_code == 200
    assert list(videos.iterdir()) == []


def test_audit_log_records_actions(client: TestClient, admin: dict[str, str]) -> None:
    create_programme(client, admin, 1)
    client.post("/api/v1/playback/BLACK_SCREEN", headers=admin, json={"enabled": True})
    data = client.get("/api/v1/audit?limit=200", headers=admin).json()
    actions = [e["action"] for e in data["entries"]]
    for a in ("LOGIN", "PROGRAMME_CREATE", "VIDEO_UPLOAD", "MOTION_UPLOAD", "PROGRAMME_PUBLISH", "BLACK_SCREEN"):
        assert a in actions
    entry = next(e for e in data["entries"] if e["action"] == "BLACK_SCREEN")
    assert entry["user"] == "admin" and entry["result"] == "ok" and len(entry["request_id"]) == 32
    assert entry["timestamp"]


def test_operator_websocket_streams_state(client: TestClient, admin: dict[str, str]) -> None:
    token = admin["Authorization"].split()[1]
    with client.websocket_connect(f"/ws/v1/operator?token={token}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "state"
        assert len(msg["devices"]["vr_players"]) == 4 and msg["devices"]["vr_players"][0]["device_id"] == "VR-01"
        assert msg["devices"]["motion_platforms"][1]["device_id"] == "PLATFORM-02"
        assert msg["show"]["timeline"]["state"] == "IDLE"


def test_web_ui_served(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200 and "5Dx" in r.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200
