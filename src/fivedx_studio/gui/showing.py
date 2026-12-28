"""The Show part of the window: what is running, live shows from a game's telemetry, interactive shows, streaming.

A live or an interactive show runs as a process of its own (its control loop must not wait for a window) and
tells its state ten times a second (``fivedx_studio.tell_window``); the meters here show it, and their buttons
send the same keys one would press in a terminal. The theatre, the venue and the platforms have modules of
their own.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QPainter
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QScrollArea,
    QSizePolicy,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fivedx_extractor.cueing import AXES
from fivedx_fx import effect_type
from fivedx_live.safety import HOLD, PAUSED, RESUMING, RUNNING, STALLED
from fivedx_motion.platform_config import PlatformConfig, load_platform_config

from . import icons, theme
from .jobs import JobView
from .tools import PartPage, empty_state
from .views import PlatformView
from .widgets import (
    BAD,
    BUSY,
    GOOD,
    LIVE,
    OFF,
    WARN,
    Card,
    Chip,
    Elided,
    Header,
    Meter,
    Sign,
    Table,
    axis_text,
    button,
    counted,
    hrow,
    icon_button,
    label,
    line,
    vbox,
)

STATES = {RUNNING: GOOD, RESUMING: WARN, HOLD: WARN, PAUSED: OFF, STALLED: BAD}


def _clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


class Figure(QWidget):
    """A large number with what it is: speed, turns, samples a second."""

    def __init__(self, name: str, unit: str = "") -> None:
        super().__init__()
        self.name, self.unit, self.value = name, unit, "–"
        self.setMinimumSize(theme.px(84), theme.px(50))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set(self, value: str) -> None:
        if value != self.value:
            self.value = value
            self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setPen(QColor(theme.FG_SUBTLE))
        p.setFont(theme.font(8))
        p.drawText(QRectF(0, 0, self.width(), theme.px(16)), int(Qt.AlignmentFlag.AlignVCenter), self.name)
        p.setPen(QColor(theme.FG))
        p.setFont(theme.font(17, medium=True))
        width = p.fontMetrics().horizontalAdvance(self.value)
        p.drawText(QRectF(0, theme.px(17), self.width(), theme.px(31)), int(Qt.AlignmentFlag.AlignVCenter), self.value)
        p.setPen(QColor(theme.FG_MUTED))
        p.setFont(theme.font(8.5))
        p.drawText(QRectF(width + theme.px(5), theme.px(22), self.width() - width, theme.px(26)), int(Qt.AlignmentFlag.AlignVCenter), self.unit)
        p.end()


class Levels(QWidget):
    """The effects of the moment, each with its sign and how strong it is."""

    def __init__(self) -> None:
        super().__init__()
        self.levels: dict[str, float] = {}
        self.setMinimumHeight(theme.px(30))

    def set(self, levels: dict[str, float]) -> None:
        if set(levels) != set(self.levels):
            self.setFixedHeight(max(theme.px(30), theme.px(26) * ((len(levels) + 1) // 2)))
        self.levels = {str(k): float(v) for k, v in sorted(levels.items())}
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.levels:
            p.setPen(QColor(theme.FG_SUBTLE))
            p.setFont(theme.font(9))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignVCenter), "No effects in this show")
            p.end()
            return
        gap, row = theme.px(20), theme.px(26)
        w = (self.width() - gap) / 2
        for n, (name, level) in enumerate(self.levels.items()):
            x, y = (n % 2) * (w + gap), (n // 2) * row
            et = effect_type(name)
            colour = theme.ink(et.colour)
            size = theme.px(15)
            icons.paint(p, icons.EFFECTS.get(name, "puzzle"), QRectF(x, y + (row - size) / 2, size, size), colour if level > 0.01 else theme.FG_SUBTLE)
            p.setPen(QColor(theme.FG if level > 0.01 else theme.FG_MUTED))
            p.setFont(theme.font(8.75))
            text_w = min(theme.px(92), w * 0.4)
            p.drawText(QRectF(x + size + theme.px(7), y, text_w, row), int(Qt.AlignmentFlag.AlignVCenter),
                       p.fontMetrics().elidedText(et.label.split(" / ")[0], Qt.TextElideMode.ElideRight, int(text_w)))
            left = x + size + theme.px(12) + text_w
            bar = QRectF(left, y + row / 2 - theme.px(3), w - (left - x) - theme.px(38), theme.px(6))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.BORDER_MUTED))
            p.drawRoundedRect(bar, 3, 3)
            if level > 0.005:
                bar.setWidth(max(bar.height(), bar.width() * min(level, 1.0)))
                p.setBrush(QColor(colour))
                p.drawRoundedRect(bar, 3, 3)
            p.setPen(QColor(theme.FG_MUTED))
            p.drawText(QRectF(x + w - theme.px(36), y, theme.px(36), row), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight), f"{level * 100:.0f} %")
        p.end()


class ShowKeys(QWidget):
    """Hold, weaker, stronger, record, end: large enough for the dark, and the same as the keys in a terminal."""

    def __init__(self, press: Callable[[str], None], stop: Callable[[], None], record: bool = True) -> None:
        super().__init__()
        self.btn_hold = button("Hold", lambda: press(" "), "hand", tip="The platforms go gently to the middle and wait; press again to go on  [Space]", checkable=True)
        self.btn_weaker = icon_button("minus", lambda: press("-"), "Weaker  [-]", role="")
        self.btn_stronger = icon_button("plus", lambda: press("+"), "Stronger  [+]", role="")
        self.gain = label("1.00", "heading")
        self.gain.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.gain.setFixedWidth(theme.px(46))
        self.gain.setToolTip("Strength of the motion")
        self.btn_engage = button("Go on after a fault", lambda: press("e"), "refresh-cw", tip="A platform's board has stopped with a fault: when everybody is clear, engage it again  [E]")
        self.btn_record = button("Record", lambda: press("r"), "circle-dot", tip="Record the session: a programme can be made of it later  [R]", checkable=True)
        self.btn_record.setVisible(record)
        self._stop = stop
        self.btn_stop = button("End the show", self._end, "square", "danger", "The platforms go to rest, then the show ends")
        row = hrow(self.btn_hold, 4, self.btn_weaker, self.gain, self.btn_stronger, 4, self.btn_record, self.btn_engage, None, self.btn_stop, spacing=6)
        for b in (self.btn_hold, self.btn_weaker, self.btn_stronger, self.btn_record, self.btn_engage, self.btn_stop):
            b.setMinimumHeight(theme.px(38))
        self.setLayout(row)

    def _end(self) -> None:
        self.ending(True)
        self._stop()

    def ending(self, on: bool) -> None:
        """The show was asked to end: that takes the platforms a moment."""
        self.btn_stop.setText("Going to rest…" if on else "End the show")
        self.btn_stop.setEnabled(not on)

    def show_state(self, held: bool, gain: float, fault: bool, recording: float | None = None) -> None:
        self.btn_hold.setChecked(held)
        self.btn_hold.setText("Go on" if held else "Hold")
        self.gain.setText(f"{gain:.2f}")
        self.btn_engage.setVisible(fault)
        self.btn_record.setChecked(recording is not None)
        self.btn_record.setText("Record" if recording is None else f"Recording {_clock(recording)}")


class PlatformsNow(QWidget):
    """The platforms of a show: what each is doing, and a fault in red."""

    def __init__(self) -> None:
        super().__init__()
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(theme.px(4))
        self._rows: list[tuple[Chip, Elided]] = []

    def set(self, platforms: list[dict[str, Any]]) -> None:
        while len(self._rows) < len(platforms):
            chip, text = Chip(), Elided("", "small")
            row = hrow(chip, text)
            row.setStretch(1, 1)
            self.box.addLayout(row)
            self._rows.append((chip, text))
        for n, (chip, text) in enumerate(self._rows):
            chip.setVisible(n < len(platforms))
            text.setVisible(n < len(platforms))
            if n < len(platforms):
                p = platforms[n]
                fault = p.get("fault")
                chip.set(str(p.get("id", "")), BAD if fault else GOOD)
                clamps = [k.replace("_clamps", "").replace("velocity", "speed") for k, v in (p.get("limits") or {}).items() if v]
                text.setText(f"fault {fault}: everybody clear? Then go on after the fault" if fault else str(p.get("phase", ""))
                             + (f" · kept inside its limits: {', '.join(clamps)}" if clamps else ""))


# ================================================================ a live show
class LiveMeters(Card):
    """What a live show does at this moment."""

    def __init__(self, main: Any) -> None:
        super().__init__(spacing=10)
        self.main = main
        self.view: JobView | None = None
        self.state = Chip("", OFF)
        self.where = Elided("", "small")
        self.late = label("", "small")
        top = hrow(self.state, self.where, self.late)
        top.setStretch(1, 1)
        self.speed, self.rpm, self.rate, self.strength = Figure("Speed", "km/h"), Figure("Engine", "rpm"), Figure("Telemetry", "a second"), Figure("Shown", "%")
        figures = hrow(self.speed, self.rpm, self.rate, self.strength, spacing=14)
        self.says = Elided("", "heading")
        self.platform = PlatformView()
        self.platform.setMinimumHeight(theme.px(190))
        axes = QWidget()
        grid = QGridLayout(axes)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(theme.px(9))
        grid.setHorizontalSpacing(theme.px(10))
        self.axes: dict[str, tuple[Meter, Any]] = {}
        for n, a in enumerate(AXES):
            meter, value = Meter(f"AXIS_{n % 3 + 1}", centred=True), label("", "small")
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value.setMinimumWidth(theme.px(62))
            grid.addWidget(label(a.capitalize(), "small"), n, 0)
            grid.addWidget(meter, n, 1)
            grid.addWidget(value, n, 2)
            self.axes[a] = (meter, value)
        grid.setColumnStretch(1, 1)
        middle = QHBoxLayout()
        middle.setSpacing(theme.px(16))
        middle.addWidget(self.platform, 5)
        middle.addLayout(vbox(None, axes, None), 4)
        self.levels = Levels()
        self.platforms = PlatformsNow()
        self.problem = label("", "danger", wrap=True)
        self.problem.hide()
        self.keys = ShowKeys(self._press, self._stop)
        self.add(top, figures, self.says)
        self.body.addLayout(middle, 1)
        self.add(line(), self.levels, self.platforms, self.problem, self.keys)

    def follow(self, view: JobView, profile: PlatformConfig) -> None:
        if view is not self.view:
            view.told.connect(lambda state, v=view: self.show_state(state) if v is self.view else None)
        self.view = view
        self.keys.ending(False)
        self.platform.set_profile(profile)
        self.platform.numbers = False
        self.state.set("starting", BUSY)
        self.where.setText("")
        self.problem.hide()

    def _press(self, key: str) -> None:
        if self.view is not None:
            self.view.press(key)

    def _stop(self) -> None:
        if self.view is not None:
            self.view.stop()

    def show_state(self, st: dict[str, Any]) -> None:
        src = st.get("source") or {}
        state = str(st.get("state", ""))
        self.state.set(state.capitalize(), STATES.get(state, BUSY))
        self.where.setText(str(src.get("title") or src.get("source") or ""))
        late = []
        if src.get("mode") == "delay" and "delay_ms" in src:
            late.append(f"picture {src['delay_ms']} ms late")
        if st.get("delay_ms") is not None:
            late.append(f"motion {st['delay_ms']:.0f} ms after the picture")
        elif st.get("age_ms") is not None:
            late.append(f"newest sample {st['age_ms']:.0f} ms old")
        if src.get("late"):
            late.append(f"{src['late']} late")
        self.late.setText(" · ".join(late))
        inp = st.get("input") or {}
        self.speed.set(f"{float(inp.get('speed') or 0) * 3.6:.0f}" if inp else "–")
        self.rpm.set(f"{inp['rpm']}" if inp.get("rpm") else "–")
        self.rate.set(f"{float(src.get('rate_hz') or 0):.0f}")
        self.strength.set(f"{float(st.get('envelope') or 0) * 100:.0f}")
        self.says.setText(", ".join(inp.get("says") or []).capitalize() or "–")
        pose = np.array([float((st.get("pose") or {}).get(a, 0.0)) for a in AXES])
        self.platform.set_state(pose)
        ranges = st.get("ranges") or [0.1, 0.1, 0.1, 0.17, 0.17, 0.17]
        for n, a in enumerate(AXES):
            meter, value = self.axes[a]
            meter.set(pose[n] / max(float(ranges[n]), 1e-6))
            value.setText(axis_text(n, pose[n]))
        self.levels.set(st.get("levels") or {})
        platforms = list(st.get("platforms") or [])
        self.platforms.set(platforms)
        problem = str(src.get("error") or st.get("problem") or "")
        self.problem.setObjectName("danger" if src.get("error") else "warning")
        self.problem.style().polish(self.problem)
        self.problem.setText(problem)
        self.problem.setVisible(bool(problem))
        recording = st.get("recording_s")
        self.keys.show_state(bool(st.get("hold")), float(st.get("gain") or 0), any(p.get("fault") for p in platforms),
                             None if recording is None else float(recording))


class LivePage(PartPage):
    """A show from a running game, a picture or sound."""

    def __init__(self, main: Any) -> None:
        super().__init__(main, "live", "Live show", "A running game's telemetry, a picture or sound moves the platform and the effects as it happens.", (
            (("live", "run"), "Run", "play"), (("live", "monitor"), "Watch what it sends", "activity"), (("live", "check"), "Check the settings", "shield-check"),
            (("live", "sources"), "Games and sources", "gamepad-2"), (("live", "sim"), "Made-up drive", "car"),
            (("live", "convert"), "Programme from a recording", "clapperboard"), (("live", "info"), "What is in a recording", "info"),
            (("live", "align"), "Find a video's place in it", "scan-eye"), (("live", "calibrate"), "Delay of a picture", "timer"),
            (("live", "devices"), "Sound inputs, screens", "mic"), (("live", "sender"), "Sender for your own game", "file-code"),
            (("live", "example-config"), "Example settings file", "file-plus")))
        self.head.add(button("Settings file…", lambda: main.show_config("live"), "file-cog", tip="live.toml as text: every setting of a live show"),
                      button("In a window of its own…", main.start_live_show_dialog, "external-link", tip="Run a live.toml in the live window - for a second screen, or with the game's picture in it"),
                      button("Demonstration", self.demonstrate, "play", tip="A made-up drive on a simulated platform: no game needed"))
        nothing = Card()
        nothing.body.addWidget(empty_state("gamepad-2", "Nothing is running", (
            "Choose the game or source and press Start. What it sends, what the platform does and the effects appear here as it happens.\n\n"
            "Try it without a game: press Demonstration, or run the made-up drive and point the game's own source at it. "
            "Simulate the platforms to leave every device out of it.")), 1)
        self.fill_side(nothing, LiveMeters(main))
        self.choose("live", "run")

    def demonstrate(self) -> JobView | None:
        """The made-up drive on a simulated platform. A show that runs already is only shown."""
        view = self.running_view("live", "run") or self.start("live", "run", source="demo", simulate=True)
        self.which.setCurrentText("show")
        return view

    def _profile(self, view: JobView) -> PlatformConfig:
        """The platform the show moves: the one of its settings, or the Editor's."""
        chosen = self.form.values().get("platform") if self.form is not None else None
        for path in chosen if isinstance(chosen, list) else []:
            try:
                return load_platform_config(path)
            except (OSError, ValueError, KeyError):
                continue
        return self.main.project.extraction.profile

    def started(self, view: JobView) -> bool:
        follows = view.command is not None and view.command.id in (("live", "run"), ("live", "monitor"))
        if follows:
            self.meters.follow(view, self._profile(view))
        return follows


