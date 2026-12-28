"""The Tools window (every function of the command line, really run), the platform bench, the settings files as
text, and the ways to them from the other windows. Qt offscreen; no board, no network but this computer."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication, QMenu

from fivedx_motion.platform_config import load_platform_config
from fivedx_studio import STATE_MARK, WINDOW_ENV, commands, platforms, self_command
from fivedx_studio.gui import configs, theme
from fivedx_studio.gui.configs import KINDS, ConfigWindow, mistake
from fivedx_studio.gui.jobs import Console, JobView
from fivedx_studio.gui.main_window import StudioWindow
from fivedx_studio.gui.platform import AS_PROFILE, NETWORK, SIMULATED, USB, PlatformWindow
from fivedx_studio.gui.tools import Form, ToolsWindow, written

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "config" / "effects" / "patch.example.toml"
MODEL = platforms.FOLDER / "servo-6dof-micro-simulated.toml"
ARDUINO = platforms.FOLDER / "servo-6dof-micro-arduino.toml"


@pytest.fixture(scope="module")
def app() -> QApplication:
    a = QApplication.instance() or QApplication([])
    theme.apply(a)  # type: ignore[arg-type]
    return a  # type: ignore[return-value]


@pytest.fixture(autouse=True)
def own_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Nothing of these tests goes into the user's 5Dx folder."""
    monkeypatch.setenv("FIVEDX_THEATRE", str(tmp_path / "5Dx" / "theatre"))
    return tmp_path / "5Dx"


def until(app: QApplication, cond: Any, timeout: float = 60.0) -> None:
    end = time.time() + timeout
    while not cond() and time.time() < end:
        app.processEvents()
        time.sleep(0.005)
    assert cond(), "timed out"


def ended(app: QApplication, view: JobView | None, code: int = 0) -> str:
    assert view is not None
    until(app, lambda: not view.running)
    assert view.job is not None and view.job.code == code, view.text()
    return view.text()


def chosen(win: StudioWindow) -> Form | None:
    """The form of the page that is shown."""
    form = getattr(win.frames[win.page].widget, "form", None)
    assert form is None or isinstance(form, Form)
    return form


@pytest.fixture
def tools(app: QApplication) -> Iterator[ToolsWindow]:
    w = ToolsWindow()
    w.show()
    yield w
    w.stop_all(wait=True)
    w.close()
    theme.dispose(w)


@pytest.fixture
def studio(app: QApplication) -> Iterator[StudioWindow]:
    win = StudioWindow()
    win.ask = lambda *_: True
    win.ask_unsaved = lambda _what: "discard"
    win.audio_backend = "null"
    win.show()
    yield win
    win.dirty = False
    for c in win.configs.values():
        c.ask_discard = lambda: "discard"
    if win.interaction is not None:
        win.interaction.ask_discard = lambda: "discard"
    win.close()
    theme.dispose(win.venue, win.interaction, win.server, win)


# ------------------------------------------------------------------ the Tools window
def test_every_function_has_an_entry_and_a_form(tools: ToolsWindow) -> None:
    assert set(tools.items) == {c.id for c in commands.every()}
    for c in commands.every():
        form = tools.choose(*c.id)
        assert isinstance(form, Form) and form.command is c
        assert set(form.entries) == {f.dest for f in c.all_fields}
        assert form.line.text().startswith(f"5dx {c.part.name}")
        assert form.btn_run.text() == ("Start" if c.runs else "Run")


