"""The Control Server window of the Editor (offscreen): a theatre started, a video added, a show played."""

from __future__ import annotations

import os
import socket
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from fivedx_fx import Cue, EffectsDocument  # noqa: E402
from fivedx_fx.embed import embed_into_motion  # noqa: E402
from fivedx_motion.transport import SerialPort  # noqa: E402
from fivedx_studio.gui.boxes import Box  # noqa: E402
from fivedx_studio.gui.server import (  # noqa: E402
    AddVideoDialog,
    PlatformDialog,
    ServerWindow,
    board_text,
    clock,
    command_outcome,
    show_line,
    video_state,
)
from fivedx_studio.theatre import Platform  # noqa: E402
from server_helpers import FIXTURES, motion_bytes  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ROTARY = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"
VENUE = ROOT / "config" / "effects" / "patch.example.toml"


@pytest.fixture(scope="module")
def app():  # type: ignore[no-untyped-def]
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _wait(app, condition, seconds: float = 30.0, what: str = "") -> None:  # type: ignore[no-untyped-def]
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError(f"timed out: {what}")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _rows(table) -> list[list[str]]:  # type: ignore[no-untyped-def]
    return [[table.item(r, c).text() for c in range(table.columnCount())] for r in range(table.rowCount())]


def test_lines_of_the_window() -> None:
    assert clock(None) == "-" and clock(75.26) == "1:15.3"
    assert video_state({"published": True}) == "ready"
    assert video_state({"published": False, "validation": {"report": [{"check": "motion_video_match", "status": "fail"}]}}) \
        == "not ready: motion_video_match"
    state = {"timeline": {"state": "PLAYING", "programme_id": 2}, "programme_name": "Ride", "position_s": 30.0,
             "black_screen": True, "phase_detail": ""}
    text, done = show_line(state, [{"programme_id": 2, "duration_s": 120.0}])
    assert text == "Playing  ·  video 2  Ride  ·  0:30.0 of 2:00.0  ·  black screens" and done == pytest.approx(0.25)
    assert show_line({"timeline": {"state": "STOPPED", "programme_id": None}}, []) == ("Stopped", 0.0)
    ahead = {"timeline": {"state": "PLAYING", "programme_id": 2, "start_at": 1002.5}, "server_time": 1000.0, "programme_name": "Ride"}
    assert show_line(ahead, []) == ("Starting in 2.5 s  ·  video 2  Ride", 0.0)
    assert show_line(None, []) == ("", 0.0)
    play = {"action": "PLAY", "result": "ok", "programme_id": 2, "detail": "started at master 31.250; ready 2/3; late/failed: VR-02"}
    assert command_outcome(play) == ("Play 2: 2 of 3 connected devices ready - late or failed: VR-02", True)
    assert command_outcome({**play, "detail": "started at master 31.250; ready 3/3"}) \
        == ("Play 2: 3 of 3 connected devices ready", False)
    assert command_outcome({**play, "detail": "started at master 31.250; ready 0/0"})[1] is True
    assert command_outcome({"action": "BLACK_SCREEN", "result": "ok", "detail": "black screen on"}) == ("Black screen: black screen on", False)
    assert command_outcome({"action": "PAUSE", "result": "rejected", "detail": "programme has not started yet"}) \
        == ("Pause: programme has not started yet", True)


