"""The live window: the (delayed) picture, what the show is doing, and the operator's keys.

For a captured picture in "delay" mode this window *is* the screen the audience watches: it shows
each frame ``delay_s`` after it was captured, which is when the motion that belongs to it arrives.
For every other source it is a monitor - state, the six axes, the effect levels, the platforms.

    Space  hold / release          + -   strength           [ ]  picture delay -/+ 10 ms
    E      engage after a fault    R     record on / off    H    hide / show the overlay
    F      full screen             Q, Esc  end

Grabbing the screen itself (capture = "screen") is done here, in the GUI thread, because that is
where the desktop toolkit allows it. It works on X11; a Wayland session does not let a program read
the screen this way - use a capture card, a stream, or an X11 session (docs/LIVE.md).

The window is not where the show runs. Grabbing a screen and painting a large picture keep every
other thread of a Python process waiting (tens of milliseconds at a time), and the platforms need
a command every control period: `run_window` starts the show in a process of its own and this
window is its client (remote.py). A picture source lives here - captured, analysed, shown - and
its samples go to that process.
"""

from __future__ import annotations

import signal
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QKeyEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QApplication, QWidget

from fivedx_fx import effect_type
from fivedx_studio import PRODUCT_TITLE, tell_window
from fivedx_studio.gui import garbage, icons, theme
from fivedx_studio.gui.widgets import axis_text
from fivedx_studio.preferences import Preferences

from .config import LiveConfig
from .safety import HOLD, PAUSED, RESUMING, RUNNING, STALLED
from .sample import AXES

STATE_COLOURS = {RUNNING: "SUCCESS", RESUMING: "ATTENTION", HOLD: "ATTENTION", PAUSED: "FG_MUTED", STALLED: "DANGER"}      # by name: see theme.of
NOMINAL_RANGE = np.array([0.10, 0.10, 0.08, 0.15, 0.15, 0.15])       # bars without a platform: m, m, m, rad, rad, rad
KEYS = (("Space", "hold"), ("+", ""), ("−", "strength"), ("[", ""), ("]", "delay"), ("E", "engage"), ("R", "record"), ("H", "these panels"),
        ("F", "full screen"), ("Q", "end"))
MARGIN, GAP, PAD = 16, 10, 16                 # around the panels, between them, inside them
TRACE_S = 20.0            # how much of the past the traces show (sources without a picture)


def grab_screen(index: int = 0, region: tuple[int, ...] | None = None) -> np.ndarray | None:
    """The screen (or a region of it) as a BGR array; None where the session does not allow it."""
    screens = QGuiApplication.screens()
    if not screens:
        return None
    screen = screens[min(max(index, 0), len(screens) - 1)]
    if region is None:
        pixmap = screen.grabWindow(0)
    else:
        pixmap = screen.grabWindow(0, int(region[0]), int(region[1]), int(region[2]), int(region[3]))
    if pixmap.isNull():
        return None
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_BGR888)
    w, h = image.width(), image.height()
    if w < 16 or h < 16:
        return None
    data = np.frombuffer(image.constBits(), dtype=np.uint8, count=image.sizeInBytes())
    return data.reshape(h, image.bytesPerLine())[:, : w * 3].reshape(h, w, 3).copy()      # (the image's memory goes with it)


