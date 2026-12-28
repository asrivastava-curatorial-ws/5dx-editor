"""The help: how a programme is made and shown, the keys, what the program is made of."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from .. import PRODUCT_TITLE, __version__
from . import theme
from .widgets import Card, Header, Mark, Segmented, Sign, button, hrow, label, vbox

MANUAL = "5Dx-Editor-Manual.pdf"


def manual() -> Path | None:
    """The manual as this copy of the program brings it: beside the source, in the Ubuntu package, on Windows, in an AppImage."""
    places = [Path(__file__).resolve().parents[3] / "docs", Path(sys.prefix) / "share" / "docs",
              Path(getattr(sys, "_MEIPASS", sys.prefix)) / "docs", Path(os.environ.get("APPDIR", sys.prefix)) / "usr/share/doc/5dx-editor"]
    return next((p / MANUAL for p in places if (p / MANUAL).is_file()), None)


STEPS = (
    ("video", "film", "1   Video", "Open a film: flat, 180° or 360°, mono or stereo. The format is guessed from the file; look whether it is right. "
     "“Analyse the video” then works everything out, on this computer: the motion on six axes inside the platform's limits, vibration and "
     "bass from the sound, wind, air blasts and strobe - and, from what the picture and the sound show, rain, fog, heat, bubbles, snow, water and scent."),
    ("motion", "move-3d", "2   Motion", "Choose the platform and how strongly it moves, over all or axis by axis. On the timeline, draw on an axis to add motion, "
     "on Intensity to calm or strengthen a passage; ready-made movements (a drop, a bank, a jolt) go in at the playhead."),
    ("effects", "sparkles", "3   Effects", "One lane for each effect: move and stretch the cues, draw the wind's curve, add what is missing. “Try them on the devices” "
     "sends them to the venue while the film plays."),
    ("check", "package-check", "4   Check and export", "The motion against the platform's limits, the effects against the venue's. Red marks on a lane show what a limit "
     "will shorten. Then export ONE .motion file with everything: any theatre can play it, and leaves out what it has no device for."),
)
SHOWS = (
    ("theatre", "theater", "Theatre", "Start it, add a film with its .motion file under a code, press Play: headsets, platforms and effects start together, on one clock."),
    ("live", "gamepad-2", "Live show", "Choose the game, switch its telemetry on as the note says, press Start. Record it, and make a programme of the recording."),
    ("interactive", "users", "Interactive show", "Blocks and wires say what follows what; seats, phones and a Godot game (with the plug-in) take part."),
    ("stream", "cast", "Stream", "The open film for every browser on the network, at the same moment; an operator's page leads it."),
    ("venue", "lightbulb", "Venue", "Which device hangs where: DMX addresses, limits, ESP32 boards. Simulated with the film before anything is switched on."),
    ("platforms", "boxes", "Platforms", "47 ready-made ones to start from, and a bench: move one actuator, a pose, a dry run - simulated or on the board."),
)
KEYS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Everywhere", (("Ctrl+K", "Find anything: pages, functions, files"), ("Ctrl+1   Ctrl+2", "Edit, Show"), ("Ctrl+O", "Open a video, a project, a .motion file"),
                    ("Ctrl+S", "Save what is on this page"), ("Ctrl+E", "Export .motion"), ("Ctrl+L", "Live: effects to the devices, on or off"),
                    ("Ctrl+B", "Blackout"), ("Ctrl+M", "Menu bar"), ("F1", "This page"))),
    ("Timeline: keys", (("Space", "Play, pause"), ("Home", "To the beginning"), ("Arrows", "Nudge what is selected (Shift: coarse); up and down: the level"),
                        ("Del", "Delete"), ("Ctrl+C  X  V  D", "Copy, cut, paste at the playhead, duplicate"), ("Ctrl+A", "Select all"),
                        ("Ctrl+Z   Ctrl+Shift+Z", "Undo, redo"), ("Ctrl+R", "Update the motion"), ("C", "Curves instead of the timeline"),
                        ("M   E", "Fold the motion, the effects away"), ("S", "Snap"), ("F   Ctrl+0", "The whole programme"), ("Ctrl +   Ctrl −", "Zoom"))),
    ("Timeline: mouse", (("Ruler", "Click or drag: move the playhead"), ("Heading", "Click: fold the group away or show it"), ("Lane", "Click: its options on the right"),
                         ("Effect's icon", "Click: the lane plays, or is left out"), ("Double click", "Add a cue or a point (Alt: the other kind)"),
                         ("Cue", "Drag to move, edges to stretch, top corners for the fades, top middle for the level"),
                         ("Point", "Drag (Shift: in one direction)"), ("Alt while dragging", "No snapping"), ("Empty space", "Drag: select in a rectangle; Ctrl+click adds"),
                         ("Wheel", "Scroll; Shift: along time; Ctrl: zoom"))),
)


def _sheet(*cards: QWidget) -> QScrollArea:
    inner = QWidget()
    across = QHBoxLayout(inner)
    across.setContentsMargins(theme.px(14), 0, theme.px(14), theme.px(14))
    column = QWidget()
    column.setMaximumWidth(theme.px(1080))
    box = QVBoxLayout(column)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(theme.px(10))
    for c in cards:
        box.addWidget(c)
    box.addStretch(1)
    across.addWidget(column, 10)
    across.addStretch(1)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(inner)
    return area


class HelpPage(QWidget):
    def __init__(self, main: Any) -> None:
        super().__init__()
        self.main = main
        self.setObjectName("window")
        self.setWindowTitle("Help")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.head = Header("Help", "How a programme is made and shown.")
        self.parts = Segmented([("guide", "How to"), ("keys", "Keys and mouse"), ("about", "About")])
        self.parts.setFixedWidth(theme.px(380))
        self.head.add(button("User manual (PDF)", main.open_manual, "book-open", tip="Everything, with pictures: from the first ten minutes to every function"))
        self.head.add(self.parts)
        outer.addWidget(self.head)
        self.pages = QStackedWidget()
        for page in (self._guide(), self._keys(), self._about()):
            self.pages.addWidget(page)
        self.parts.currentIndexChanged.connect(self.pages.setCurrentIndex)
        outer.addWidget(self.pages, 1)

    def show_part(self, part: str) -> None:
        self.parts.setCurrentText(part)

    def _guide(self) -> QWidget:
        make = Card("Make a programme", spacing=16)
        for key, icon, title, text in STEPS:
            row = hrow(vbox(Sign(icon, "ACCENT", 24, 1.6), None), 6, vbox(label(title, "heading"), label(text, "small", wrap=True), spacing=3), 10,
                       vbox(button("Go there", lambda k=key: self.main.go(k), role="quiet"), None))
            row.setStretch(2, 1)
            make.add(row)
        show = Card("Show it", spacing=14)
        grid = QGridLayout()
        grid.setHorizontalSpacing(theme.px(26))
        grid.setVerticalSpacing(theme.px(16))
        for n, (key, icon, title, text) in enumerate(SHOWS):
            cell = hrow(vbox(Sign(icon, "ACCENT", 22, 1.6), None), 4,
                        vbox(button(title, lambda k=key: self.main.go(k), role="link"), label(text, "small", wrap=True), None, spacing=2))
            cell.setStretch(2, 1)
            grid.addLayout(cell, n // 2, n % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        show.body.addLayout(grid)
        safe = Card("Before anybody sits on it", spacing=6)
        safe.add(label("A passed check is a comparison of numbers, not a certificate of passenger safety, and DMX is not a safety function. Test a real "
                       "platform without anybody on it first, with a hand near the switch. Fog, water, heat, scent and strobe need a room that is ready "
                       "for them, and people who expect them.", "small", wrap=True))
        return _sheet(make, show, safe)

    def _keys(self) -> QWidget:
        cards = []
        for title, rows in KEYS:
            card = Card(title, spacing=8)
            grid = QGridLayout()
            grid.setHorizontalSpacing(theme.px(16))
            grid.setVerticalSpacing(theme.px(7))
            for n, (key, text) in enumerate(rows):
                where, column = (n, 0) if n < (len(rows) + 1) // 2 else (n - (len(rows) + 1) // 2, 2)
                grid.addWidget(label(key, "key"), where, column, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
                grid.addWidget(label(text, "small", wrap=True), where, column + 1)
            grid.setColumnStretch(1, 1)
            grid.setColumnStretch(3, 1)
            card.body.addLayout(grid)
            cards.append(card)
        return _sheet(*cards)

    def _about(self) -> QWidget:
        card = Card(spacing=12)
        card.body.addLayout(hrow(Mark(52), 8, vbox(label(f"{PRODUCT_TITLE} {__version__}", "title"),
                                                    label("Motion, vibration and effects from video; one timeline for all of them; show control for motion platforms, "
                                                          "DMX devices and bass shakers.", "small", wrap=True), spacing=3), None))
        card.add(label("Everything runs on this computer: no video, picture or sound leaves it.", wrap=True),
                 label("Free software, MIT licence. In it: Python, Qt for Python (LGPL), NumPy, SciPy, OpenCV, PyAV with FFmpeg, pyqtgraph, FastAPI and others; the fonts "
                       "Inter and JetBrains Mono (SIL Open Font License 1.1); the icons of Lucide (ISC licence); device data from the Open Fixture Library (MIT). Scenes are "
                       "found with a CLIP ViT-B/32 picture model (OpenCLIP, MIT) and an audio tagging model (icefall / sherpa-onnx, Apache-2.0). "
                       "THIRD_PARTY_LICENSES.md has all of them.", "small", wrap=True),
                 label("A passed check is a comparison of numbers, not a passenger-safety certificate. DMX output is not a safety function.", "warning", wrap=True))
        return _sheet(card)
