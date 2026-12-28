"""The frame of the window: its places, the search, pages in windows of their own, the look, what is remembered,
and the pages that show a running live, interactive or streamed show (really run, on simulated platforms)."""

from __future__ import annotations

import gc
import json
import os
import queue
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

import shiboken6
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSlider

from fivedx_fx import Cue
from fivedx_motion.motionfile import read_motion
from fivedx_studio import STATE_MARK, commands, platforms, tell_window
from fivedx_studio.gui import configs, icons, theme
from fivedx_studio.gui.editing import dspin
from fivedx_studio.gui.main_window import GROUP_FX, GROUP_MOTION, StudioWindow
from fivedx_studio.gui.shell import HOMES, PLACES, STAGES, entries
from fivedx_studio.gui.showing import InteractivePage, LivePage, Overview, StreamPage
from fivedx_studio.gui.widgets import GOOD, OFF, Segmented, Switch, Table, ValueRow, axis_text, counted, signed
from fivedx_studio.preferences import RECENT_LIMIT, Preferences, own_folder

SIMULATED = platforms.FOLDER / "servo-6dof-micro-simulated.toml"


@pytest.fixture(scope="module")
def app() -> QApplication:
    a = QApplication.instance() or QApplication([])
    theme.apply(a)  # type: ignore[arg-type]
    return a  # type: ignore[return-value]


@pytest.fixture(autouse=True)
def mine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Folders and preferences of this test's own."""
    monkeypatch.setenv("FIVEDX_THEATRE", str(tmp_path / "5Dx" / "theatre"))
    monkeypatch.setenv("FIVEDX_PREFERENCES", str(tmp_path / "editor.json"))
    return tmp_path


@pytest.fixture
def win(app: QApplication, mine: Path) -> Iterator[StudioWindow]:
    w = StudioWindow()
    w.ask = lambda *_: True
    w.ask_unsaved = lambda _what: "discard"
    w.audio_backend = "null"
    w.resize(1366, 768)
    w.show()
    yield w
    w.dirty = False
    w.close()
    theme.dispose(w.venue, w.interaction, w.server, w)
    if theme.SCHEME != "dark" or theme.ACCENT_NAME != theme.DEFAULT_ACCENT:
        theme.apply(app, "dark", theme.DEFAULT_ACCENT)


def until(app: QApplication, cond: Any, timeout: float = 60.0) -> None:
    end = time.time() + timeout
    while not cond() and time.time() < end:
        app.processEvents()
        time.sleep(0.005)
    assert cond(), "timed out"