def test_the_window_runs_a_whole_show(app, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win = ServerWindow(None, tmp_path / "theatre")
    win.ask = lambda *_: True
    win.port.setValue(_free_port())
    win.players.setValue(3)
    assert win._widgets_to_settings() and win.theatre.settings.players == 3
    win.show()
    try:
        assert not win.set_platform(Platform("PLATFORM-01", str(tmp_path / "none.toml")))       # a profile that is not there
        assert "PLATFORM-01" in win.status.text() and win.theatre.settings.platforms == []
        assert win.set_platform(Platform("PLATFORM-01", str(ROTARY), driver="simulation"))
        assert _rows(win.platforms) == [["PLATFORM-01", str(ROTARY), "simulated"]]
        _wait(app, lambda: bool(win.news), what="first news")
        assert not win.up() and win.btn_start.text() == "Start the theatre" and not win.btn_add.isEnabled()
        assert win.lbl_show.text() == "The theatre is off."

        win.start_theatre()
        _wait(app, lambda: win.up() and win.news.get("controller"), what="the theatre runs")
        _wait(app, lambda: any(r[0] == "PLATFORM-01" and r[1] == "Connected" for r in _rows(win.devices)),
              what="the platform connects")
        assert [r[0] for r in _rows(win.devices)][:1] == ["PLATFORM-01"] and "VR-03" in [r[0] for r in _rows(win.devices)]
        assert not win.btn_start.isEnabled() and win.btn_stop.isEnabled() and not win.port.isEnabled()
        assert win.btn_start.text() == "The theatre is running"
        assert f":{win.theatre.settings.port}/" in win.lbl_address.text()

        # a player asks to be let in: the page shows its code, and one press gives it its name
        assert win.joining.isHidden()
        player = win.theatre.client()
        asked = player.call("POST", "/api/v1/join", {"code": "4821", "device": "Meta Quest 3"})["id"]
        _wait(app, lambda: win.joining.isVisible(), what="the player is shown")
        texts = [w.text() for w in win.joining.findChildren(QtWidgets.QLabel)]
        assert "4 8 2 1" in texts and "Meta Quest 3" in texts
        name = win.joining.names[asked]
        assert name.currentText() == "VR-01"
        name.setCurrentText("VR-05")
        next(b for b in win.joining.findChildren(QtWidgets.QPushButton) if b.text() == "Let it in").click()
        _wait(app, lambda: win.joining.isHidden(), what="the player is in")
        _wait(app, lambda: win.status.text() == "Meta Quest 3 is VR-05 now", what="the page says so")
        answer = player.call("GET", f"/api/v1/join/{asked}")
        assert answer["client_id"] == "VR-05" and answer["device_key"] == win.theatre.device_key("VR-05")

        video = tmp_path / "ride.mp4"
        video.write_bytes((FIXTURES / "sample_a.mp4").read_bytes())
        motion = tmp_path / "ride.motion"
        motion.write_bytes(motion_bytes(1, video.read_bytes(), 3.0))
        dialog = AddVideoDialog(win, str(video), str(motion))
        assert dialog.code.text().startswith("1 ") and dialog.loop.isChecked()
        dialog.deleteLater()
        other = tmp_path / "other.motion"
        other.write_bytes(motion_bytes(1, b"some other video", 3.0))
        win.add_video(str(video), str(other))
        _wait(app, lambda: "motion_video_match" in win.status.text(), what="a wrong motion file is refused")
        win.add_video(str(video), str(motion), "Test ride", "flat", "mono", True)
        _wait(app, lambda: win.code.count() == 1, what="the video is ready")
        assert _rows(win.videos) == [["1", "Test ride", "0:03.0", "flat mono", "ready"]] and win.code.currentData() == 1
        assert "is ready" in win.status.text()

        win.play()
        _wait(app, lambda: win.lbl_show.text().startswith("Starting in"), what="the start is set")
        _wait(app, lambda: win.status.text() == "Play 1: 1 of 1 connected device ready", what="the start is told")
        _wait(app, lambda: win.lbl_show.text().startswith("Playing"), what="the show plays")
        _wait(app, lambda: any(r[0] == "PLATFORM-01" and r[3] == "1" for r in _rows(win.devices)), what="the platform plays 1")
        assert "video 1  Test ride" in win.lbl_show.text() and win.bar.value() >= 0
        win.command("pause")
        _wait(app, lambda: win.lbl_show.text().startswith("Paused"), what="pause")
        win.command("black_screen", enabled=True)
        _wait(app, lambda: win.btn_black.isChecked() and "black screens" in win.lbl_show.text(), what="black screens")
        win.command("stop")
        _wait(app, lambda: win.lbl_show.text().startswith("Stopped"), what="stop")

        files = win.write_player_files("10.0.0.5")
        assert [f.name for f in files] == ["VR-01.json", "VR-02.json", "VR-03.json"] and "10.0.0.5" in files[0].read_text()
        win.copy_password()
        assert QtWidgets.QApplication.clipboard().text() == win.theatre.settings.admin_password

        win.videos.selectRow(0)
        win.remove_video()
        _wait(app, lambda: win.videos.rowCount() == 0 and win.code.count() == 0, what="the video is removed")
        win.close()                                   # the window closes: the theatre keeps running
        assert win.theatre.client().up() and win.theatre.pid("controller")
        win.show()
        _wait(app, lambda: win.up(), what="the window finds the running theatre again")
        win.stop_theatre()
        _wait(app, lambda: not win.up() and not win.news.get("controller") and "Switched off" in win.status.text(),
              what="switched off")
    finally:
        win.theatre.down()
        win.close()
        win.deleteLater()
        app.processEvents()


def test_a_platform_is_set_up_in_its_dialog_and_an_unreadable_file_is_kept(app, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    folder = tmp_path / "theatre"
    folder.mkdir()
    (folder / "theatre.toml").write_text("this is not TOML = = =\n")
    win = ServerWindow(None, folder)
    try:
        assert "theatre.toml" in win.status.text() and win.theatre.settings.platforms == []
        dialog = PlatformDialog(win, None, "PLATFORM-01")
        dialog.profile.setText(str(ROTARY))
        dialog.simulate.setChecked(True)
        assert dialog.platform() == Platform("PLATFORM-01", str(ROTARY), "", "simulation")
        dialog.deleteLater()
        assert win.set_platform(Platform("PLATFORM-01", str(ROTARY), "udp://192.168.10.101:47000"))
        assert (folder / "theatre.toml.unreadable").read_text().startswith("this is not TOML")
        assert "PLATFORM-01" in (folder / "theatre.toml").read_text()
        assert win.set_platform(Platform("SEAT-A", str(ROTARY), driver="simulation"), replacing="PLATFORM-01")
        assert [r[0] for r in _rows(win.platforms)] == ["SEAT-A"]
        win.platforms.selectRow(0)
        win.remove_platform()
        assert win.platforms.rowCount() == 0 and win.theatre.settings.platforms == []
    finally:
        win.close()
        win.deleteLater()
        app.processEvents()


def _entries(win: ServerWindow) -> list[str]:
    menu = win.effects.btn_choose.entries()
    texts = [a.text() for a in menu.actions() if a.text()]
    menu.deleteLater()
    return texts


def test_the_venues_effects_run_with_the_show(app, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """The patch is chosen on the page; from then on one press starts film, platform and devices."""
    win = ServerWindow(None, tmp_path / "theatre")
    win.ask = lambda *_: True
    win.port.setValue(_free_port())
    win.players.setValue(1)
    assert win._widgets_to_settings()
    win.show()
    card = win.effects
    try:
        assert card.what.text() == "No effects" and "Choose the venue's patch" in card.state.text()
        assert card.btn_off.isHidden() and win.lbl_effects.isHidden() and _entries(win) == ["A file…"]
        assert not win.set_patch(tmp_path / "none.toml") and "none.toml" in win.status.text()     # what cannot be used is refused
        assert win.theatre.settings.patch == ""
        patch = tmp_path / "venue.toml"
        patch.write_text(VENUE.read_text().replace("multicast = true", "multicast = false").replace("unicast = []", 'unicast = ["127.0.0.1"]'))
        assert win.set_patch(patch) and win.theatre.settings.patch == str(patch)
        assert card.what.text() == "venue.toml  ·  7 devices, sACN (E1.31)" and card.state.text() == "They start with the theatre."
        assert not card.btn_off.isHidden() and not card.btn_off.isEnabled() and _entries(win) == ["A file…", "No effects"]
        assert win.set_platform(Platform("PLATFORM-01", str(ROTARY), driver="simulation"))

        win.start_theatre()
        _wait(app, lambda: win.up() and win.news.get("controller"), what="the theatre runs")
        _wait(app, lambda: win.lbl_effects.state == "good" and card.state.text().startswith("Ready."), what="the effects are ready")
        assert "this computer drives PLATFORM-01 and the effects of venue.toml" in win.status.text()
        assert card.btn_off.isEnabled() and not card.btn_off.isChecked()

        video, motion = tmp_path / "ride.mp4", tmp_path / "ride.motion"
        video.write_bytes((FIXTURES / "sample_a.mp4").read_bytes())
        motion.write_bytes(motion_bytes(1, video.read_bytes(), 3.0))
        doc = EffectsDocument(3.0)
        doc.new_track("wind").points = [(0.0, 1.0), (3.0, 1.0)]
        doc.new_track("fog").cues = [Cue(1.0, 1.0)]
        embed_into_motion(motion, doc)
        win.add_video(str(video), str(motion), "Ride", "flat", "mono", True)
        _wait(app, lambda: win.code.count() == 1, what="the video is ready")
        win.play()
        _wait(app, lambda: "They run with the film. Now: " in card.state.text() and "wind" in card.state.text(), what="the devices run")
        card.btn_off.click()                          # in the middle of the show
        assert win.theatre.effects_off() and win.status.text() == "All effects are off. Film and platforms go on."
        _wait(app, lambda: win.lbl_effects.state == "warn" and card.state.text() == "Switched off. Film and platforms go on.", what="off")
        assert card.btn_off.isChecked() and win.lbl_show.text().startswith("Playing")
        card.btn_off.click()
        _wait(app, lambda: "They run with the film." in card.state.text(), what="on again")
        assert not card.btn_off.isChecked() and not win.theatre.effects_off()

        before = win.theatre.pid("controller")
        win.patch_saved(tmp_path / "another.toml")    # not this theatre's: nothing happens
        win.patch_saved(patch)                        # changed on the page Venue while a show is on: the show is not disturbed
        assert "the running show keeps the earlier one" in win.status.text() and win.theatre.pid("controller") == before
        win.command("stop")
        _wait(app, lambda: win.lbl_show.text().startswith("Stopped"), what="stop")
        _wait(app, lambda: win.theatre.client().state()["timeline"]["state"] == "STOPPED", what="really")
        win.patch_saved(patch)
        _wait(app, lambda: "venue.toml was changed. The motion controller was started again." in win.status.text(), what="taken")
        assert win.theatre.pid("controller") not in (None, before)

        monkeypatch.setattr(Box, "number", staticmethod(lambda *_a, **_k: 40.0))
        win.earlier_dialog()
        _wait(app, lambda: "40 ms earlier now. The motion controller was started again." in win.status.text(), what="the lead")
        assert win.theatre.settings.platforms_earlier_s == 0.04
        assert "latency_compensation_s = 0.04" in (win.theatre.folder / "controller.toml").read_text()

        win.platforms.selectRow(0)
        win.remove_platform()                         # effects alone go on
        _wait(app, lambda: "The motion controller was started again." in win.status.text() and "no longer" in win.status.text(), what="without a platform")
        _wait(app, lambda: any(r[0] == "EFFECTS" and r[1] == "Connected" for r in _rows(win.devices)), what="the devices follow by themselves")
        assert win.lbl_controller.isHidden() and not win.lbl_effects.isHidden()
        assert win.set_patch("")
        _wait(app, lambda: "The motion controller was stopped." in win.status.text(), what="nothing is left to drive")
        assert card.what.text() == "No effects" and win.lbl_effects.isHidden()
        _wait(app, lambda: not win.news.get("controller"), what="and it is off")
        assert "PLATFORM-02" not in [r[0] for r in _rows(win.devices)]
    finally:
        win.theatre.down()
        win.close()
        win.deleteLater()
        app.processEvents()


def test_a_patch_that_cannot_be_read_is_said_and_the_platforms_run(app, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win = ServerWindow(None, tmp_path / "theatre")
    try:
        patch = tmp_path / "venue.toml"
        patch.write_text(VENUE.read_text())
        assert win.set_patch(patch)
        patch.write_text("[output]\nprotocol = \"morse\"\n")             # broken by hand later on
        win._settings_to_widgets()
        win._refresh()
        assert win.lbl_effects.state == "bad" and "protocol must be one of" in win.effects.state.text()
        assert win.effects.state.objectName() == "danger" and win.effects.what.text() == "venue.toml"
        assert not win.effects.btn_off.isEnabled()
    finally:
        win.close()
        win.deleteLater()
        app.processEvents()


def test_the_board_is_chosen_not_typed(app, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import fivedx_studio.gui.server as server

    ports = [SerialPort("/dev/ttyACM0", "Arduino Uno", "arduino"), SerialPort("/dev/ttyUSB0", "USB Serial", ""),
             SerialPort("/dev/ttyUSB1", "CP2102 USB to UART Bridge Controller", "esp32")]
    monkeypatch.setattr(server, "list_serial_ports", lambda: list(ports))
    rows = lambda d: (d._form.isRowVisible(d._usb), d._form.isRowVisible(d.address))               # noqa: E731

    dialog = PlatformDialog(None, None, "PLATFORM-01")       # a new platform: as its profile says
    dialog.profile.setText(str(ROTARY))
    assert dialog.how.currentText() == "As the profile says" and rows(dialog) == (False, False)
    assert dialog.platform() == Platform("PLATFORM-01", str(ROTARY), "", "")
    dialog.how.setCurrentIndex(1)                           # on a USB cable: the first port, and what its maker says it is
    assert rows(dialog) == (True, False) and "2 s" in dialog.note.text()
    assert [dialog.usb_port.itemText(i) for i in range(3)] == ["/dev/ttyACM0  -  Arduino Uno", "/dev/ttyUSB0  -  USB Serial",
                                                              "/dev/ttyUSB1  -  CP2102 USB to UART Bridge Controller"]
    assert [dialog.usb_board.itemText(i) for i in range(2)] == ["ESP32", "Arduino"]
    assert dialog.platform().address == "serial:///dev/ttyACM0?board=arduino"
    dialog.usb_port.setCurrentIndex(2)                      # a CP2102: an ESP32 dev board
    assert dialog.platform().address == "serial:///dev/ttyUSB1?board=esp32"
    dialog.usb_port.setCurrentIndex(1)                      # a CH340 says nothing: the kind stays, and is chosen by hand
    assert dialog.platform().address == "serial:///dev/ttyUSB0?board=esp32"
    dialog.usb_board.setCurrentIndex(1)
    dialog.usb_board.activated.emit(1)
    assert dialog.platform().address == "serial:///dev/ttyUSB0?board=arduino"
    dialog.usb_port.setCurrentIndex(2)                      # chosen by hand: a port's maker no longer changes it
    assert dialog.platform().address == "serial:///dev/ttyUSB1?board=arduino"
    dialog.usb_port.setEditText("COM7")                     # a port that is not listed is typed
    assert dialog.platform().address == "serial://COM7?board=arduino"
    dialog.usb_port.setEditText("/dev/ttyACM0  -  Arduino U")
    assert dialog.platform().address == "serial:///dev/ttyACM0?board=arduino"
    dialog.usb_port.setEditText("  ")                       # none: said, and the dialog stays
    dialog.accept()
    assert dialog.result() == 0 and "USB port" in dialog.note.text()
    ports.append(SerialPort("/dev/ttyACM1", "Arduino Mega 2560", "arduino"))
    dialog._list_ports(dialog._port())                      # "Look again", after plugging the board in
    assert dialog.usb_port.count() == 4 and dialog.platform().address == "serial:///dev/ttyACM0?board=arduino"
    dialog.accept()
    assert dialog.result() == 1
    dialog.how.setCurrentIndex(2)
    dialog.address.setText(" udp://192.168.10.101:47000 ")
    assert rows(dialog) == (False, True) and dialog.platform().address == "udp://192.168.10.101:47000"
    dialog.deleteLater()

    for address, how, back in (("serial:///dev/ttyUSB9?baud=921600", 1, "serial:///dev/ttyUSB9?board=esp32"),   # as 3.5 wrote it
                               ("serial://COM3?board=arduino", 1, "serial://COM3?board=arduino"),
                               ("serial:///dev/ttyUSB0?baud=460800", 2, "serial:///dev/ttyUSB0?baud=460800"),
                               ("udp://192.168.10.101:47000", 2, "udp://192.168.10.101:47000"), ("", 0, "")):
        dialog = PlatformDialog(None, Platform("SEAT-A", str(ROTARY), address), "PLATFORM-01")
        assert dialog.how.currentIndex() == how and dialog.platform() == Platform("SEAT-A", str(ROTARY), back, "")
        dialog.deleteLater()
    monkeypatch.setattr(server, "list_serial_ports", lambda: [])
    dialog = PlatformDialog(None, None, "PLATFORM-01")       # nothing plugged in
    dialog.how.setCurrentIndex(1)
    assert dialog.usb_port.count() == 0 and "no USB port found" in dialog.usb_port.lineEdit().placeholderText()
    dialog.deleteLater()
    app.processEvents()

    assert board_text(Platform("P", "p.toml")) == "the profile's address"
    assert board_text(Platform("P", "p.toml", "serial:///dev/ttyACM0?board=arduino")) == "Arduino on /dev/ttyACM0"
    assert board_text(Platform("P", "p.toml", "serial://COM3?baud=921600")) == "ESP32 on COM3"
    assert board_text(Platform("P", "p.toml", "udp://192.168.10.101:47000")) == "udp://192.168.10.101:47000"
    assert board_text(Platform("P", "p.toml", "serial://COM3?board=arduino", "simulation")) == "simulated"


def test_the_editor_opens_the_window_and_offers_its_export(app, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from fivedx_studio.gui.main_window import StudioWindow

    monkeypatch.setenv("FIVEDX_THEATRE", str(tmp_path / "theatre"))
    main = StudioWindow()
    main.show()
    try:
        assert main.btn_server.text() == "Add it to the theatre" and main.server is None
        win = main.show_server()
        assert win is main.server and main.page == "theatre" and win.theatre.folder == (tmp_path / "theatre").resolve()
        assert main.show_server() is win                               # the same window again
        assert win.suggested_files() == ("", "")
        main.last_export = str(tmp_path / "ride.motion")
        main.attached_video = str(tmp_path / "ride.mp4")
        assert win.suggested_files() == (str(tmp_path / "ride.mp4"), str(tmp_path / "ride.motion"))
        _wait(app, lambda: bool(win.news), what="first news")
        assert not win.up()

        # the venue's patch: made on the page Venue, one press away from the theatre
        assert _entries(win) == ["A file…", "Make one on the page Venue"] and main.theatre_sends() == ""
        patch = tmp_path / "venue.toml"
        patch.write_text(VENUE.read_text())
        venue = main.show_venue()
        venue.open_path(str(patch))
        menu = venue.btn_more.entries()
        next(a for a in menu.actions() if a.text() == "Run these devices with every show of the theatre").trigger()
        menu.deleteLater()
        assert main.page == "theatre" and win.theatre.settings.patch == str(patch)
        assert venue.save()                                            # the Editor's patch now as well
        assert "venue.toml was changed: the theatre starts with it." in win.status.text()
        assert _entries(win) == ["A file…", "Change venue.toml on the page Venue", "No effects"]
        win.set_patch("")
        assert _entries(win)[0] == "venue.toml, open in the Editor"
        win.set_patch(patch)
        venue.new()
        win.open_venue()
        assert main.page == "venue" and venue.path == str(patch)

        # two senders to one device: going live asks, and says why
        asked: list[str] = []
        main.ask = lambda _title, text, *_a: bool(asked.append(text))
        main.set_live(True)
        assert main.live is None and "Two senders" not in asked[-1]
        monkeypatch.setattr(win.theatre, "effects_run", lambda: True)
        main.set_live(True)
        assert main.live is None and asked[-1].startswith("The theatre is running and sends to the devices of venue.toml already. Two senders")
    finally:
        main.dirty = False
        main.close()
        app.processEvents()
    assert main.server is None
