"""The theatre on this computer (fivedx_studio.theatre): its folder, the two processes, a whole show."""

from __future__ import annotations

import json
import socket
import time
import tomllib
from pathlib import Path

import pytest

from fivedx_motion.config import load_controller_config
from fivedx_server.config import load_config
from fivedx_server.security import SecretStore
from fivedx_studio.theatre import Client, Platform, Theatre, TheatreError, main, motion_summary, pid_alive
from server_helpers import FIXTURES, motion_bytes

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "config" / "platforms" / "simulation-6dof.toml"
ROTARY = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _theatre(tmp_path: Path, *platforms: Platform) -> Theatre:
    th = Theatre(tmp_path / "theatre")
    th.settings.port = _free_port()
    th.settings.platforms = list(platforms)
    th.save()
    return th


def _wait(condition, seconds: float = 20.0, what: str = "") -> None:  # type: ignore[no-untyped-def]
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError(f"timed out: {what}")


def _video_and_motion(tmp_path: Path, code: int = 1, name: str = "sample_a.mp4") -> tuple[Path, Path]:
    video = tmp_path / name
    video.write_bytes((FIXTURES / name).read_bytes())
    motion = tmp_path / f"{video.stem}.motion"
    motion.write_bytes(motion_bytes(code, video.read_bytes(), 3.0))
    return video, motion


def test_settings_are_kept_and_the_two_configurations_are_written(tmp_path: Path) -> None:
    th = _theatre(tmp_path, Platform("PLATFORM-01", str(SIM), "udp://192.168.10.101:47000"),
                  Platform("PLATFORM-02", str(ROTARY), driver="simulation"))
    again = Theatre(th.folder)
    assert again.settings == th.settings and len(again.settings.admin_password) >= 10
    assert "admin_password" in th.file.read_text() and th.file.stat().st_mode & 0o077 == 0
    th.write_configs()
    server = load_config(th.folder / "server.toml")
    assert server.server.port == th.settings.port and server.data_path == th.data_dir
    assert server.security.initial_admin_password == th.settings.admin_password
    assert server.devices.expected_platforms == 2 and server.devices.expected_vr_players == 2
    controller = load_controller_config(th.folder / "controller.toml")
    assert controller.server_url == f"ws://127.0.0.1:{th.settings.port}/ws/v1/device"
    first, second = controller.platforms
    assert first.config.platform_id == "PLATFORM-01" and first.config.address == "udp://192.168.10.101:47000"
    assert first.device_key == SecretStore(th.data_dir).device_key("PLATFORM-01")
    assert second.config.driver == "simulation" and second.config.actuators.rotary
    assert th.check_platforms() == []


def test_settings_mistakes_are_named(tmp_path: Path) -> None:
    th = Theatre(tmp_path / "t")
    th.settings.platforms = [Platform("PLATFORM-01", str(SIM)), Platform("PLATFORM-01", str(SIM))]
    with pytest.raises(TheatreError, match="same name"):
        th.save()
    th.settings.platforms = [Platform("PLATFORM-01", str(tmp_path / "missing.toml")),
                             Platform("P2", str(ROTARY).replace("example-rotary", "example-rotary"), driver="")]
    problems = th.check_platforms()
    assert len(problems) == 1 and problems[0].startswith("PLATFORM-01:")      # the servo example names its USB port
    th.settings.port = 0
    with pytest.raises(TheatreError, match="port"):
        th.save()
    (tmp_path / "t").mkdir(exist_ok=True)
    (tmp_path / "t" / "theatre.toml").write_text("[server]\nport = \"x\"\n")
    with pytest.raises(TheatreError, match=r"theatre\.toml"):
        Theatre(tmp_path / "t")
    assert not pid_alive(0) and pid_alive(__import__("os").getpid())


def test_player_files_carry_name_address_and_key(tmp_path: Path) -> None:
    th = _theatre(tmp_path)
    files = th.player_files("192.168.10.2", count=3)
    assert [f.name for f in files] == ["VR-01.json", "VR-02.json", "VR-03.json"]
    data = json.loads(files[1].read_text())
    assert data == {"client_id": "VR-02", "server_url": f"ws://192.168.10.2:{th.settings.port}/ws/v1/device",
                    "device_key": SecretStore(th.data_dir).device_key("VR-02")}