class LiveWindow(QWidget):
    """`engine` is the show: a RemoteEngine (the show in its own process - how `run_window` does it) or
    a LiveEngine in this process (tests, experiments). The window uses its status(), its `source` (for
    a picture) and the operator's calls: hold, set_gain, engage, start_recording, stop_recording."""

    def __init__(self, engine: Any, record: str | None = None) -> None:
        super().__init__()
        self.engine = engine
        self.record_to = record
        self.saved: Path | None = None
        self.overlay = True
        self.grab_failed = False
        self._status: dict[str, Any] = {}
        self._image: QImage | None = None
        self._shown: np.ndarray | None = None     # the frame `_image` shows (kept: the image uses its memory)
        self._frame_id = 0
        self._beat = 0
        self._width = theme.px(330)               # of the panels on the left: the traces begin beside them
        self._trace: deque[tuple[float, np.ndarray]] = deque(maxlen=int(TRACE_S * 32))
        self.setWindowTitle(f"{PRODUCT_TITLE} - live")
        self.resize(theme.px(1120), theme.px(660))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAutoFillBackground(False)
        src: Any = engine.source
        self.has_picture = hasattr(src, "picture_at")
        self._paint = QTimer(self)
        self._paint.timeout.connect(self._refresh)
        self._paint.start(16)
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._poll_status)
        self._poll.start(50)
        self._grab = QTimer(self)
        if getattr(src, "needs_gui", False):
            self._grab.timeout.connect(self._grab_frame)
            self._grab.start(max(10, round(1000.0 / src.fps)))
        self._poll_status()

    # ------------------------------------------------------------------ timers
    def _grab_frame(self) -> None:
        src: Any = self.engine.source
        frame = grab_screen(src.screen, src.region)
        if frame is None:
            self.grab_failed = True
            return
        self.grab_failed = False
        src.push_frame(frame, time.monotonic())

    def _poll_status(self) -> None:
        alive = getattr(self.engine, "alive", None)
        if alive is not None:
            alive()                               # this window answers: the show's process holds if it stops
        self._status = self.engine.status()
        if not self.has_picture:                  # one more point of the traces
            pose = self._status["pose"]
            self._trace.append((time.monotonic(), np.array([pose[name] for name in AXES])))
        self._beat += 1
        if self._beat % 2 == 0:
            tell_window(self._status)              # (nothing, unless the Editor has started this)
        if not self.has_picture or self._beat % 3 == 0:
            self.update()

    def _refresh(self) -> None:
        """Show the frame that is due now. Nothing is repainted while nothing has changed."""
        if not self.has_picture:
            return
        frame = self.engine.source.picture_at(time.monotonic())  # type: ignore[attr-defined]
        if frame is not None and id(frame) != self._frame_id:
            self._frame_id = id(frame)
            h, w = frame.shape[:2]
            # shown from the frame's own memory (frames are never changed once captured): no copy of a large picture
            self._shown = np.ascontiguousarray(frame if frame.ndim == 3 else np.stack([frame] * 3, axis=2))
            self._image = QImage(self._shown.data, w, h, 3 * w, QImage.Format.Format_BGR888)
            self.update()

    # ------------------------------------------------------------------ keys
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key, text = event.key(), event.text()
        eng = self.engine
        if key in (Qt.Key.Key_Q, Qt.Key.Key_Escape):
            self.close()
        elif key == Qt.Key.Key_Space:
            eng.hold(not self._status.get("hold", False))
        elif text in ("+", "="):
            eng.set_gain(self._status["gain"] + 0.05)
        elif text in ("-", "_"):
            eng.set_gain(self._status["gain"] - 0.05)
        elif text in ("[", "]") and hasattr(eng.source, "set_delay"):
            picture: Any = eng.source
            picture.set_delay(picture.delay_s + (0.01 if text == "]" else -0.01))
            if hasattr(eng, "picture_delay_changed"):
                eng.picture_delay_changed(picture.delay_s)        # the shakers' sound follows, in the show's process
        elif key == Qt.Key.Key_E:
            eng.engage()
        elif key == Qt.Key.Key_R:
            self.toggle_recording()
        elif key == Qt.Key.Key_H:
            self.overlay = not self.overlay
        elif key == Qt.Key.Key_F:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()
        else:
            super().keyPressEvent(event)
            return
        self._poll_status()
        self.update()

    def toggle_recording(self) -> None:
        if self._status.get("recording_s") is None:
            self.engine.start_recording()
        else:
            self.saved = self.engine.stop_recording(self.record_to or None)

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.PICTURE if self.has_picture else theme.CANVAS))
        if self._image is not None:
            iw, ih = self._image.width(), self._image.height()
            scale = min(self.width() / iw, self.height() / ih)
            w, h = round(iw * scale), round(ih * scale)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            p.drawImage(QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h), self._image)
        if self.overlay:
            self._paint_overlay(p)
            if not self.has_picture:
                self._paint_traces(p)
        p.end()

    def _panel(self, p: QPainter, rect: QRect) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.colour(theme.SUBTLE, 228 if self.has_picture else 255))
        p.drawRoundedRect(rect, theme.px(12), theme.px(12))

    def _bar(self, p: QPainter, x: float, y: float, w: float, value: float, colour: str, centred: bool) -> None:
        h = theme.px(6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.BORDER_MUTED if not self.has_picture else theme.BORDER))
        p.drawRoundedRect(QRectF(x, y - h / 2, w, h), h / 2, h / 2)
        p.setBrush(QColor(colour))
        if centred:
            length = min(1.0, abs(value)) * w / 2
            p.drawRoundedRect(QRectF(x + w / 2 - (length if value < 0 else 0), y - h / 2, max(length, 2.0), h), min(h, length) / 2, h / 2)
        elif value > 0.005:
            p.drawRoundedRect(QRectF(x, y - h / 2, max(h, min(1.0, value) * w), h), h / 2, h / 2)

    def _paint_traces(self, p: QPainter) -> None:
        """What the platform has been asked to do in the last seconds: translations above, rotations below."""
        px = theme.px
        left, top = px(MARGIN) + self._width + px(GAP), px(MARGIN)
        width, height = self.width() - left - px(MARGIN), (self.height() - px(MARGIN) - px(28) - 2 * px(GAP) - top) // 2
        if width < px(240) or height < px(90) or len(self._trace) < 2:
            return
        now = self._trace[-1][0]
        times = np.array([t for t, _pose in self._trace]) - now
        poses = np.array([pose for _t, pose in self._trace])
        for row, (title, first, scale, unit, floor) in enumerate((("Moves", 0, 1000.0, " mm", 20.0),
                                                                  ("Turns", 3, 57.2958, "°", 3.0))):
            box = QRect(left, top + row * (height + px(GAP)), width, height)
            self._panel(p, box)
            values = poses[:, first : first + 3] * scale
            span = max(floor, float(np.max(np.abs(values))) * 1.15)
            p.setFont(theme.font(9.75, bold=True))
            p.setPen(QColor(theme.FG))
            p.drawText(box.x() + px(PAD), box.y() + px(24), title)
            aside = px(PAD) + p.fontMetrics().horizontalAdvance(title) + px(10)
            p.setFont(theme.font(9.0))
            p.setPen(QColor(theme.FG_SUBTLE))
            p.drawText(box.x() + aside, box.y() + px(24), f"the last {TRACE_S:.0f} s, ± {span:.0f}{unit}")
            plot = QRect(box.x() + px(PAD), box.y() + px(36), box.width() - px(PAD) - px(74), box.height() - px(50))
            for k in (0.0, 0.5, 1.0):
                y = round(plot.top() + k * plot.height())
                p.setPen(QPen(QColor(theme.BORDER if k == 0.5 else theme.BORDER_MUTED), 1))
                p.drawLine(plot.left(), y, plot.right(), y)
            xs = plot.right() + times / TRACE_S * plot.width()
            ends: list[tuple[float, int]] = []
            for k in range(3):
                ys = plot.top() + plot.height() / 2.0 - values[:, k] / span * (plot.height() / 2.0)
                p.setPen(QPen(QColor(theme.AXIS_COLOURS[k]), 1.8))
                p.drawPolyline([QPointF(float(x), float(y)) for x, y in zip(xs, ys, strict=True) if x >= plot.left()])
                ends.append((float(ys[-1]), k))
            # the names at the right end of their lines, kept apart
            ends.sort()
            y_last = -1e9
            for y_end, k in ends:
                y_text = max(y_end + px(4), y_last + px(14))
                y_last = y_text
                p.setPen(QColor(theme.AXIS_COLOURS[k]))
                p.drawText(plot.right() + px(8), int(min(max(y_text, plot.top() + px(8)), plot.bottom() + px(6))), AXES[first + k].capitalize())

    def _paint_overlay(self, p: QPainter) -> None:
        st = self._status
        if not st:
            return
        px = theme.px
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setFont(theme.font(9.25))
        rows, problem = self._state_texts(st)
        texts = self._other_texts(st)
        widest = max(p.fontMetrics().horizontalAdvance(t) for t in (*rows, problem, *(text for text, _role in texts)))
        room = self.width() - 2 * px(MARGIN) - (0 if self.has_picture else px(GAP) + px(250))       # (beside them: the traces)
        self._width = min(max(px(330), widest + 2 * px(PAD) + px(4)), max(px(330), min(px(560), room)))
        state = self._paint_state(p, st, rows, problem)
        axes = self._paint_axes(p, st, state.bottom() + px(GAP))
        self._paint_effects(p, st, texts, axes.bottom() + px(GAP))
        self._paint_keys(p)

    def _state_texts(self, st: dict[str, Any]) -> tuple[list[str], str]:
        """The source, how old what it shows is - and what is wrong, if anything."""
        src, late = st["source"], []
        if "delay_ms" in src and src.get("mode") == "delay":
            late.append(f"picture {src['delay_ms']} ms late")
        if st.get("delay_ms") is not None:
            late.append(f"motion {st['delay_ms']:.0f} ms after capture")
        if "analysis_ms" in src:
            late.append(f"analysis {src['analysis_ms']:.0f} ms")
        if src.get("late"):
            late.append(f"{src['late']} late (raise the delay: ])")
        if st.get("age_ms") is not None and not late:
            late.append(f"newest sample {st['age_ms']:.0f} ms old")
        problem = str(src.get("error") or ("this session does not let a program read the screen (Wayland?): use a "
                                           "capture card, a stream or an X11 session" if self.grab_failed else "")
                      or st.get("problem") or "")
        return [f"{src['title']} · {src['rate_hz']:g} samples/s · strength {st['gain']:.2f}", " · ".join(late)], problem

    def _other_texts(self, st: dict[str, Any]) -> list[tuple[str, str]]:
        """What the source says, and every platform: (text, the name of its colour)."""
        out = []
        inp = st.get("input")
        if inp:
            parts = [f"{inp['speed'] * 3.6:.0f} km/h"] if inp["speed"] > 0.0 else []
            parts += [f"{inp['rpm']} rpm"] if inp["rpm"] else []
            if inp["says"]:
                parts.append(", ".join(inp["says"][:2]))
            out.append((" · ".join(parts) or "–", "FG"))
        for plat in st["platforms"]:
            fault = plat["fault"]
            out.append((f"{plat['id']}  {plat['phase']}" + (f": {fault} - press E" if fault is not None else ""),
                        "DANGER" if fault is not None else "FG_MUTED"))
        return out

    def _paint_state(self, p: QPainter, st: dict[str, Any], rows: list[str], problem: str) -> QRect:
        px = theme.px
        box = QRect(px(MARGIN), px(MARGIN), self._width, px(98 if problem else 80))
        self._panel(p, box)
        p.setFont(theme.font(9.25))
        metrics = p.fontMetrics()
        x, right = box.x() + px(PAD), box.x() + box.width() - px(PAD)
        p.setBrush(QColor(theme.of(STATE_COLOURS.get(st["state"], "FG_MUTED"))))
        p.drawEllipse(QPointF(x + px(5), box.y() + px(24)), px(5), px(5))
        p.setPen(QColor(theme.FG))
        p.setFont(theme.font(12.5, bold=True))
        name = str(st["state"]).capitalize()
        p.drawText(x + px(18), box.y() + px(29), name)
        aside = x + px(18) + p.fontMetrics().horizontalAdvance(name) + px(10)
        p.setFont(theme.font(9.25))
        p.setPen(QColor(theme.FG_MUTED))
        p.drawText(aside, box.y() + px(29), f"{round(st['envelope'] * 100)} %")
        if st.get("recording_s") is not None:
            said = f"Recording {st['recording_s']:.0f} s"
            w = metrics.horizontalAdvance(said)
            p.setPen(QColor(theme.DANGER))
            p.drawText(right - w, box.y() + px(29), said)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.DANGER))
            p.drawEllipse(QPointF(right - w - px(9), box.y() + px(25)), px(4), px(4))
        for n, text in enumerate(rows):
            p.setPen(QColor(theme.FG_MUTED if n == 0 else theme.FG_SUBTLE))
            p.drawText(x, box.y() + px(49 + 18 * n), metrics.elidedText(text, Qt.TextElideMode.ElideRight, right - x))
        if problem:
            p.setPen(QColor(theme.DANGER if st["source"].get("error") or self.grab_failed else theme.ATTENTION))
            p.drawText(x, box.y() + px(85), metrics.elidedText(problem, Qt.TextElideMode.ElideRight, right - x))
        return box

    def _paint_axes(self, p: QPainter, st: dict[str, Any], top: int) -> QRect:
        px = theme.px
        ranges = np.asarray(st["ranges"], dtype=np.float64) if st.get("ranges") else NOMINAL_RANGE
        box = QRect(px(MARGIN), top, self._width, px(22 + 23 * 6))
        self._panel(p, box)
        p.setFont(theme.font(9.25))
        for i, name in enumerate(AXES):
            y = box.y() + px(23 + 23 * i)
            value = st["pose"][name]
            p.setPen(QColor(theme.FG_MUTED))
            p.drawText(box.x() + px(PAD), y + px(4), name.capitalize())
            self._bar(p, box.x() + px(72), y, box.width() - px(72 + PAD + 70), value / ranges[i], theme.AXIS_COLOURS[i % 3], centred=True)
            p.setPen(QColor(theme.FG))
            text = axis_text(i, value)
            p.drawText(QRect(box.right() - px(PAD) - px(66), y - px(9), px(66), px(18)),
                       int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), text)
        return box

    def _paint_effects(self, p: QPainter, st: dict[str, Any], texts: list[tuple[str, str]], top: int) -> None:
        """The effects with their levels, what the source says, and every platform."""
        px, levels = theme.px, st["levels"]
        rows = len(levels) + len(texts)
        if not rows:
            return
        box = QRect(px(MARGIN), top, self._width, px(20 + 23 * rows))
        self._panel(p, box)
        p.setFont(theme.font(9.25))
        fit = p.fontMetrics()
        y = box.y() + px(22)
        for name, level in sorted(levels.items()):
            kind = effect_type(name)
            colour, size = theme.ink(kind.colour), px(15)
            icons.paint(p, icons.EFFECTS.get(name, "puzzle"), QRectF(box.x() + px(PAD), y - size / 2, size, size), colour if level > 0.01 else theme.FG_SUBTLE)
            p.setPen(QColor(theme.FG if level > 0.01 else theme.FG_MUTED))
            p.drawText(box.x() + px(PAD + 23), y + px(4), fit.elidedText(kind.label.split(" / ")[0], Qt.TextElideMode.ElideRight, px(98)))
            self._bar(p, box.x() + px(142), y, box.width() - px(142 + PAD + 46), level, colour, centred=False)
            p.setPen(QColor(theme.FG_MUTED))
            p.drawText(QRect(box.right() - px(PAD) - px(42), y - px(9), px(42), px(18)),
                       int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{round(level * 100)} %")
            y += px(23)
        for text, role in texts:
            p.setPen(QColor(theme.of(role)))
            p.drawText(box.x() + px(PAD), y + px(4), fit.elidedText(text, Qt.TextElideMode.ElideRight, box.width() - 2 * px(PAD)))
            y += px(23)

    def _paint_keys(self, p: QPainter) -> None:
        px = theme.px
        p.setFont(theme.font(8.5))
        fm = p.fontMetrics()
        caps = [(key, words, max(px(20), fm.horizontalAdvance(key) + px(12)), fm.horizontalAdvance(words)) for key, words in KEYS]
        width = 2 * px(12) + sum(cap + (px(6) + w + px(14) if words else px(3)) for _key, words, cap, w in caps) - px(14)
        box = QRect(px(MARGIN), self.height() - px(MARGIN) - px(28), min(width, self.width() - 2 * px(MARGIN)), px(28))
        self._panel(p, box)
        p.setClipRect(box)
        x = box.x() + px(12)
        for key, words, cap, w in caps:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.RAISED))
            p.drawRoundedRect(QRect(x, box.y() + px(5), cap, px(18)), px(4), px(4))
            p.setPen(QColor(theme.FG))
            p.drawText(QRect(x, box.y() + px(5), cap, px(18)), int(Qt.AlignmentFlag.AlignCenter), key)
            x += cap + (px(6) if words else px(3))
            if words:
                p.setPen(QColor(theme.FG_MUTED))
                p.drawText(QRect(x, box.y(), w + 2, box.height()), int(Qt.AlignmentFlag.AlignVCenter), words)
                x += w + px(14)
        p.setClipping(False)

    def closeEvent(self, event: Any) -> None:
        self._paint.stop()
        self._poll.stop()
        self._grab.stop()
        super().closeEvent(event)