# ================================================================ an interactive show
class SeatsTable(Table):
    def __init__(self) -> None:
        super().__init__(["Seat", "Team", "Score", "Now", "Connected"], 3, empty="No seats in this show")

    def set(self, seats: list[dict[str, Any]], engine: dict[str, Any] | None) -> None:
        moving = {s["id"]: s for s in ((engine or {}).get("play") or {}).get("seats") or []}
        self.setRowCount(len(seats))
        for r, s in enumerate(seats):
            m = moving.get(s["id"], {})
            now = "switched off" if not s.get("enabled", True) else ", ".join(f"{k} {v * 100:.0f} %" for k, v in (m.get("levels") or {}).items() if v > 0.01) or str(m.get("telemetry") or "")
            name = str(s.get("name") or "")
            for c, text in enumerate((str(s["id"]) + (f"  {name}" if name and name != s["id"] else ""), str(s.get("team") or ""), f"{s.get('score', 0):g}", now,
                                      "yes" if s.get("clients") else "no")):
                item = self.item(r, c)
                if item is None:
                    item = QTableWidgetItem(text)
                    self.setItem(r, c, item)
                elif item.text() != text:
                    item.setText(text)
                if c == 4:
                    item.setForeground(QColor(theme.SUCCESS if s.get("clients") else theme.FG_SUBTLE))