def test_a_motion_file_says_its_code(tmp_path: Path) -> None:
    _video, motion = _video_and_motion(tmp_path, code=7)
    info = motion_summary(motion)
    assert info["code"] == 7 and info["duration_s"] == pytest.approx(3.0) and len(info["video_sha256"]) == 64
    (tmp_path / "broken.motion").write_bytes(b"not a motion file")
    with pytest.raises(TheatreError, match=r"broken\.motion"):
        motion_summary(tmp_path / "broken.motion")


def test_a_whole_show_on_one_computer(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    th = _theatre(tmp_path, Platform("PLATFORM-01", str(ROTARY), driver="simulation"))
    client = th.client()
    assert not client.up() and th.pid("server") is None
    try:
        th.up()
        assert client.up() and th.pid("server") and th.pid("controller")
        th.start_server()                                                   # already running: nothing happens
        with pytest.raises(TheatreError, match="already answers"):
            other = Theatre(tmp_path / "other")
            other.settings.port = th.settings.port
            other.start_server()

        def platform() -> dict:
            return next(d for d in client.devices()["motion_platforms"] if d["device_id"] == "PLATFORM-01")

        _wait(lambda: platform()["connection"] == "CONNECTED", what="the motion controller connects")

        video, motion = _video_and_motion(tmp_path)
        wrong = tmp_path / "other.motion"
        wrong.write_bytes(motion_bytes(1, b"another video", 3.0))
        with pytest.raises(TheatreError, match="motion_video_match"):
            client.add_video(video, wrong)
        said: list[str] = []
        programme = client.add_video(video, motion, title="Test ride", projection="flat", loop=True, progress=said.append)
        assert programme["published"] and programme["name"] == "Test ride" and programme["projection"] == "flat"
        assert len(said) == 3 and "checking" in said[-1]
        assert [p["programme_id"] for p in client.programmes()] == [1]
        again = client.add_video(video, motion, title="Test ride 2")           # the same code again: replaced
        assert again["published"] and again["name"] == "Test ride 2"

        result = client.command("play", 1)
        assert result["result"] == "accepted" and "preparing" in result["detail"], result
        _wait(lambda: client.state()["timeline"]["state"] == "PLAYING", what="the show plays")
        _wait(lambda: platform()["programme_id"] == 1 and platform()["state"] in ("PLAYING", "RUNNING"),
              what="the platform plays video 1")
        with pytest.raises(TheatreError, match="in use"):
            client.remove(1)
        assert main(["-d", str(th.folder), "status"]) == 0
        out = capsys.readouterr().out
        assert "server      running" in out and "PLAYING video 1" in out and "PLATFORM-01  CONNECTED" in out
        assert client.command("pause")["result"] in ("ok", "accepted")
        _wait(lambda: client.state()["timeline"]["state"] == "PAUSED", what="the show holds")
        assert client.command("resume")["result"] in ("ok", "accepted")
        assert client.command("black_screen", enabled=True)["result"] in ("ok", "accepted") and client.state()["black_screen"]
        assert main(["-d", str(th.folder), "stop"]) == 0
        _wait(lambda: client.state()["timeline"]["state"] == "STOPPED", what="the show stops")
        assert main(["-d", str(th.folder), "remove", "1"]) == 0 and client.programmes() == []
        assert Client(th.base_url, "wrong-password").up()
        with pytest.raises(TheatreError):
            Client(th.base_url, "wrong-password").programmes()
        assert "invalid credentials" in th.log_tail("server") and th.log_tail("controller")   # both write their logs
    finally:
        ended = th.down()
    assert ended == ["controller", "server"]
    assert th.pid("server") is None and th.pid("controller") is None and not client.up()
    assert th.down() == []


def test_a_board_on_a_usb_port(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    folder = str(tmp_path / "desk")
    assert main(["-d", folder, "platform", "--profile", str(ROTARY), "--usb", "/dev/ttyACM0", "--board", "arduino"]) == 0
    assert main(["-d", folder, "platform", "--id", "PLATFORM-02", "--profile", str(ROTARY), "--usb", "COM3"]) == 0
    th = Theatre(folder)
    assert [p.address for p in th.settings.platforms] == ["serial:///dev/ttyACM0?board=arduino", "serial://COM3?board=esp32"]
    th.write_configs()                                    # what the motion controller is started with
    first, second = load_controller_config(th.folder / "controller.toml").platforms
    assert first.config.address == "serial:///dev/ttyACM0?board=arduino" and second.config.address == "serial://COM3?board=esp32"
    capsys.readouterr()
    assert main(["-d", folder, "platform", "--profile", str(ROTARY), "--usb", "COM3", "--address", "udp://10.0.0.9:47000"]) == 1
    assert "--usb or --address, not both" in capsys.readouterr().err
    assert main(["-d", folder, "platform", "--profile", str(ROTARY), "--address", "serial:///dev/ttyACM0?board=ardiuno"]) == 1
    assert "PLATFORM-01: " in (err := capsys.readouterr().err) and "unknown board 'ardiuno' (use esp32 or arduino)" in err
    assert Theatre(folder).settings.platforms[0].address == "serial:///dev/ttyACM0?board=arduino"      # nothing was changed
    th.settings.platforms = [Platform("PLATFORM-01", str(SIM), "serial:///dev/ttyACM0?board=ardiuno")]
    assert th.check_platforms() == []                     # a simulated platform: its address is not used


def test_the_command_line_sets_a_theatre_up(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    folder = str(tmp_path / "desk")
    assert main(["-d", folder, "init", "--port", "8123", "--players", "3"]) == 0
    assert main(["-d", folder, "platform", "--profile", str(ROTARY), "--simulate"]) == 0
    assert main(["-d", folder, "platform", "--id", "PLATFORM-02", "--profile", str(tmp_path / "none.toml")]) == 1
    assert main(["-d", folder, "platform", "--id", "PLATFORM-02", "--profile", str(SIM)]) == 0
    assert main(["-d", folder, "platform", "--id", "PLATFORM-02", "--remove"]) == 0
    capsys.readouterr()
    data = tomllib.loads((tmp_path / "desk" / "theatre.toml").read_text())
    assert data["server"]["port"] == 8123 and data["server"]["players"] == 3
    assert [p["id"] for p in data["platforms"]] == ["PLATFORM-01"] and data["platforms"][0]["driver"] == "simulation"
    assert main(["-d", folder, "players", "--address", "10.0.0.2"]) == 0
    assert capsys.readouterr().out.count("VR-0") == 3
    assert main(["-d", folder, "status"]) == 1                             # not running
    assert "not running" in capsys.readouterr().out
    assert main(["-d", folder, "play", "1"]) == 1
    assert "does not answer" in capsys.readouterr().err
    assert main(["-d", folder, "down"]) == 0


@pytest.mark.skipif(not hasattr(__import__("os"), "fork"), reason="the AppImage is a Linux thing")
@pytest.mark.parametrize("appimage", [True, False])
def test_from_an_appimage_the_two_processes_keep_its_files_mounted(tmp_path: Path, appimage: bool) -> None:
    """An AppImage's files stay mounted while a process holds the reading end of a pipe its runtime made;
    the runtime writes to it and takes the mount away when nobody reads any more. The Editor (or `5dx
    theatre up`) ends, the Control Server and the motion controller go on: they must hold that end too."""
    import os
    import signal
    import subprocess
    import sys

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    reading, writing = os.pipe()                         # the runtime's pipe
    folder = tmp_path / "theatre"
    (folder / "logs").mkdir(parents=True)
    (folder / "run").mkdir()
    editor = (                                           # stands for the Editor: it starts a process that outlives it
        "import sys; from fivedx_studio.theatre import Theatre; th = Theatre(sys.argv[1], load=False); "
        f"th._spawn('server', ['controller', 'esp32-sim', '--port', '{port}', '--seconds', '20']); print(th.pid('server'))"
    )
    env = {k: v for k, v in os.environ.items() if k != "APPDIR"}
    if appimage:
        env["APPDIR"] = "/tmp/.mount_Extend"
    done = subprocess.run([sys.executable, "-c", editor, str(folder)], pass_fds=(reading,), env=env, capture_output=True,
                          text=True, timeout=60, check=True)
    pid = int(done.stdout.strip())
    os.close(reading)                                    # the Editor has ended, and this test does not read either
    try:
        assert pid_alive(pid)
        if appimage:
            assert os.write(writing, b"x") == 1          # somebody still reads: the mount stays
        else:
            with pytest.raises(BrokenPipeError):         # an ordinary installation passes nothing on
                os.write(writing, b"x")
    finally:
        os.kill(pid, signal.SIGTERM)
        os.close(writing)