def spin(app: QApplication, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


# ------------------------------------------------------------------ what is remembered
def test_preferences_are_kept_and_a_broken_file_is_no_harm(mine: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file = mine / "sub" / "editor.json"
    p = Preferences(scheme="light", accent="Coral", scale=1.25, folder=str(mine / "mine"))
    for n in range(RECENT_LIMIT + 3):
        (mine / f"{n}.mp4").write_bytes(b"x")
        p.remember(mine / f"{n}.mp4")
    p.remember(mine / "5.mp4")                                    # again: first, and only once
    p.layout["upright"] = [300, 400]
    p.save(file)
    q = Preferences.load(file)
    assert (q.scheme, q.accent, q.scale, q.layout) == ("light", "Coral", 1.25, {"upright": [300, 400]})
    assert len(q.recent) == RECENT_LIMIT and q.recent[0].endswith("5.mp4") and len(set(q.recent)) == len(q.recent)
    (mine / "5.mp4").unlink()
    assert q.recent_files()[0].name == f"{RECENT_LIMIT + 2}.mp4"   # what is gone is not offered
    data = json.loads(file.read_text(encoding="utf-8"))
    data.update(scale=1, menu_bar="yes", recent=["a", 5], unknown=True, layout={"a": "b", "c": [1]})
    file.write_text(json.dumps(data), encoding="utf-8")
    q = Preferences.load(file)                                     # a value of the wrong kind is as if it were missing
    assert q.scale == 1.0 and q.menu_bar is False and q.recent == ["a"] and q.layout == {"c": [1]}
    file.write_text("{broken", encoding="utf-8")
    assert Preferences.load(file) == Preferences() == Preferences.load(mine / "nothing.json")
    (mine / "a file").write_text("x", encoding="utf-8")
    Preferences().save(mine / "a file" / "editor.json")            # a place that cannot be written: no error
    # your folder: where it was chosen, else ~/5Dx
    monkeypatch.setenv("FIVEDX_PREFERENCES", str(mine / "p.json"))
    monkeypatch.setenv("HOME", str(mine / "home"))
    assert own_folder() == mine / "home" / "5Dx"
    Preferences(folder=str(mine / "elsewhere")).save()
    assert own_folder() == mine / "elsewhere"


def test_the_state_of_a_show_is_told_to_the_window_only(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    tell_window({"state": "running"})
    assert capsys.readouterr().out == ""                           # in a terminal: nothing
    monkeypatch.setattr("fivedx_studio._typed", queue.Queue())     # (what a process has that the window has started)
    tell_window({"state": "running", "gain": 0.5})
    out = capsys.readouterr().out
    assert out.startswith(STATE_MARK) and out.endswith("\n") and json.loads(out[len(STATE_MARK):]) == {"state": "running", "gain": 0.5}


# ------------------------------------------------------------------ the places
def test_every_place_opens_and_the_rail_shows_where_one_is(app: QApplication, win: StudioWindow) -> None:
    assert win.page == "start" and win.mode.currentText() == "edit"
    for key, place in PLACES.items():
        widget = win.go(key)
        app.processEvents()
        assert win.page == key and win.stack.currentWidget() is widget and widget.isVisible()
        if place.part:
            assert win.mode.currentText() == place.part and win.rail.buttons[key].isChecked()
        assert all(a.isEnabled() == (key in STAGES) for a in win._workspace_actions)      # Space and letters are the timeline's: elsewhere one types
    assert set(HOMES.values()) <= set(PLACES) and all(p.icon in icons.names() for p in PLACES.values())
    # the workspace is one, arranged for each step
    win.go("check")
    assert [name for name, panel in win.panels.items() if panel.isVisible()] == ["check"]
    # the switch goes back to where one was in that part; preferences and help lead back too
    win.go("venue")
    win.mode.setCurrentText("edit")
    assert win.page == "check"
    win.mode.setCurrentText("show")
    assert win.page == "venue"
    win.go("preferences")
    assert win.btn_preferences.isChecked() and win.part == "show"
    win.go_back()
    assert win.page == "venue" and not win.btn_preferences.isChecked()


def test_the_search_finds_pages_menus_functions_and_files(app: QApplication, win: StudioWindow, mine: Path) -> None:
    film = mine / "Valley flight.mp4"
    film.write_bytes(b"not a film")
    win.prefs.remember(film)
    found = list(entries(win))
    titles = [e.title for e in found]
    assert len(titles) == len(set((e.title, e.where) for e in found))                         # nothing twice
    for command in commands.every():
        assert command.title in titles, command.id
    finder = win.finder
    finder.open()
    assert finder.isVisible() and finder.found[0].title == "Start"                            # nothing typed: the pages
    few = finder.height()
    for words, title in (("fog", "Fog / smoke"), ("valley", "Valley flight.mp4"), ("servo bench", "Platforms"), ("dark light", "Preferences")):
        finder.line.setText(words)
        assert title in [e.title for e in finder.found][:2], (words, [e.title for e in finder.found][:4])
    assert finder.height() < few                                                              # as high as what was found
    finder.line.setText("no such thing")
    assert not finder.found and finder.none.isVisible() and not finder.list.isVisible()
    # arrows and Enter: a function opens with its form, where it is at home
    finder.line.setText("simulated players")
    QTest.keyClick(finder.line, Qt.Key.Key_Return)
    assert not finder.isVisible() and win.page == "interactive"
    page = win.frames["interactive"].widget
    assert isinstance(page, InteractivePage) and page.form is not None and page.form.command.id == ("play", "bots")
    finder.open("venue")
    QTest.keyClick(finder.line, Qt.Key.Key_Escape)
    assert not finder.isVisible() and win.page == "interactive"


def test_a_page_stands_in_a_window_of_its_own_and_comes_back(app: QApplication, win: StudioWindow) -> None:
    venue = win.show_venue()
    frame = win.frames["venue"]
    assert frame.button is not None and not frame.detached
    frame.button.click()
    app.processEvents()
    assert frame.detached and venue.isWindow() and venue.isVisible() and frame.away.isVisible()
    assert win.go("effects") is win.work and venue.isVisible()       # the timeline here, the venue there
    assert win.show_venue() is venue and win.page == "venue" and frame.detached
    venue.close()                                                    # closing its window brings it back
    app.processEvents()
    assert not frame.detached and venue.isVisible() and not venue.isWindow() and frame.away.isHidden()
    frame.detach()
    assert win.close() and not shiboken6.isValid(venue)              # with the main window, everything goes


def test_the_look_changes_at_once_and_is_kept(app: QApplication, win: StudioWindow) -> None:
    win.go("preferences")
    win.set_look(scheme="light", accent="Iris")
    app.processEvents()
    assert theme.SCHEME == "light" and theme.SUBTLE == theme.SCHEMES["light"]["SUBTLE"] and theme.ACCENT == theme.ACCENTS["Iris"][2]
    shot = win.grab().toImage()
    assert shot.pixelColor(shot.width() - 3, shot.height() // 2).lightness() > 200
    win.set_look(scale=1.25)                                          # a size: from the next start on
    assert theme.SCALE == 1.0
    kept = Preferences.load()
    assert (kept.scheme, kept.accent, kept.scale) == ("light", "Iris", 1.25)
    assert not win.menuBar().isVisible()
    win.act_menu_bar.trigger()
    assert win.menuBar().isVisible() and Preferences.load().menu_bar
    win.act_menu_bar.trigger()
    assert not win.menuBar().isVisible()
    for scheme, scale in (("dark", 0.9), ("light", 1.5)):             # the style sheet is complete in every size
        theme.use(scheme, "Gold", scale)
        sheet = theme.style()
        assert "{" in sheet and "px(" not in sheet and "None" not in sheet
    theme.use("light", "Iris", 1.0)


def test_a_file_is_dropped_on_the_window(app: QApplication, win: StudioWindow, media: dict[str, Path]) -> None:
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(media["silent"]))])
    buttons, keys = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(QPoint(300, 300), Qt.DropAction.CopyAction, data, buttons, keys)
    win.dragEnterEvent(enter)
    assert enter.isAccepted() and win.drop_hint.isVisible()
    win.dropEvent(QDropEvent(QPointF(300, 300), Qt.DropAction.CopyAction, data, buttons, keys, QEvent.Type.Drop))
    assert not win.drop_hint.isVisible()
    until(app, lambda: win.project.mode == "video" and win._thread is None)
    assert win.page == "video"
    # it is among the recent files, on the first page and in the preferences
    assert Preferences.load().recent_files() == [media["silent"].resolve()]
    win.go("start")
    assert win.recent_card.isVisible() and win.recent_box.count() == 1
    win.clear_recent()
    assert win.recent_card.isHidden() and Preferences.load().recent == []


def test_garbage_is_collected_in_the_thread_of_the_windows_only(app: QApplication, win: StudioWindow) -> None:
    """Collected in the thread of an analysis or a poll, a closed dialog made the program stand still for ever."""
    where: list[threading.Thread] = []

    class Loop:
        def __init__(self) -> None:
            self.me = self                        # garbage that only the collector finds

        def __del__(self) -> None:
            where.append(threading.current_thread())

    def make() -> None:
        for _ in range(3000):
            Loop()

    assert not gc.isenabled()
    worker = threading.Thread(target=make)
    worker.start()
    worker.join()
    assert where == []                            # Python by itself would have collected them there and then
    until(app, lambda: len(where) == 3000, 10.0)
    assert set(where) == {threading.main_thread()}


def test_an_analysis_is_stopped_and_leaves_everything_as_it_was(app: QApplication, win: StudioWindow, media: dict[str, Path]) -> None:
    win.open_path(str(media["stereo"]))
    until(app, lambda: win.project.mode == "video" and win._thread is None)
    win.analyse_all()
    until(app, lambda: win._thread is None and win.project.extraction.raw is not None)
    first, report = win.project.extraction.raw, win.project.extraction.report
    win.start_analysis()
    assert win.btn_cancel.isVisible()
    win.btn_cancel.click()
    until(app, lambda: win._thread is None)
    assert "Stopped" in win.status_text.text() and not win.btn_cancel.isVisible()
    assert win.project.extraction.raw is first and win.project.extraction.report is report and win.btn_export.isEnabled()


def test_the_check_says_what_goes_into_the_file(app: QApplication, win: StudioWindow, media: dict[str, Path], mine: Path) -> None:
    win.open_path(str(media["stereo"]))
    until(app, lambda: win.project.mode == "video" and win._thread is None)
    win.analyse_all()
    until(app, lambda: win._thread is None and win.project.extraction.raw is not None)
    assert win.rail.buttons["motion"].badge == GOOD
    win.add_track("fog")
    win.project.effects.track("fog").cues = [Cue(0.2, 1.0)]
    win._on_edited()
    win.btn_check.click()
    assert win.page == "check" and win.chip_motion.text() == "inside the limits" and win.chip_effects.text() == "inside the limits"
    assert win.table.rowCount() > 10 and "fog" in [win.table_fx.item(r, 0).text() for r in range(win.table_fx.rowCount())]
    out = mine / "ride.motion"
    win._export(str(out))
    assert len(read_motion(out).samples) > 100 and "in this file" not in win.status_text.text() and win.last_export == str(out)
    # what next: the exported file goes into the dry run's form
    win.show_function("controller", "play-local")
    assert win.page == "functions" and win.tools is not None and win.tools.form is not None
    assert win.tools.form.values()["file"] == str(out)


# ------------------------------------------------------------------ shows, really run
def test_a_live_show_on_its_page(app: QApplication, win: StudioWindow) -> None:
    win._load_profile(str(SIMULATED))
    win.go("live")
    page = win.frames["live"].widget
    assert isinstance(page, LivePage) and page.stack.currentIndex() == 0                       # "Nothing is running"
    with pytest.MonkeyPatch.context() as only_asked:
        asked: list[Any] = []
        only_asked.setattr(page, "start", lambda *name, **values: asked.append((name, values)))
        win.go("overview")
        win.show_demonstration()                                                               # goes there and starts the made-up drive
        assert asked == [(("live", "run"), {"source": "demo", "simulate": True})] and win.page == "live"
    view = page.start("live", "run", source="demo", simulate=True, no_sound=True)
    assert view is not None and page.which.isVisible() and page.stack.currentWidget() is page.meters
    assert page.demonstrate() is view and win.tools is not None and win.tools.running() == 1    # what runs is shown, not started twice
    meters = page.meters
    until(app, lambda: meters.state.text() == "Running")
    until(app, lambda: meters.speed.value not in ("–", "0") and abs(meters.platform.pose).max() > 0)
    assert win.btn_running.text() == "1 running" and win.rail.buttons["live"].badge == "live"
    assert meters.platform.profile is not None and "demonstration" in meters.where.text().lower()
    meters.keys.btn_hold.click()
    until(app, lambda: meters.state.text().startswith("Held") and meters.keys.btn_hold.text() == "Go on")
    meters.keys.btn_weaker.click()
    until(app, lambda: meters.keys.gain.text() == "0.95")
    page.which.setCurrentText("output")
    assert page.stack.currentWidget() is page.jobs_card and STATE_MARK not in view.text() and '{"' not in view.text()
    page.which.setCurrentText("show")
    # the overview knows, and leads there
    overview = win.go("overview").findChild(Overview)
    assert overview is not None
    overview.refresh()
    assert overview.live.chip.text() == "running" and overview.running.isVisible() and overview.lbl_nothing.isHidden()
    win._show_job()
    assert win.page == "live"
    meters.keys.btn_stop.click()
    assert meters.keys.btn_stop.text() == "Going to rest…" and not meters.keys.btn_stop.isEnabled()
    until(app, lambda: not view.running)
    app.processEvents()
    assert page.meters.view is None and page.stack.currentWidget() is page.jobs_card and "STOPPED" in view.text()
    assert win.btn_running.isHidden() and win.rail.buttons["live"].badge == ""


def test_an_interactive_show_on_its_page(app: QApplication, win: StudioWindow, mine: Path) -> None:
    pytest.importorskip("websockets")
    file = mine / "play.toml"
    text = configs.examples("play", str(SIMULATED))[0][2]()
    assert "# port = 47020" in text
    file.write_text(text.replace("# port = 47020", "port = 47923"), encoding="utf-8")
    win.go("interactive")
    page = win.frames["interactive"].widget
    assert isinstance(page, InteractivePage)
    assert page.start("play", "run") is None                                                   # a settings file is needed: the form says so
    view = page.start("play", "run", config=str(file), simulate=True, no_sound=True)
    assert view is not None
    meters = page.meters
    until(app, lambda: meters.title_.text() == "Asteroid run")
    assert meters.seats.rowCount() == 2 and meters.seats_on.value == "0 of 2" and "port 47923" in meters.net.text()
    meters.btn_start.click()
    until(app, lambda: meters.state.text() in ("Playing", "Running"))
    until(app, lambda: meters.time.value not in ("–", "0:00"))
    meters.btn_pause.click()
    until(app, lambda: meters.btn_pause.text() == "Resume")
    meters.btn_pause.click()
    meters.keys.btn_hold.click()
    until(app, lambda: meters.state.text() == "On hold")
    meters.keys.btn_stop.click()
    assert meters.keys.btn_stop.text() == "Going to rest…" and not meters.keys.btn_stop.isEnabled()
    until(app, lambda: not view.running)
    app.processEvents()
    assert page.meters.view is None


def test_the_open_film_is_streamed_from_its_page(app: QApplication, win: StudioWindow, media: dict[str, Path]) -> None:
    win.go("stream")
    page = win.frames["stream"].widget
    assert isinstance(page, StreamPage) and not page.btn_stream.isEnabled() and "Open a video first" in page.lbl_film.text()
    win.open_path(str(media["silent"]))
    until(app, lambda: win.project.mode == "video" and win._thread is None)
    win.go("stream")
    assert page.btn_stream.isEnabled() and media["silent"].name in page.lbl_film.text()
    win.start_stream(str(media["silent"]), port=0)
    until(app, win.streaming)
    page.refresh()
    assert page.chip.text() == "streaming" and page.viewers.url.startswith("http://") and page.operator.isVisible()
    assert page.btn_stream.text() == "Stop streaming" and win.rail.buttons["stream"].badge == "live"
    page.btn_stream.click()
    until(app, lambda: not win.streaming())
    page.refresh()
    assert page.chip.text() == "off" and page.viewers.isHidden()


def test_a_function_that_runs_elsewhere_is_shown_and_stopped_from_the_overview(app: QApplication, win: StudioWindow) -> None:
    tools = win.show_tools()
    view = tools.start("controller", "esp32-sim", platform=str(platforms.FOLDER / "servo-6dof-micro-esp32-wifi.toml"), port="47392")
    assert view is not None
    until(app, lambda: view.running and win.btn_running.isVisible())
    overview = win.go("overview").findChild(Overview)
    assert overview is not None
    overview.refresh()
    assert overview.rows.count() == 1
    win.btn_running.click()                                                                    # the only one that runs: straight there
    assert win.page == "functions" and tools.tabs.currentWidget() is view
    view.stop()
    until(app, lambda: not view.running)
    overview.refresh()
    assert overview.rows.count() == 0 and win.btn_running.isHidden()


# ------------------------------------------------------------------ the building blocks
def test_numbers_as_one_says_them() -> None:
    assert [counted(n, "cue") for n in (0, 1, 2)] == ["0 cues", "1 cue", "2 cues"] and counted(2, "axis", "axes") == "2 axes"
    assert [signed(v) for v in (0.2, -0.3, 3.4, -12.0)] == ["0", "0", "+3", "-12"] and signed(-0.04, 1) == "0.0"
    assert (axis_text(2, 0.0125), axis_text(3, 0.0174533), axis_text(0, -0.0001, 1)) == ("+12 mm", "+1.0°", "-0.1 mm")


def test_the_controls(app: QApplication) -> None:
    seg = Segmented([("flat", "Flat"), ("360", "360°")])
    said: list[str] = []
    seg.currentTextChanged.connect(said.append)
    seg.setCurrentText("360")
    seg.setCurrentText("360")                                          # no change: nothing is said
    assert seg.currentText() == "360" and said == ["360"]
    box = dspin(0.0, 3.0, 1.0, 0.05)
    row = ValueRow("Strength", box, "how strong")
    slider = row.findChild(QSlider)
    assert slider is not None
    box.setValue(1.5)
    assert slider.value() == pytest.approx((slider.minimum() + slider.maximum()) / 2, abs=1)      # the slider follows the number
    slider.setValue(slider.maximum())
    assert box.value() == 3.0                                          # ... and the number the slider
    switch = Switch("On")
    switch.resize(200, 30)
    switch.click()
    assert switch.isChecked() and not switch.grab().isNull()
    table = Table(["A", "B"], empty="Nothing yet")
    table.resize(300, 120)
    assert table.rowCount() == 0 and not table.grab().isNull()
    for name in icons.names():
        assert not icons.icon(name).isNull()
    for w in (seg, row, switch, table):
        w.deleteLater()
    assert OFF != GOOD


def test_what_is_added_from_the_search_is_seen_at_once(app: QApplication, win: StudioWindow, media: dict[str, Path]) -> None:
    win.open_video(str(media["stereo"]))
    until(app, lambda: win._thread is None and win.project.video is not None)
    assert win.page == "video" and GROUP_FX in win.timeline.collapsed
    win.finder.open("fog")
    win.finder.run()                                             # "Add effect: Fog"
    assert win.page == "effects" and GROUP_FX not in win.timeline.collapsed
    assert win.timeline.current_lane == "fx:fog"
    win.go("overview")
    win.insert_gesture("jolt")
    assert win.page == "motion" and GROUP_MOTION not in win.timeline.collapsed and win.timeline.current_lane.startswith("motion:")
    win.go("check")
    win.add_track("rain")                                        # (the check shows all lanes: one stays there)
    assert win.page == "check"


def test_the_manual_opens_and_is_said_to_be_missing(app: QApplication, win: StudioWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from fivedx_studio.gui import helping, main_window

    opened: list[str] = []
    told: list[str] = []
    monkeypatch.setattr(main_window.QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()) or True)
    monkeypatch.setattr(main_window.Box, "tell", lambda _parent, _title, text: told.append(text))
    pdf = tmp_path / "app" / "share" / "docs" / helping.MANUAL
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"%PDF-1.7")
    monkeypatch.setattr(helping, "__file__", str(tmp_path / "app" / "lib" / "python3.12" / "site-packages" / "helping.py"))
    monkeypatch.setattr(helping.sys, "prefix", str(tmp_path / "app"))                         # as the Ubuntu package lies on the disk
    assert helping.manual() == pdf and win.open_manual() and opened == [str(pdf)] and told == []
    pdf.unlink()
    assert helping.manual() is None and not win.open_manual() and len(told) == 1 and "docs/5Dx-Editor-Manual.pdf" in told[0]
    entries_of_help = [a.text() for menu in win.menuBar().actions() if menu.text() == "&Help" for a in menu.menu().actions()]
    assert "User manual (PDF)" in entries_of_help