class PlayMeters(Card):
    """What an interactive show does at this moment: the session, the seats, what the game or the blocks say."""

    def __init__(self, main: Any) -> None:
        super().__init__(spacing=10)
        self.view: JobView | None = None
        self.state = Chip("", OFF)
        self.title_ = Elided("", "heading")
        self.net = label("", "small")
        top = hrow(self.state, self.title_, self.net)
        top.setStretch(1, 1)
        self.time, self.count, self.reactions, self.seats_on = Figure("Session"), Figure("Sessions so far"), Figure("Reactions"), Figure("Seats connected")
        self.seats = SeatsTable()
        self.seats.setMinimumHeight(theme.px(130))
        self.question = label("", "note", wrap=True)
        self.question.hide()
        self.film = label("", "small", wrap=True)
        self.film.hide()
        self.log = label("", "small", wrap=True)
        self.log.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.platforms = PlatformsNow()
        self.problem = label("", "danger", wrap=True)
        self.problem.hide()
        self.btn_start = button("Start", lambda: self._press("s"), "play", "primary", "Begin the session  [S]")
        self.btn_pause = button("Pause", lambda: self._press("p"), "pause", tip="Pause or resume the session  [P]")
        self.btn_end = button("End", lambda: self._press("x"), "trophy", tip="End the session: the results are shown  [X]")
        self.btn_reset = button("Reset", lambda: self._press("r"), "rotate-ccw", tip="Back to the lobby: scores to zero  [R]")
        session = hrow(self.btn_start, self.btn_pause, self.btn_end, self.btn_reset, None, spacing=6)
        for b in (self.btn_start, self.btn_pause, self.btn_end, self.btn_reset):
            b.setMinimumHeight(theme.px(38))
        self.keys = ShowKeys(self._press, self._stop, record=False)
        self.add(top, hrow(self.time, self.count, self.reactions, self.seats_on, spacing=14), session)
        self.body.addWidget(self.seats, 1)
        self.add(self.question, self.film, self.platforms, self.problem, self.log, self.keys)

    def follow(self, view: JobView) -> None:
        if view is not self.view:
            view.told.connect(lambda state, v=view: self.show_state(state) if v is self.view else None)
        self.view = view
        self.keys.ending(False)
        self.state.set("starting", BUSY)
        self.problem.hide()

    def _press(self, key: str) -> None:
        if self.view is not None:
            self.view.press(key)

    def _stop(self) -> None:
        if self.view is not None:
            self.view.stop()

    def show_state(self, st: dict[str, Any]) -> None:
        session = st.get("session") or {}
        engine = st.get("engine") or None
        phase = session.get("phase") or {}
        name = str(phase.get("phase") or "")
        held = bool(phase.get("held") or (engine or {}).get("hold"))
        self.state.set("On hold" if held else name.capitalize() or "–", WARN if held or name == "paused" else GOOD if name in ("playing", "running") else BUSY if name in ("countdown", "starting") else OFF)
        self.title_.setText(str(session.get("title") or ""))
        network = st.get("network") or {}
        self.net.setText(f"port {network.get('port', '')} · {network.get('connections', 0)} connected")
        self.time.set(_clock(float(phase.get("time") or 0)))
        self.count.set(str(session.get("sessions", 0)))
        play = (engine or {}).get("play") or {}
        self.reactions.set(str(play.get("reactions", 0)))
        seats = list(session.get("seats") or [])
        on = [s for s in seats if s.get("enabled", True)]
        self.seats_on.set(f"{sum(1 for s in on if s.get('clients'))} of {len(on)}")
        self.seats.set(seats, engine)
        prompt = session.get("prompt")
        self.question.setText(f"Asked: {prompt.get('text') or prompt.get('question') or prompt.get('id', '')}   {prompt.get('answered')} of {prompt.get('of')} have answered" if prompt else "")
        self.question.setVisible(bool(prompt))
        film = session.get("film")
        self.film.setText("" if not film else "Film: no Control Server" if not film.get("ok") else
                          f"Film: {film.get('name') or film.get('programme') or ''} · {str(film.get('state') or '').lower()} at {_clock(float(film.get('position_s') or 0))}")
        self.film.setVisible(bool(film))
        platforms = list((engine or {}).get("platforms") or [])
        self.platforms.set(platforms)
        problem = str((engine or {}).get("problem") or (session.get("logic") or {}).get("problem") or "")
        self.problem.setText(problem)
        self.problem.setVisible(bool(problem))
        self.log.setText("\n".join(str(x) for x in (session.get("log") or [])[-4:]))
        self.keys.show_state(held, float((engine or {}).get("gain") or 0), any(p.get("fault") for p in platforms))
        self.btn_pause.setText("Resume" if name == "paused" else "Pause")