def test_what_is_typed_becomes_the_command(tools: ToolsWindow) -> None:
    form = tools.choose("controller", "pose")
    form.entries["platform"].set("/a b/p.toml")
    heave, roll = form.entries["pose"].pose[2], form.entries["pose"].pose[3]
    heave.setText("-3")                                          # millimetres and degrees, as people measure
    roll.setText("2")
    assert form.line.text() == "5dx controller pose --platform '/a b/p.toml' --pose 0,0,-0.003,0.0349066,0,0"
    form.entries["pose"].set("-0.01,0,0,0,0,0.0174533")
    assert form.entries["pose"].pose[0].text() == "-10" and form.entries["pose"].pose[5].text() == "1"
    assert "--pose=-0.01,0,0,0,0,0.0174" in form.line.text()
    form = tools.choose("live", "run", source="forza", axis=["yaw=-1", "roll=0"], platform=["a.toml", "b.toml"], window=False)
    assert "--axis yaw=-1 --axis roll=0" in form.line.text() and "--platform a.toml --platform b.toml" in form.line.text()
    assert "--no-window" in form.line.text() and "Data Out" in form.note.text()
    form.entries["window"].set(True)
    assert "--window" in form.line.text() and "--no-window" not in form.line.text()


def test_something_missing_is_said_and_nothing_starts(tools: ToolsWindow) -> None:
    form = tools.choose("controller", "nudge", platform="", actuator="1", by="")
    assert tools.run_form() is None and tools.views() == []
    assert form.problem.text() == "Platform profile is missing." and not form.problem.isHidden()
    form.entries["platform"].set(str(MODEL))
    form.entries["by"].set("five")
    assert tools.run_form() is None and "invalid float value" in form.problem.text()


def test_the_search_finds_functions_by_their_words_and_options(tools: ToolsWindow) -> None:
    def shown() -> set[tuple[str, ...]]:
        return {name for name, item in tools.items.items() if not item.isHidden()}

    tools.search.setText("godot")
    assert shown() == {("play", "addon")}
    tools.search.returnPressed.emit()
    assert tools.form is not None and tools.form.command.id == ("play", "addon")
    tools.search.setText("back up")
    assert ("server", "backup") in shown()
    tools.search.setText("--no-multicast")
    assert shown() == {("fx", "monitor")}
    tools.choose("live", "run")                                  # chosen from a menu: the search does not hide it
    assert tools.search.text() == "" and len(shown()) == len(tools.items)


def test_a_function_runs_and_says_how_it_ended(app: QApplication, tools: ToolsWindow) -> None:
    view = tools.start("controller", "check-platform", platform=str(MODEL))
    text = ended(app, view)
    assert "configuration OK" in text and text.splitlines()[0].startswith("$ 5dx controller check-platform")
    assert view is not None and view.state.text() == "done" and view.btn_stop.isHidden() and not view.btn_again.isHidden()
    again = tools.start("controller", "check-platform", platform=str(MODEL.with_name("nothing.toml")))
    assert again is view                                         # the same function again: the same tab
    ended(app, view, 2)
    assert view.state.text() == "ended with an error"


def test_a_running_function_takes_keys_and_stops_as_with_ctrl_c(app: QApplication, tools: ToolsWindow) -> None:
    counts: list[int] = []
    tools.running_changed.connect(counts.append)
    view = tools.start("live", "run", source="demo", platform=[str(MODEL)], simulate=True, no_sound=True, window=False)
    assert view is not None
    until(app, lambda: "running" in view.now.text() or "resuming" in view.now.text())
    assert tools.running() == 1 and counts[-1] == 1 and [b.text() for b in view.key_buttons][:3] == ["Hold / release", "Weaker", "Stronger"]
    view.press(" ")
    until(app, lambda: "held by the operator" in view.now.text())
    view.press(" ")
    until(app, lambda: "held" not in view.now.text())
    started = time.time()
    view.stop()
    text = ended(app, view)
    assert time.time() - started < 10 and "PLATFORM-01: STOPPED" in text and "- stopped -" in text
    assert text.count("PLATFORM-01 PLAYING") <= 1                # the status line does not fill the text
    assert view.now.isHidden() and tools.running() == 0 and counts[-1] == 0