def _app() -> QApplication:
    """The application of a window of its own: in the user's colour and size, but always dark - it stands beside
    the show, or is the picture the audience sees."""
    app = QApplication.instance() or QApplication(sys.argv[:1])
    garbage.collect_here(app)
    look = Preferences.load()
    theme.apply(app, "dark", look.accent, look.scale)  # type: ignore[arg-type]
    return app  # type: ignore[return-value]


def open_window(cfg: LiveConfig, argv: list[str], record: str | None = None,
                audio_backend: str = "") -> tuple[Any, LiveWindow]:
    """The live window and the show behind it, running: the show in a process of its own (started with
    the same arguments, `argv`, as this program), a picture source in this one."""
    from .remote import RemoteEngine
    from .sources import INFOS, canonical, create
    from .sources.sound import PICTURE_SOUND_KEYS

    kind = canonical(str(cfg.source.get("type", "open")))
    picture = None
    if kind == "screen":                          # the sound for the shakers is captured where it is played
        picture = create({k: v for k, v in cfg.source.items() if k not in PICTURE_SOUND_KEYS})
    engine = RemoteEngine(argv, picture, audio_backend, INFOS[kind].title)
    window = LiveWindow(engine, record)
    window.show()
    QApplication.processEvents()                  # on the screen before anything is commanded
    try:
        engine.start()
    except BaseException:
        window.close()
        raise
    if record is not None or cfg.record_dir is not None:
        engine.start_recording()
    return engine, window