class InteractivePage(PartPage):
    """Run an interactive show; everything around it."""

    def __init__(self, main: Any) -> None:
        super().__init__(main, "play", "Interactive show", "Seats that take part: scores, questions, reactions - from blocks and wires, or from a game.", (
            (("play", "run"), "Run", "play"), (("play", "check"), "Check the settings", "shield-check"), (("play", "addon"), "Plug-in for a Godot game", "puzzle"),
            (("play", "bots"), "Simulated players", "bot"), (("play", "send"), "Send a message", "message-square"), (("play", "status"), "What it is doing", "activity"),
            (("play", "blocks"), "The logic blocks", "blocks"), (("play", "example-config"), "Example settings file", "file-plus")))
        self.head.add(button("Blocks and wires…", lambda: main.go("blocks"), "workflow", tip="The logic of the show as boxes and wires  [Ctrl+Shift+I]"),
                      button("Settings file…", lambda: main.show_config("play"), "file-cog", tip="play.toml as text: seats, teams, reactions, the film, the network"))
        nothing = Card()
        nothing.body.addWidget(empty_state("users", "Nothing is running", (
            "Choose the show's settings file (play.toml) and press Start. The session, the seats and their scores appear here.\n\n"
            "A Godot game joins in with the plug-in: choose “Plug-in for a Godot game” and the game's folder. Any other program can send its "
            "events over WebSocket or UDP: see “Send a message”. Simulated players try it all out without anybody in the seats.")), 1)
        self.fill_side(nothing, PlayMeters(main))
        self.choose("play", "run")

    def started(self, view: JobView) -> bool:
        follows = view.command is not None and view.command.id == ("play", "run")
        if follows:
            self.meters.follow(view)
        return follows