def test_two_functions_at_once_a_board_and_what_moves_it(app: QApplication, tools: ToolsWindow, tmp_path: Path) -> None:
    text = (platforms.FOLDER / "servo-6dof-micro-esp32-wifi.toml").read_text(encoding="utf-8")
    profile = tmp_path / "board.toml"
    profile.write_text(platforms.with_board(text, "udp://127.0.0.1:47391"), encoding="utf-8")
    board = tools.start("controller", "esp32-sim", platform=str(profile), port="47391", verbose=True)
    assert board is not None
    until(app, lambda: len(board.text().splitlines()) > 1)
    said = ended(app, tools.start("controller", "nudge", platform=str(profile), actuator="3", by="6", hold="0.2"))
    assert "servo 3: horn up 6.0 deg" in said and "back where it was" in said
    assert tools.running() == 1 and tools.tabs.count() == 2
    tools.tabs.close_tab(tools.tabs.indexOf(board))                  # closing its tab stops it first
    until(app, lambda: tools.tabs.count() == 1)
    assert tools.running() == 0


def test_a_password_goes_through_the_input_and_is_not_kept(app: QApplication, tools: ToolsWindow, own_folder: Path) -> None:
    pytest.importorskip("fastapi")
    from fivedx_studio.theatre import Theatre

    config = str(Theatre().folder / "server.toml")
    assert tools.choose("server", "user", "add").entries["config"].text() == config       # this computer's server ...
    assert not Path(config).exists()                              # ... which was never started: its files are made on the way
    said = ended(app, tools.start("server", "user", "add", username="ravi", role="OPERATOR", password_stdin="long-secret-word"))
    assert "ravi" in ended(app, tools.start("server", "user", "list"))
    tools._save()
    assert "long-secret-word" not in said + tools.memory.read_text(encoding="utf-8")
    assert "--password-stdin" in said


def test_settings_are_there_again_the_next_time(app: QApplication, tools: ToolsWindow) -> None:
    tools.choose("live", "run", source="f1", port="20777", gain="0.4")
    tools.choose("play", "status", key="a-secret-key", url="http://10.0.0.5:47020")
    assert tools.choose("live", "monitor").values()["source"] == "f1"       # the neighbours take over what they share
    tools.close()
    kept = json.loads(tools.memory.read_text(encoding="utf-8"))
    assert kept["live"]["port"] == "20777" and "a-secret-key" not in json.dumps(kept)
    other = ToolsWindow()
    assert other.choose("live", "run").values()["gain"] == "0.4"
    assert other.choose("play", "status").values()["url"] == "http://10.0.0.5:47020"
    other.close()
    theme.dispose(other)
    tools.memory.write_text("[broken", encoding="utf-8")
    third = ToolsWindow()
    assert third.kept == {} or set(third.kept) == {"controller", "controller check-platform"}
    third.close()
    theme.dispose(third)


def test_files_that_are_gone_are_not_filled_in_again(tools: ToolsWindow, tmp_path: Path) -> None:
    there = tmp_path / "p.toml"
    there.write_text(MODEL.read_text(encoding="utf-8"), encoding="utf-8")
    old_mount = "/tmp/.mount_5Dx-old/usr/lib/fivedx_extractor/profiles/servo-6dof-micro-arduino.toml"
    tools.kept["controller"] = {"platform": old_mount}
    assert tools._start_values(commands.find("controller", "ik"))["platform"] == str(ARDUINO)      # an example, where it is now
    tools.kept["controller"] = {"platform": "/no/longer/p.toml"}
    assert "platform" not in tools._start_values(commands.find("controller", "ik"))
    tools.kept["live"] = {"platform": [str(there), "/gone.toml"]}
    assert tools._start_values(commands.find("live", "run"))["platform"] == [str(there)]


def test_what_a_function_has_written_is_offered(app: QApplication, tools: ToolsWindow, tmp_path: Path) -> None:
    out = tmp_path / "live.toml"
    view = tools.start("live", "example-config", output=str(out))
    ended(app, view)
    assert out.is_file() and view is not None and any(str(out) in k for k in view._links)
    embed = commands.find("fx", "embed")
    assert written(embed, {"motion": "/a/b.motion", "effects": "x"}, tmp_path) == [Path("/a/b.motion")]
    assert written(commands.find("extract", "generate"), {"video": "/a/b.mp4", "output": "c.motion"}, tmp_path) == [tmp_path / "c.motion"]