def test_into_the_theatre_only_while_it_runs(app: QApplication, win: StudioWindow, mine: Path) -> None:
    win.last_export = str(mine / "ride.motion")
    server = win.show_server()
    asked: list[str] = []
    server.add_video_dialog = lambda: asked.append("a video")  # type: ignore[method-assign]
    server.theatre.settings.port = 1                                                             # nothing answers there
    win.send_to_server()
    assert win.page == "theatre" and asked == [] and "Start the theatre first" in server.status.text() and "ride.motion" in server.status.text()


def test_another_platform_works_the_motion_out_again(app: QApplication, win: StudioWindow, media: dict[str, Path]) -> None:
    win.open_video(str(media["stereo"]))
    until(app, lambda: win._thread is None and win.project.video is not None)
    win._load_profile(str(SIMULATED))
    assert not win._regenerate.isActive()                                                       # nothing is analysed yet: nothing to do
    win.analyse_all()
    until(app, lambda: win._thread is None and win.project.extraction.motion is not None and win.project.extraction.report is not None)
    win._regenerate.stop()
    win._load_profile(str(platforms.FOLDER / "electric-3dof-seat-esp32.toml"))
    assert win._regenerate.isActive() and win.dirty
    until(app, lambda: not win._regenerate.isActive() and win._thread is None)
    ex = win.project.extraction
    assert ex.motion is not None and ex.profile.legs == 3 and "Motion updated" in win.status_text.text()
    assert abs(ex.motion[:, 0]).max() < 1e-6                                                      # this seat cannot surge