# ================================================================ streaming
class AddressRow(QWidget):
    """An address for a browser: read it out, copy it, open it."""

    def __init__(self, name: str, about: str) -> None:
        super().__init__()
        self.url = ""
        self.text = label("", "code")
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        words = vbox(label(name), self.text, label(about, "hint", wrap=True), spacing=1)
        row = hrow(words, icon_button("copy", lambda: QGuiApplication.clipboard().setText(self.url), "Copy", size=16),
                   icon_button("external-link", lambda: QDesktopServices.openUrl(QUrl(self.url)), "Open in the browser", size=16))
        row.setStretch(0, 1)
        self.setLayout(row)

    def set(self, url: str) -> None:
        self.url = url
        self.text.setText(url or "–")


class StreamPage(PartPage):
    """A film for the phones, headsets and browsers on this network."""

    def __init__(self, main: Any) -> None:
        super().__init__(main, "stream", "Stream", "A film for phones, headsets and browsers on this network. Everybody sees the same moment.", (
            (("stream", "serve"), "Stream videos", "cast"), (("stream", "check"), "Will browsers play it?", "shield-check"), (("stream", "prepare"), "Make a video ready", "file-video"),
            (("stream", "probe"), "Test the network", "wifi"), (("stream", "control"), "Remote control", "sliders-horizontal"),
            (("stream", "test-video"), "Test video", "test-tube-diagonal"), (("stream", "cert"), "Certificate for https", "key-round")))
        self.film = Card("The open film", spacing=10)
        self.lbl_film = label("", "small", wrap=True)
        self.chip = Chip("", OFF)
        self.film.head.addWidget(self.chip)
        self.btn_stream = button("Stream it", self._toggle, "cast", "primary", "Offer the video that is open in the Editor to the devices on the network")
        self.viewers = AddressRow("Viewers open", "In any browser. Everybody who has this page open sees the video at the same moment.")
        self.operator = AddressRow("The operator opens", "Play, pause, jump, and who is watching.")
        self.film.add(self.lbl_film, self.viewers, self.operator, hrow(self.btn_stream, None))
        self.side_box.addWidget(self.film)
        nothing = Card()
        nothing.body.addWidget(empty_state("cast", "Several films, a playlist, https", "“Stream videos” on the left offers any files or folders with all settings; what it says appears here."), 1)
        self.fill_side(nothing)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.choose("stream", "serve")
        self.refresh()

    def _toggle(self) -> None:
        if self.main.streaming():
            self.main.stop_stream()
        else:
            video = self.main.stream_source()
            if video is not None:
                self.main.start_stream(video)
        self.refresh()

    def refresh(self) -> None:
        on, video = self.main.streaming(), self.main.stream_source()
        self.chip.set("streaming" if on else "off", LIVE if on else OFF)
        self.lbl_film.setText(f"{Path(video).name}: {'offered to this network' if on else 'not offered yet'}." if video else
                              "Open a video first (or attach one to a .motion file): it can then be offered with one press.")
        viewers, operator = self.main.stream_urls if on else ("", "")
        self.viewers.set(viewers)
        self.operator.set(operator)
        self.viewers.setVisible(on)
        self.operator.setVisible(on)
        self.btn_stream.setText("Stop streaming" if on else "Stream it")
        self.btn_stream.setEnabled(on or video is not None)

    def showEvent(self, event: Any) -> None:
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event: Any) -> None:
        self.timer.stop()
        super().hideEvent(event)