def test_the_console_keeps_lines_and_shows_what_is_written_over() -> None:
    c = Console()
    now: list[str] = []
    c.now.connect(now.append)
    c.add("one\ntw")
    c.add("o\r\nrunning 1")                                       # a line's end of Windows, in one piece
    assert c.toPlainText() == "one\ntwo"
    c.add("\rrunning 2\rrunning 3")
    assert now[-1] == "running 3" and c.toPlainText() == "one\ntwo"
    c.add("\r")
    c.add("\nthree\n")                                           # ... and in two
    assert c.toPlainText() == "one\ntwo\nrunning 3\nthree" and now[-1] == ""
    c.add("\rlast")
    c.finish()
    assert c.toPlainText().endswith("three\nlast") and now[-1] == ""


# ------------------------------------------------------------------ from the main window
def test_every_function_is_in_the_menus(studio: StudioWindow, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[str, ...]] = []

    class Recorder:
        def focus_search(self) -> None:
            asked.append(("search",))

    def shown(*name: str, **_values: Any) -> None:
        commands.find(*name)
        asked.append(name)

    monkeypatch.setattr(studio, "show_function", shown)
    monkeypatch.setattr(studio, "show_tools", lambda visible=True: Recorder())
    menus = {a.text().replace("&", ""): a.menu() for a in studio.menuBar().actions()}
    assert list(menus) == ["File", "Edit", "Motion", "Effects", "Live", "Server", "View", "Tools", "Help"]
    for sub in menus["Tools"].actions():
        if sub.menu() is not None and sub.text() != "Settings files":
            sub.menu().aboutToShow.emit()
            for entry in sub.menu().actions():
                entry.trigger()
    assert set(asked) == {c.id for c in commands.every() if not c.developer}
    # the direct ways in the other menus lead somewhere too
    asked.clear()
    for menu, entry in (("Motion", "Dry run: a motion file on a simulated platform…"), ("Live", "Live show: watch what the game sends…"),
                        ("Live", "Interactive show: plug-in for a Godot game…"), ("Server", "Back up…"), ("Tools", "All functions…")):
        next(a for a in menus[menu].actions() if a.text() == entry).trigger()
    accounts = next(a for a in menus["Server"].actions() if a.text() == "Accounts").menu()
    for a in accounts.actions():
        a.trigger()
    assert asked[:5] == [("controller", "play-local"), ("live", "monitor"), ("play", "addon"), ("server", "backup"), ("search",)]
    assert len(asked) == 5 + 6


def test_what_the_editor_has_open_is_filled_in(app: QApplication, studio: StudioWindow, media: dict[str, Path], tmp_path: Path) -> None:
    studio.open_video(str(media["stereo"]))
    until(app, lambda: studio.project.video is not None and studio._thread is None)
    studio.load_patch(str(PATCH))
    profile = tmp_path / "mine.toml"
    profile.write_text(MODEL.read_text(encoding="utf-8"), encoding="utf-8")
    studio._load_profile(str(profile))
    studio.last_export = str(tmp_path / "out.motion")
    studio.in_pid.setValue(7)
    t = studio.show_tools()
    assert t.choose("extract", "info").values()["video"] == str(media["stereo"])
    made = t.choose("extract", "generate").values()
    assert made["video"] == str(media["stereo"]) and made["programme_id"] == "7"
    played = t.choose("controller", "play-local").values()
    assert played["platform"] == str(profile) and played["file"] == studio.last_export
    assert t.choose("fx", "check-patch").values()["patch"] == str(PATCH)
    assert t.choose("stream", "serve").values()["paths"] == [str(media["stereo"])]
    live = t.choose("live", "run")
    assert live.values()["platform"] == [str(profile)]           # without one, nothing would move
    live.entries["config"].add(str(tmp_path / "live.toml"))      # a settings file has its own
    assert live.values()["platform"] == [] and live.values()["config"].endswith("live.toml")
    menu = QMenu()
    t.choose("controller", "check-platform").entries["platform"]._fill_menu(menu)
    texts = [a.text() for a in menu.actions()]
    assert "The Editor's platform  (mine.toml)" in texts and "Example: Hydraulic" in texts and "New from the example…" in texts