def run_window(cfg: LiveConfig, argv: list[str], seconds: float = 0.0, record: str | None = None,
               audio_backend: str = "") -> int:
    app = _app()
    engine, window = open_window(cfg, argv, record, audio_backend)
    if seconds:
        QTimer.singleShot(int(seconds * 1000), window.close)
    saved = None
    previous = signal.signal(signal.SIGINT, lambda *_: window.close())     # Ctrl+C in the terminal: end like Q
    try:
        app.exec()
    finally:
        signal.signal(signal.SIGINT, previous)
        if engine.status().get("recording_s") is not None:
            saved = engine.stop_recording(record or None)
        report = engine.stop()
    print("\n".join(report))
    saved = saved or window.saved
    theme.dispose(window)
    if saved is not None:
        print(f"recorded: {saved}")
    return 0


# =========================================================================== measuring the picture delay
class _Pattern(QWidget):
    """A window that turns from black to white and back at known instants."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{PRODUCT_TITLE} - delay test pattern")
        self.resize(640, 360)
        self.white = False
        self.shown_at: list[tuple[float, bool]] = []

    def flip(self) -> None:
        self.white = not self.white
        self.shown_at.append((time.monotonic(), self.white))
        self.repaint()

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#ffffff" if self.white else "#000000"))
        p.end()


def measure_delay(flips: list[tuple[float, bool]], seen: list[tuple[float, float]]) -> list[float]:
    """Delays between each flip of the pattern and the first captured frame that shows it.
    `seen` is (capture time, mean brightness 0..1) of every captured frame. A flip counts only if
    the captured picture was seen to change: it still showed the other state around the flip - a
    picture that is dark (or bright) all the time is not "the black pattern, seen at once"."""
    delays: list[float] = []
    for k, (t_flip, white) in enumerate(flips):
        t_next = flips[k + 1][0] if k + 1 < len(flips) else t_flip + 2.0
        was_other = False
        for t, luma in seen:
            if t < t_flip - 0.3 or t >= t_next:
                continue
            new = (luma > 0.6) if white else (luma < 0.4)
            old = (luma < 0.4) if white else (luma > 0.6)
            if t < t_flip:
                was_other = old                   # the last frame before the flip decides
            elif old:
                was_other = True
            elif new:
                if was_other:
                    delays.append(t - t_flip)
                break
    return delays


def pattern_share(seen: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The brightness of the captured frames on the scale of the pattern: 0 = as dark, 1 = as bright as
    the picture got. The pattern need not fill the captured picture - a window that covers a part of it
    changes the mean brightness by that part. Empty if the picture hardly changed at all."""
    if len(seen) < 10:
        return []
    values = np.array([luma for _t, luma in seen])
    lo, hi = np.percentile(values, [5.0, 95.0])
    if hi - lo < 0.04:
        return []
    return [(t, float((luma - lo) / (hi - lo))) for t, luma in seen]