# ================================================================ the overview
class Post(Card):
    """One of the things that can run: how it stands, what to press."""

    def __init__(self, icon: str, colour: str, title: str, text: str) -> None:
        super().__init__(spacing=8)
        self.chip = Chip("off", OFF)
        head = hrow(Sign(icon, colour, 22, 1.7), 2, label(title, "heading"), None, self.chip)
        self.about = label(text, "small", wrap=True)
        self.about.setMinimumHeight(theme.px(34))
        self.about.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.buttons = hrow(spacing=6)
        self.add(head, self.about)
        self.body.addStretch(1)
        self.body.addLayout(self.buttons)
        self.usual = text
        self.setMinimumHeight(theme.px(142))

    def offer(self, *buttons: QWidget) -> Post:
        for b in buttons:
            self.buttons.addWidget(b)
        self.buttons.addStretch(1)
        return self


class Overview(QWidget):
    """What is running, and the way to everything that can."""

    def __init__(self, main: Any) -> None:
        super().__init__()
        self.main = main
        self.setObjectName("window")
        self.setWindowTitle("Overview")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.head = Header("Overview", "")
        self.btn_blackout = button("Blackout", main.blackout, "lightbulb-off", "danger", "All effects that are sent from the timeline off now  [Ctrl+B]")
        self.head.add(self.btn_blackout)
        outer.addWidget(self.head)
        inner = QWidget()
        box = QVBoxLayout(inner)
        m = theme.px(14)
        box.setContentsMargins(m, 0, m, m)
        box.setSpacing(theme.px(10))
        grid = QGridLayout()
        grid.setSpacing(theme.px(10))
        self.theatre = Post("theater", "CYAN", "Theatre", "Videos by code for the headsets and platforms.")
        self.btn_theatre = button("Start the theatre", self._theatre, "play", "primary")
        self.theatre.offer(self.btn_theatre, button("Open", lambda: main.go("theatre"), "arrow-right", "plain"))
        self.live = Post("gamepad-2", "DONE", "Live show", "A game's telemetry, a picture or sound moves the platform.")
        self.live.offer(button("Open", lambda: main.go("live"), "arrow-right"), button("Demonstration", main.show_demonstration, "play", "plain", "A made-up drive on a simulated platform: no game needed"))
        self.play = Post("users", "PINK", "Interactive show", "Seats that take part, blocks and wires, a Godot game.")
        self.play.offer(button("Open", lambda: main.go("interactive"), "arrow-right"), button("Blocks", lambda: main.go("blocks"), "workflow", "plain"))
        self.stream = Post("cast", "AXIS_1", "Stream", "A film for phones, headsets and browsers.")
        self.btn_stream = button("Stream the open film", self._stream, "cast")
        self.stream.offer(self.btn_stream, button("Open", lambda: main.go("stream"), "arrow-right", "plain"))
        self.venue = Post("lightbulb", "ATTENTION", "Effects on the devices", "")
        self.btn_live = button("Go live", main.toggle_live, "radio-tower", tip="Send the timeline's effects to the devices while it plays  [Ctrl+L]")
        self.venue.offer(self.btn_live, button("Venue", lambda: main.go("venue"), "arrow-right", "plain"))
        self.platform = Post("boxes", "SUCCESS", "Platform", "")
        self.platform.offer(button("Test it", self._test, "activity", tip="The Editor's platform on the test bench"), button("Examples", lambda: main.go("platforms"), "arrow-right", "plain"))
        self.posts = (self.theatre, self.live, self.play, self.stream, self.venue, self.platform)
        for n, post in enumerate(self.posts):
            grid.addWidget(post, n // 3, n % 3)
        for c in range(3):
            grid.setColumnStretch(c, 1)
        box.addLayout(grid)
        self.running = Card("Running now", spacing=4)
        self.lbl_nothing = label("Nothing was started from here. Any function can be: Ctrl+K finds it.", "small", wrap=True)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(theme.px(2))
        self.running.add(self.lbl_nothing, self.rows)
        box.addWidget(self.running)
        box.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(inner)
        outer.addWidget(area, 1)
        self._shown: list[JobView] = []
        self.timer = QTimer(self)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------------ what the buttons do
    def _server(self) -> Any:
        return self.main.theatre_page()

    def _theatre(self) -> None:
        server = self._server()
        if server.up():
            self.main.go("theatre")
        else:
            server.start_theatre()
        self.refresh()

    def _stream(self) -> None:
        if self.main.streaming():
            self.main.stop_stream()
        elif self.main.stream_source() is not None:
            self.main.start_stream(self.main.stream_source())
        else:
            self.main.go("stream")
        self.refresh()

    def _test(self) -> None:
        source = self.main.project.extraction.profile.source
        platforms = self.main.show_platforms()
        if source and Path(source).is_file():
            platforms.show_profile(str(source))

    # ------------------------------------------------------------------ how things stand
    def refresh(self) -> None:
        main = self.main
        server = self._server()
        up, news = server.up(), server.news
        self.theatre.chip.set("running" if up else "off", GOOD if up else OFF)
        videos = [v for v in news.get("videos") or [] if v.get("published")]
        devices = news.get("devices") or {}
        connected = sum(1 for d in (*devices.get("motion_platforms", []), *devices.get("vr_players", [])) if d.get("connection") == "CONNECTED")
        effects = {GOOD: ", effects ready", OFF: "", BUSY: ""}.get(server.lbl_effects.state, ", look at the effects") if server.theatre.settings.patch else ""
        self.theatre.about.setText(f"{server.lbl_show.text() or 'Stopped'}\n{counted(len(videos), 'video')} ready, {counted(connected, 'device')} connected{effects}." if up else self.theatre.usual)
        self.btn_theatre.setText("The show…" if up else "Starting…" if "start" in server.busy else "Start the theatre")
        self.btn_theatre.setEnabled("start" not in server.busy)
        for post, part in ((self.live, "live"), (self.play, "play")):
            on = main._runs(part)
            post.chip.set("running" if on else "off", LIVE if on else OFF)
        on = main.streaming()
        self.stream.chip.set("streaming" if on else "off", LIVE if on else OFF)
        self.stream.about.setText(f"Viewers open {main.stream_urls[0]}" if on else self.stream.usual)
        self.btn_stream.setText("Stop streaming" if on else "Stream the open film")
        live, patch = main.live is not None, main.patch
        theatre = up and not live and server.theatre.effects_run()           # its devices are the theatre's while that runs
        said = server.effects.state.text()
        self.venue.chip.set("LIVE" if live else "with the theatre" if theatre else "off", LIVE if live else server.lbl_effects.state if theatre else OFF)
        self.venue.about.setText(f"{server.theatre.patch_path.name}: {said[:1].lower()}{said[1:]}" if theatre else
                                 f"{Path(patch.source or main.project.patch_path).name}: {counted(len(patch.fixtures), 'type')} of devices." if patch is not None
                                 else "No venue patch: only the bass and the seat vibration, on this computer's sound output.")
        self.btn_live.setText("Stop" if live else "Go live")
        self.btn_blackout.setVisible(live)
        profile = main.project.extraction.profile
        self.platform.chip.set(f"{profile.geometry.legs} actuators", OFF)
        self.platform.about.setText(profile.name or profile.platform_id)
        self.head.say("Something is running." if up or live or on or main._runs("live") or main._runs("play") else "Nothing is running.")
        views = main.tools.running_views() if main.tools is not None else []
        if views != self._shown:
            self._shown = views
            while self.rows.count():
                item = self.rows.takeAt(0)
                if item is not None and item.widget() is not None:
                    item.widget().deleteLater()  # type: ignore[union-attr]
            for v in views:
                row = QWidget()
                words = Elided(v.shown, "code")
                lay = hrow(Sign("circle-play", "SUCCESS", 16), label(v.title), words, button("Show", lambda x=v: main.show_job(x), role="quiet"),
                           button("Stop", v.stop, "square", "plain"))
                lay.setStretch(2, 1)
                row.setLayout(lay)
                self.rows.addWidget(row)
        self.lbl_nothing.setVisible(not views)

    def showEvent(self, event: Any) -> None:
        super().showEvent(event)
        self._server().poller.start()                     # the theatre may be running since before the Editor was opened
        self.refresh()
        self.timer.start()

    def hideEvent(self, event: Any) -> None:
        self.timer.stop()
        super().hideEvent(event)