@pytest.mark.skipif(sys.platform == "win32", reason="signals")
def test_a_show_goes_to_rest_also_where_ctrl_c_was_switched_off() -> None:
    """A script that starts the Editor in the background ("5dx &") leaves it, and what it starts, without Ctrl+C."""
    process = subprocess.Popen(
        [*self_command(), "live", "run", "--source", "demo", "--platform", str(platforms.FOLDER / "servo-6dof-micro-simulated.toml"),
         "--simulate", "--no-sound", "--no-window"], env={**os.environ, WINDOW_ENV: "1"}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
    assert process.stdin is not None and process.stdout is not None
    try:
        for line in process.stdout:
            if line.startswith(STATE_MARK) and '"running"' in line:
                break
        process.stdin.write("\x03")
        process.stdin.flush()
        rest, _ = process.communicate(timeout=10)
    finally:
        process.kill()
    assert process.returncode in (0, 130) and "STOPPED" in rest


def test_running_functions_show_in_the_main_window_and_end_with_it(app: QApplication, studio: StudioWindow) -> None:
    view = studio.show_tools().start("controller", "modbus-sim", platform=str(platforms.FOLDER / "crank-6dof-one-seat-modbus.toml"), port="15502")
    assert view is not None
    until(app, lambda: not studio.btn_running.isHidden())
    assert studio.btn_running.text() == "1 running"
    asked: list[str] = []
    studio.ask = lambda _title, text, *_: bool(asked.append(text))   # "Cancel": the window stays
    assert not studio.close() and "1 function is still running" in asked[0] and view.running
    studio.ask = lambda *_: True
    ends: list[int] = []
    view.ended.connect(ends.append)
    assert studio.close() and ends in ([0], [130])               # it was asked to end, and ended by itself


def test_all_settings_of_the_analysis(app: QApplication, studio: StudioWindow, tmp_path: Path) -> None:
    w = studio.show_analysis_settings()
    data = json.loads(w.text())
    assert data == studio.project.extraction.settings.to_dict() and not w.dirty
    data["cueing"]["tilt_lp_hz"] = 0.3                           # not on the Programme tab
    data["cueing"]["translation_hp_hz"] = 0.512345               # finer than its field shows
    data["cueing"]["global_gain"] = 1.25
    w.edit.setPlainText(json.dumps(data))
    w.ask_save_name = lambda: str(tmp_path / "a.json")
    assert w.use()
    studio._apply_settings()
    c = studio.project.extraction.settings.cueing
    assert (c.tilt_lp_hz, c.translation_hp_hz, c.global_gain) == (0.3, 0.512345, 1.25)
    assert studio.in_gain.value() == 1.25 and studio.in_hp.value() == pytest.approx(0.51)
    studio.in_hp.setValue(0.6)                                   # changed by hand: that counts
    studio._apply_settings()
    assert c.translation_hp_hz == 0.6


# ------------------------------------------------------------------ settings files as text
def test_the_bundled_examples_are_those_in_config() -> None:
    for name, package in (("controller", "fivedx_motion"), ("server", "fivedx_server")):
        assert (ROOT / "config" / f"{name}.example.toml").read_text(encoding="utf-8") == \
            (ROOT / "src" / package / f"{name}.example.toml").read_text(encoding="utf-8")
        assert configs.examples(name)[0][2]().startswith("# 5Dx")


@pytest.mark.parametrize("kind", list(KINDS))
def test_every_example_is_well_written_and_shown_in_colour(app: QApplication, kind: str) -> None:
    w = ConfigWindow(kind)
    found = configs.examples(kind, str(ARDUINO))
    assert found
    for _group, title, text in found:
        assert mistake(text(), KINDS[kind].files == commands.JSON) == ("", 0), title
        w.new(text())
        blocks = [w.edit.document().findBlockByNumber(i) for i in range(4)]
        assert not w.dirty and any(b.layout().formats() for b in blocks)
    w.btn_example.setChecked(True)
    assert w.example.toPlainText()
    w.close()
    theme.dispose(w)


def test_the_first_example_of_a_show_can_run_as_it_is(app: QApplication, studio: StudioWindow, own_folder: Path) -> None:
    studio._load_profile(str(platforms.FOLDER / "electric-3dof-seat-esp32.toml"))
    for kind in ("live", "play"):
        w = studio.show_config(kind)
        data = tomllib.loads(w.text())
        assert data["platforms"][0]["config"] == str(own_folder / "platforms" / "electric-3dof-seat-esp32.toml")
        assert "controller" not in data.get("live", {}) and data["cueing"]["gain"] == 0.7
        w.ask_save_name = lambda k=kind: str(own_folder / f"{k}.toml")
        assert w.check()
        text = ended(app, w.job)
        assert "PLATFORM-01" in text and w.path == str(own_folder / f"{kind}.toml") and not w.dirty
        w._use_in_tools((kind, "run"))
        form = chosen(studio)
        assert form is not None and form.command.id == (kind, "run") and form.values()["config"] == w.path


def test_a_mistake_is_shown_with_its_line_and_changes_are_not_lost(app: QApplication, tmp_path: Path) -> None:
    w = ConfigWindow("live")
    path = tmp_path / "live.toml"
    path.write_text("[live]\nhold = true\n", encoding="utf-8")
    assert w.open_path(str(path)) and not w.dirty and w.windowTitle() == "Live show: live.toml"
    colours = [w.edit.document().findBlockByNumber(n).layout().formats() for n in (0, 1)]
    assert colours[0][0].format.foreground().color().name() == theme.DONE and len(colours[1]) == 2      # a section; a name and its value
    w.edit.setPlainText("[live]\nhold = maybe\n")
    assert w.dirty and w.windowTitle().endswith("•")
    until(app, lambda: w.state.text().startswith("Line 2:"))
    w.ask_discard = lambda: "cancel"
    assert not w.open_path(str(path)) and not w.close() and "maybe" in w.text()
    w.ask_discard = lambda: "save"
    assert w.new("# other\n") and "maybe" in path.read_text(encoding="utf-8")
    w.open_path(str(path))
    cursor = w.edit.textCursor()
    cursor.setPosition(0)
    w.edit.setTextCursor(cursor)
    w.edit.insertPlainText('patch = "old.toml"\n')
    cursor.setPosition(12)
    w.edit.setTextCursor(cursor)
    w.insert("C:\\my\\new.toml")                                  # in place of the text at the cursor, written for TOML
    assert tomllib.loads(w.text().replace("maybe", "true"))["patch"] == "C:\\my\\new.toml"
    w.words.setText("hold")
    assert w.find_next() and w.edit.textCursor().selectedText() == "hold"
    w.ask_discard = lambda: "discard"
    assert w.close()
    theme.dispose(w)


def test_an_example_of_the_program_is_not_edited_in_place(app: QApplication, own_folder: Path) -> None:
    w = ConfigWindow("platform")
    assert w.open_path(str(ARDUINO)) and w.path == str(own_folder / "platforms" / ARDUINO.name)
    row = next(n for n, line in enumerate(w.text().splitlines()) if line.startswith("  ["))
    formats = w.edit.document().findBlockByNumber(row).layout().formats()
    assert {f.format.foreground().color().name() for f in formats} == {theme.ATTENTION}                  # a row of numbers, no section
    w.close()
    theme.dispose(w)


def test_a_venue_patch_as_text_and_in_its_window(app: QApplication, studio: StudioWindow, tmp_path: Path) -> None:
    venue = studio.show_venue()
    menu = venue.btn_more.entries()
    next(a for a in menu.actions() if "ESP32 boards" in a.text() and a.text().startswith("New")).trigger()
    assert venue.data["output"]["protocol"] == "esp32" and venue.dirty and not venue.problems
    assert venue.save_to(str(tmp_path / "venue.toml"))
    next(a for a in menu.actions() if a.text() == "The patch as text…").trigger()
    text = studio.configs["patch"]
    assert text.path == venue.path
    text.edit.setPlainText(text.text().replace("refresh_hz = 40", "refresh_hz = 30"))
    assert text.save() and venue.data["output"]["refresh_hz"] == 30 and not venue.dirty      # what is saved there is seen here
    next(a for a in menu.actions() if a.text().startswith("Check it")).trigger()
    view = studio.show_tools().views()[-1]
    assert "patch OK" in ended(app, view)


def test_an_interactive_show_from_its_window(app: QApplication, studio: StudioWindow, tmp_path: Path) -> None:
    from fivedx_play.config import EXAMPLE

    window = studio.show_interaction()
    path = tmp_path / "play.toml"
    path.write_text(configs._here(EXAMPLE, str(MODEL), 2), encoding="utf-8")
    window.open_path(path)
    actions = {a.text(): a for a in window.btn_run.entries().actions()}
    actions["Check this show"].trigger()
    assert "this configuration can run" in ended(app, studio.show_tools().views()[-1])
    actions["Run it…"].trigger()
    form = chosen(studio)
    assert studio.page == "interactive" and form is not None and form.command.id == ("play", "run") and form.values()["config"] == str(path)
    actions["Plug-in for a Godot game…"].trigger()
    form = chosen(studio)
    assert form is not None and form.command.id == ("play", "addon")
    actions["All settings of the file, as text…"].trigger()
    text = studio.configs["play"]
    text.edit.setPlainText(text.text().replace('title = "Asteroid run"', 'title = "Other"'))
    assert text.save() and window.path == str(path) and not window.dirty


# ------------------------------------------------------------------ the platforms
def test_an_example_moves_in_the_view_and_on_a_simulated_board(app: QApplication) -> None:
    w = PlatformWindow()
    w.show()
    assert w.example is not None and w.example.file == ARDUINO and len(w._items()) == len(platforms.examples())
    w.search.setText("hydraulic three")
    assert [i.text(0) for i in w._items() if not i.isHidden()] == ["Theatre floor, 12 seats"]
    w.search.clear()
    w.sliders["roll"].setValue(250)
    limits = w.example.config.limits
    assert w.view.pose[3] == pytest.approx(limits.position_max[3] / 2) and w.inside and "within" in w.reach.text()
    for axis in w.sliders:
        w.sliders[axis].setValue(500)                            # every direction to its end at once
    assert not w.inside and not w.btn_pose.isEnabled()
    w.neutral()
    assert np.allclose(w.view.pose, 0)
    w.nudge(2, 5)
    assert abs(w.view.pose).max() > 0                            # the view shows what one actuator does
    assert "servo 2: horn up 5.0 deg" in ended(app, w.job)
    w.sliders["heave"].setValue(-250)
    w.move_to_pose()
    ended(app, w.job)
    w.check()
    assert "configuration OK" in ended(app, w.job)
    seat = next(e for e in platforms.examples() if e.file.stem == "pneumatic-onoff-2dof-seat-esp32")
    w.show_profile(seat)                                         # valves: no single steps, only the directions it has
    assert w.btn_all.isHidden() and w.sliders["surge"].isHidden() and not w.sliders["roll"].isHidden()
    w.close()
    theme.dispose(w)


def test_all_actuators_one_after_the_other_and_stop(app: QApplication) -> None:
    w = PlatformWindow()
    w.show()
    w.show_profile(next(e for e in platforms.examples() if e.file.stem == "servo-2dof-micro-arduino"))
    w.step.setValue(4)
    w.nudge_all()
    until(app, lambda: w.job.text().count("back where it was") == 2 and not w.job.running)
    w.show_profile(next(e for e in platforms.examples() if e.file.stem == "servo-6dof-micro-arduino"))
    w.nudge_all()
    until(app, lambda: "servo 1" in w.job.text().split("- done -")[-1])
    w.job.stop()
    until(app, lambda: not w.job.running)
    app.processEvents()
    assert w._queue == [] and "servo 3" not in w.job.text().split("- done -")[-1]
    w.close()
    theme.dispose(w)


def test_an_example_is_used_with_the_chosen_board(app: QApplication, studio: StudioWindow, own_folder: Path) -> None:
    w = studio.show_platforms()
    assert w.board.how.currentIndex() == SIMULATED
    w.board.how.setCurrentIndex(USB)
    w.board.choose_port("/dev/ttyTEST7", "arduino")
    path = w.use()
    assert path == str(own_folder / "platforms" / ARDUINO.name)
    cfg = load_platform_config(path)
    assert cfg.address == "serial:///dev/ttyTEST7?board=arduino" and cfg.driver == "esp32"
    assert studio.project.extraction.profile.source == path and studio.lbl_profile.text() == cfg.name
    assert studio.lbl_profile.toolTip() == path
    assert "My platforms" in {w.tree.topLevelItem(i).text(0) for i in range(w.tree.topLevelItemCount())}
    asked: list[str] = []
    w.ask = lambda _t, text, *_: bool(asked.append(text))         # "Use the one there": it stays
    w.board.how.setCurrentIndex(SIMULATED)
    w.show_profile(next(e for e in platforms.examples() if e.file == ARDUINO))
    assert w.use() == path and asked and load_platform_config(path).address == cfg.address
    w.board.how.setCurrentIndex(NETWORK)
    w.board.address.clear()
    assert w.use() is None and "address is missing" in w.job.text()
    w.test(str(ARDUINO), "udp://10.0.0.9:47000")
    assert w.board.how.currentIndex() == NETWORK and w.board.address.text() == "udp://10.0.0.9:47000"
    w.test(str(ARDUINO), "serial:///dev/ttyTEST9?board=arduino")
    assert w.board.how.currentIndex() == USB and w.board.chosen_address() == "serial:///dev/ttyTEST9?board=arduino"
    w.test(str(ARDUINO))
    assert w.board.how.currentIndex() == AS_PROFILE and w._test_file() == str(ARDUINO)


def test_the_theatre_window_has_the_rest(app: QApplication, studio: StudioWindow, own_folder: Path) -> None:
    pytest.importorskip("fastapi")
    from fivedx_studio.theatre import Platform

    server = studio.show_server()
    assert server.set_platform(Platform("PLATFORM-01", str(MODEL), "", "simulation"))
    server.platforms.selectRow(0)
    server.test_platform()
    assert studio.platforms is not None and studio.platforms.example is not None and studio.platforms.example.file == MODEL
    actions = {a.text(): a for a in server.btn_more.entries().actions()}
    next(a for a in actions["Accounts"].menu().actions() if a.text() == "List").trigger()
    view = studio.show_tools().views()[-1]
    ended(app, view)                                              # made on the way: the theatre was never started
    written_files = (own_folder / "theatre" / "server.toml").read_text(encoding="utf-8")
    assert server.theatre.settings.admin_password in written_files and server.theatre.settings.admin_password
    actions["Keys for devices…"].trigger()
    form = studio.show_tools().form
    assert form is not None and form.values()["config"] == str((own_folder / "theatre" / "server.toml").resolve())
    form.entries["device_ids"].set("VR-01 VR-02")
    text = ended(app, studio.show_tools().run_form())
    assert "VR-01" in text and "VR-02" in text