def run_calibration(cfg: LiveConfig, seconds: float = 12.0) -> int:
    """Show the pattern, capture it with the configured screen source, report the delay."""
    from .sources import SourceError, canonical, create

    if canonical(str(cfg.source.get("type", ""))) != "screen":
        print('error: the delay test is for a "screen" source (screen grab, capture card or stream)', file=sys.stderr)
        return 2
    app = _app()
    try:
        source: Any = create(cfg.source)
    except SourceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    seen: list[tuple[float, float]] = []

    def tap(frame: np.ndarray, t: float) -> None:
        seen.append((t, float(frame[::4, ::4].mean()) / 255.0))

    source.on_frame = tap
    pattern = _Pattern()
    pattern.showMaximized()
    print("Showing a black / white test pattern. It must be in what the source captures: put this window on the "
          "captured screen, or feed that screen's output to the capture card. Leave the rest of the screen alone meanwhile.")
    try:
        source.start(lambda _sample, _now: None)
    except SourceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    flip = QTimer()
    flip.timeout.connect(pattern.flip)
    flip.start(700)
    grab = QTimer()
    if source.needs_gui:
        def take() -> None:
            frame = grab_screen(source.screen, source.region)
            if frame is not None:
                source.push_frame(frame, time.monotonic())
        grab.timeout.connect(take)
        grab.start(max(5, round(1000.0 / source.fps)))
    QTimer.singleShot(int(seconds * 1000), app.quit)
    app.exec()
    flip.stop()
    grab.stop()
    source.stop()
    pattern.close()
    captured = len(seen)
    seen = pattern_share(seen)
    delays = measure_delay(pattern.shown_at, seen)
    if len(delays) < 3:
        if seen:
            print("The captured picture shows the pattern, but more than 0.7 s after it was put on the screen (a network "
                  "stream?):\nlonger than this test measures. \"delay\" mode works with such a picture - the shown picture "
                  "and the motion are both\ntimed from the captured frame - \"direct\" mode does not.")
        else:
            print(f"The pattern was not seen in the captured picture ({captured} frames captured, "
                  f"{len(pattern.shown_at)} changes shown). Is the pattern window inside what is captured?")
        return 1
    d = np.array(delays) * 1000.0
    print(f"The captured picture shows a change {np.median(d):.0f} ms after it was put on the screen "
          f"(median of {len(d)}; from {d.min():.0f} to {d.max():.0f} ms; frames arrive every "
          f"{1000.0 / max(source.capture_fps, 1e-6):.0f} ms).")
    print("That is how old the picture already is when it is captured. In \"direct\" mode the motion is that much "
          "later\nthan the live window says. In \"delay\" mode it makes no difference to the match: the shown picture and "
          "the motion\nare both timed from the captured frame.")
    return 0
