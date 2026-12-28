"""Every function of the command line, with a form for its settings.

``ToolsWindow`` is the place "All functions": on the left all of them in plain words, with a search; then the
chosen one: what it does, its settings (filled in with what the Editor knows - the open video, the platform,
the venue patch), the same thing as a command to copy, and Run; below, what runs, several at once if need be.
``PartPage`` is the same for one part - a live show, an interactive show, streaming - with its tasks in a row
and room for what the show says about itself. The functions, their settings and the explanations come from
the command line itself (fivedx_studio.commands).
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QTabWidget,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import commands, platforms
from ..commands import FOLDER, OPEN, PATHS, SAVE, Command, Field
from ..theatre import default_folder
from . import icons, theme
from .files import choose_folder, open_file, open_files, save_file
from .jobs import JobView
from .widgets import Card, Flow, Header, RowPainter, Segmented, Sign, Switch, button, icon_button, label, vbox

AXES = (("surge", "mm"), ("sway", "mm"), ("heave", "mm"), ("roll", "°"), ("pitch", "°"), ("yaw", "°"))
HINTS = {"pose": "Millimetres and degrees. (The command takes metres and radians.)", "password": "Not shown, not kept, not a part of the command"}
NOT_KEPT = {"password_stdin", "key"}                      # never written to the file with the last settings
# what the Editor already knows, by the kind of file an option wants
KNOWN = {commands.VIDEO: "video", commands.MOTION: "motion", commands.EFFECTS: "motion", commands.PROFILE: "profile", commands.PATCH: "patch"}
KNOWN_NAMES = {"video": "The open video", "motion": "The open motion file", "profile": "The Editor's platform", "patch": "The venue patch in use",
               "live_config": "The live show's file", "play_config": "The Interaction window's file", "server_config": "This computer's Control Server",
               "controller_config": "This computer's show service"}
CONFIG_KINDS = {"live": "live", "play": "play", "server": "server", "controller": "controller"}   # part -> settings file
LIVE_SHOW = {("live", "run"), ("live", "check")}
RELATED: dict[tuple[str, ...], tuple[tuple[str, ...], ...]] = {
    ("live", "run"): (("live", "check"), ("live", "monitor"), ("live", "sim"), ("live", "sources")),
    ("live", "monitor"): (("live", "run"), ("live", "sim"), ("live", "sources")),
    ("live", "check"): (("live", "run"), ("live", "monitor")),
    ("live", "convert"): (("live", "info"), ("live", "align")),
    ("play", "run"): (("play", "check"), ("play", "bots"), ("play", "send"), ("play", "addon")),
    ("play", "check"): (("play", "run"),),
    ("play", "bots"): (("play", "run"), ("play", "status")),
    ("play", "addon"): (("play", "run"), ("live", "sender")),
    ("stream", "serve"): (("stream", "check"), ("stream", "prepare"), ("stream", "probe"), ("stream", "cert")),
    ("stream", "check"): (("stream", "prepare"), ("stream", "serve")),
    ("controller", "nudge"): (("controller", "ports"), ("controller", "pose")),
    ("controller", "pose"): (("controller", "ik"), ("controller", "nudge")),
    ("fx", "check-patch"): (("fx", "ready"), ("fx", "fire")),
    ("fx", "monitor"): (("fx", "play"), ("fx", "fire")),
    ("server", "backup"): (("server", "restore"),),
}


def in_the_window(text: str) -> str:
    """A help text without the commands a terminal needs to go on: here a button does it."""
    return re.sub(r"\s*\((?:see )?'5dx [^']*'\)|; `5dx [^`]*` lists them", "", text)


def sentence(text: str) -> str:
    """A help text as a sentence begins - but not a file name or a command."""
    first = text.split(" ", 1)[0].rstrip(":,;")
    return text[:1].upper() + text[1:] if first.isalpha() else text


class Entry(QWidget):
    """The input for one option."""

    changed = Signal()

    def __init__(self, field: Field, window: ToolsWindow, command: Command) -> None:
        super().__init__()
        self.field = field
        self.window_ = window
        self.command = command
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.px(6))
        usual = "as in the settings file" if any(f.dest == "config" for f in command.all_fields) else "as usual"
        self.line: QLineEdit | None = None
        self.box: QCheckBox | None = None
        self.combo: QComboBox | None = None
        self.area: QPlainTextEdit | None = None
        self.pose: list[QLineEdit] = []
        kind = field.kind
        if kind == "flag":
            self.box = Switch(field.label, self)
            self.box.toggled.connect(self.changed)
            row.addWidget(self.box)
            row.addStretch(1)
        elif kind == "yesno":
            self.combo = QComboBox(self)
            for text, value in ((usual, ""), ("yes", "yes"), ("no", "no")):
                self.combo.addItem(text, value)
            self.combo.currentIndexChanged.connect(self.changed)
            row.addWidget(self.combo)
            row.addStretch(1)
        elif kind == "choice":
            self.combo = QComboBox(self)
            if not field.required:
                self.combo.addItem(f"{field.default}  (as usual)" if field.default else usual, "")
            for c in field.choices:
                self.combo.addItem(commands.choice_title(field, c), c)
            self.combo.setMinimumWidth(theme.px(180))
            self.combo.currentIndexChanged.connect(self.changed)
            row.addWidget(self.combo, 1 if field.dest in ("source", "format") else 0)
            if field.dest not in ("source", "format"):
                row.addStretch(1)
        elif kind == "pose":
            for axis, unit in AXES:
                part = QVBoxLayout()
                part.setSpacing(1)
                name = QLabel(f"{axis} {unit}", self)
                name.setObjectName("small")
                part.addWidget(name)
                line = QLineEdit(self)
                line.setPlaceholderText("0")
                line.textChanged.connect(self.changed)
                part.addWidget(line)
                row.addLayout(part)
                self.pose.append(line)
        elif kind == PATHS or (field.many and kind == OPEN):
            self.area = QPlainTextEdit(self)
            self.area.setPlaceholderText("one per line")
            self.area.setFixedHeight(theme.px(58))
            self.area.textChanged.connect(self.changed)
            row.addWidget(self.area, 1)
            row.addWidget(self._browse(), 0, Qt.AlignmentFlag.AlignTop)
        else:
            self.line = QLineEdit(self)
            self.line.setPlaceholderText(self._placeholder())
            self.line.textChanged.connect(self.changed)
            if kind == "password":
                self.line.setEchoMode(QLineEdit.EchoMode.Password)
            if kind in ("int", "float"):
                self.line.setFixedWidth(theme.px(150))
            row.addWidget(self.line, 0 if kind in ("int", "float") else 1)
            if kind in (OPEN, SAVE, FOLDER):
                row.addWidget(self._browse())
            elif kind in ("int", "float"):
                row.addStretch(1)
        for w in (self.line, self.box, self.combo, self.area):
            if w is not None:
                w.setAccessibleName(field.label)
                w.setToolTip(field.help)
                self.setFocusProxy(w)

    def _placeholder(self) -> str:
        f = self.field
        if f.default:
            return f.default
        if f.kind == "repeat":
            return "yaw=-1 roll=0" if f.dest == "axis" else "several with a space between"
        return "needed" if f.required else ""

    def _browse(self) -> QToolButton:
        choose = icon_button("save" if self.field.kind == SAVE else "folder-open", None, "Choose", size=16)
        menu = QMenu(choose)
        menu.aboutToShow.connect(lambda: self._fill_menu(menu))
        choose.setMenu(menu)
        choose.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        return choose

    def _fill_menu(self, menu: QMenu) -> None:
        menu.clear()
        f = self.field
        multi = self.area is not None
        if f.kind == SAVE:
            menu.addAction("Write to…").triggered.connect(self.choose)
        elif f.kind == FOLDER:
            menu.addAction("Choose a folder…").triggered.connect(self.choose)
        else:
            menu.addAction("Add files…" if multi else "Choose a file…").triggered.connect(self.choose)
        if f.kind == PATHS and f.files == commands.VIDEO:
            menu.addAction("Add a folder…").triggered.connect(self._add_folder)
        known = self.window_.known()
        name = KNOWN.get(f.files, "")
        if f.dest == "config":
            name = f"{CONFIG_KINDS.get(self.command.part.name, '')}_config"
        if known.get(name):
            menu.addAction(f"{KNOWN_NAMES[name]}  ({Path(str(known[name])).name})").triggered.connect(lambda: self.add(str(known[name])))
        if f.files == commands.PROFILE:
            menu.addSeparator()
            groups: dict[str, QMenu] = {}
            for e in platforms.examples():
                sub = groups.get(e.group) or groups.setdefault(e.group, menu.addMenu(f"Example: {e.group}"))
                sub.addAction(f"{e.name}   ({e.board})").triggered.connect(lambda _=False, p=str(e.file): self.add(p))
        kind = self.window_.config_kind(self.command, f)
        if kind:
            menu.addSeparator()
            menu.addAction("New from the example…").triggered.connect(lambda: self.window_.edit_config(kind, "", self))
            edit = menu.addAction("Edit this file…")
            edit.setEnabled(bool(self.text()))
            edit.triggered.connect(lambda: self.window_.edit_config(kind, self.text(), self))

    def choose(self) -> None:
        f = self.field
        start = self.text() or str(self.window_.folder())
        kinds = f"{f.files};;All files (*)" if f.files and "(*)" not in f.files else f.files or "All files (*)"
        if self.area is not None:
            paths = open_files(self, f.label, "", kinds)
            for p in paths:
                self.add(p)
            return
        if f.kind == FOLDER:
            path = choose_folder(self, f.label, start)
        elif f.kind == SAVE:
            path = save_file(self, f.label, start, kinds)
        else:
            path = open_file(self, f.label, start, kinds)
        if path:
            self.add(path)

    def _add_folder(self) -> None:
        path = choose_folder(self, self.field.label)
        if path:
            self.add(path)

    def add(self, path: str) -> None:
        if self.field.dest == "config" and self.command.id in LIVE_SHOW:
            form = self.parentWidget()
            while form is not None and not isinstance(form, Form):
                form = form.parentWidget()
            if form is not None:                          # the platform that was filled in for a show without a file goes
                entry = form.entries.get("platform")
                if entry is not None and entry.value() == [self.window_.known().get("profile")]:
                    entry.set([])
        if self.area is not None:
            old = self.area.toPlainText().rstrip("\n")
            self.area.setPlainText(f"{old}\n{path}" if old else path)
        elif self.line is not None:
            self.line.setText(path)

    def text(self) -> str:
        if self.line is not None:
            return self.line.text().strip()
        if self.area is not None:
            return self.area.toPlainText().strip()
        return ""

    # ------------------------------------------------------------------ the value, as fivedx_studio.commands takes it
    def value(self) -> Any:
        f = self.field
        if self.box is not None:
            return self.box.isChecked()
        if self.combo is not None:
            chosen = str(self.combo.currentData() or "")
            return {"yes": True, "no": False}.get(chosen) if f.kind == "yesno" else chosen
        if self.pose:
            numbers = []
            for (_axis, unit), line in zip(AXES, self.pose, strict=True):
                text = line.text().strip().replace(",", ".")
                try:
                    number = float(text or 0)
                except ValueError:
                    return text
                numbers.append(number / 1000 if unit == "mm" else number * 0.017453292519943295)
            return ",".join(f"{n:.6g}" for n in numbers)
        if self.area is not None:
            return [line.strip() for line in self.area.toPlainText().splitlines() if line.strip()]
        text = self.text()
        if f.kind == "repeat":
            return [t for t in re.split(r"[\s,]+" if f.dest == "axis" else r"\s+", text) if t]
        return text

    def set(self, value: Any) -> None:
        if self.box is not None:
            self.box.setChecked(bool(value))
        elif self.combo is not None:
            wanted = {True: "yes", False: "no", None: ""}.get(value, "") if self.field.kind == "yesno" else str(value or "")
            index = self.combo.findData(wanted)
            self.combo.setCurrentIndex(max(index, 0))
        elif self.pose:
            numbers = [float(v) for v in str(value).split(",")] if value else [0.0] * 6
            for (_axis, unit), line, n in zip(AXES, self.pose, numbers, strict=True):
                shown = n * 1000 if unit == "mm" else n / 0.017453292519943295
                line.setText(f"{shown:.4g}" if n else "")
        elif self.area is not None:
            self.area.setPlainText("\n".join(value) if isinstance(value, list | tuple) else str(value or ""))
        elif self.line is not None:
            self.line.setText(" ".join(str(v) for v in value) if isinstance(value, list | tuple) else str(value if value is not None else ""))


class Form(QWidget):
    """The chosen function: its settings, the command, Run."""

    run_asked = Signal()

    def __init__(self, command: Command, window: ToolsWindow, choose: Callable[..., object] | None = None, titled: bool = True) -> None:
        super().__init__()
        self.command = command
        self.window_ = window
        self.entries: dict[str, Entry] = {}
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        inner = QWidget()
        outer = QVBoxLayout(inner)
        m = theme.px(18)
        outer.setContentsMargins(m, theme.px(16), m, theme.px(10))
        outer.setSpacing(theme.px(12))
        about = sentence(command.help)
        about += ("" if about.endswith((".", "?")) else ".") + ("  It runs until you stop it." if command.runs else "")
        self.about = label(about, "small", wrap=True)
        words = vbox(self.about, spacing=3)
        if titled:
            words.insertWidget(0, label(command.title, "title", wrap=True))
        outer.addLayout(words)
        main = [f for f in command.all_fields if f.main]
        more = [f for f in command.all_fields if not f.main]
        if len(more) <= 2:
            main, more = main + more, []
        if main:
            outer.addWidget(self._fields(main))
        self.note = label("", "note", wrap=True)         # what to switch on in the game
        self.note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.note.hide()
        outer.addWidget(self.note)
        if more:
            self.btn_more = QPushButton(f"More settings ({len(more)})", self)
            self.btn_more.setObjectName("quiet")
            self.btn_more.setCheckable(True)
            icons.put(self.btn_more, "chevron-right", "ACCENT", "ACCENT", 14)
            self.box_more = self._fields(more)
            self.box_more.hide()

            def toggle(on: bool) -> None:
                self.box_more.setVisible(on)
                icons.put(self.btn_more, "chevron-down" if on else "chevron-right", "ACCENT", "ACCENT", 14)
            self.btn_more.toggled.connect(toggle)
            row = QHBoxLayout()
            row.addWidget(self.btn_more)
            row.addStretch(1)
            outer.addLayout(row)
            outer.addWidget(self.box_more)
        related = RELATED.get(command.id, ())
        if related and titled:
            links = Flow(4)
            for name in related:
                links.addWidget(button(commands.find(*name).title, lambda n=name: (choose or window.choose)(*n), "arrow-right", "quiet"))
            see = QWidget()
            see.setLayout(vbox(label("See also", "hint"), links, spacing=2))
            outer.addWidget(see)
        outer.addStretch(1)
        area = QScrollArea(self)
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(inner)
        self.area = area
        whole.addWidget(area, 1)

        foot = QVBoxLayout()
        foot.setContentsMargins(m, theme.px(8), m, m)
        foot.setSpacing(theme.px(8))
        self.problem = label("", "danger", wrap=True)
        self.problem.hide()
        foot.addWidget(self.problem)
        row = QHBoxLayout()
        row.setSpacing(theme.px(6))
        self.btn_run = button("Start" if command.runs else "Run", self.run_asked.emit, "play", "primary", "Ctrl+Enter")
        self.btn_run.setMinimumWidth(theme.px(104))
        row.addWidget(self.btn_run)
        self.line = QLineEdit(self)
        self.line.setObjectName("code")
        self.line.setReadOnly(True)
        self.line.setAccessibleName("The same as a command")
        self.line.setToolTip("The same in a terminal")
        row.addWidget(self.line, 1)
        row.addWidget(icon_button("copy", lambda: QGuiApplication.clipboard().setText(self.line.text()), "Copy this command", size=16))
        foot.addLayout(row)
        whole.addLayout(foot)
        for e in self.entries.values():
            e.changed.connect(self.refresh)
        self.refresh()

    def _fields(self, fields: list[Field]) -> QWidget:
        """One below the other: its name, the field, what it means. Two short ones stand side by side."""
        box = QWidget(self)
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(theme.px(14))
        grid.setVerticalSpacing(theme.px(14))
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        row = column = 0
        for f in fields:
            entry = Entry(f, self.window_, self.command)
            self.entries[f.dest] = entry
            text = HINTS.get(f.kind) or sentence(in_the_window(f.help))
            if text.lower() == f.label.lower():
                text = ""                                 # (once is enough)
            cell = QWidget(box)
            lay = vbox(spacing=4)
            cell.setLayout(lay)
            if f.kind != "flag":
                name = label(f.label + ("  (needed)" if f.required else ""))
                name.setToolTip(f.help)
                lay.addWidget(name)
            lay.addWidget(entry)
            if text:
                hint = label(text, "hint", wrap=True)
                hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
                lay.addWidget(hint)
            lay.addStretch(1)
            short = f.kind in ("int", "float") and len(text) < 90
            if not short and column:
                row, column = row + 1, 0
            grid.addWidget(cell, row, column, 1, 1 if short else 2)
            row, column = (row, 1) if short and not column else (row + 1, 0)
        return box

    def values(self) -> dict[str, Any]:
        return {dest: e.value() for dest, e in self.entries.items()}

    def fill(self, values: Mapping[str, Any]) -> None:
        for dest, value in values.items():
            if dest in self.entries:
                self.entries[dest].set(value)
        hidden = [f.dest for f in self.command.all_fields if not f.main]
        if hasattr(self, "btn_more") and any(not commands._empty(self.entries[d].value()) for d in hidden if d in self.entries):
            self.btn_more.setChecked(True)
        self.refresh()

    def refresh(self) -> None:
        values = self.values()
        self.line.setText(self.command.text(values))
        self.line.setCursorPosition(0)
        self.problem.hide()
        source = str(values.get("source") or values.get("format") or "") if self.command.part.name == "live" else ""
        self.note.setText(commands.source_note(source) if source else "")
        self.note.setVisible(bool(self.note.text()))

    def say(self, problem: str) -> None:
        self.problem.setText(problem)
        self.problem.setVisible(bool(problem))


class MenuButton(QPushButton):
    """A button with a menu that is made when it is opened."""

    def __init__(self, text: str, fill: Callable[[QMenu], None], tip: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        icons.put(self, "chevron-down", "FG_MUTED")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)       # the arrow after the word
        self.fill = fill
        self.setToolTip(tip)
        self.clicked.connect(self.open_menu)

    def entries(self) -> QMenu:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.fill(menu)
        return menu

    def open_menu(self) -> None:
        self.entries().popup(self.mapToGlobal(self.rect().bottomLeft()))


def fill_part_menu(menu: QMenu, parts: tuple[str, ...], choose: Callable[..., object]) -> None:
    """Every function of these parts as menu entries."""
    if not menu.isEmpty():
        return
    for part in parts:
        found = commands.commands(part)
        if menu.actions():
            menu.addSeparator()
        for c in found:
            if not c.developer:
                entry = menu.addAction(f"{c.title}…")
                entry.setToolTip(c.help)
                entry.triggered.connect(lambda _=False, n=c.id: choose(*n))
        if not found:
            menu.addAction("(not installed here)").setEnabled(False)


class Jobs(QTabWidget):
    """What runs, and what has ended: a tab for each function."""

    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setDocumentMode(True)
        self.hide()

    def views(self) -> list[JobView]:
        return [w for w in (self.widget(i) for i in range(self.count())) if isinstance(w, JobView)]

    def take(self, command: Command, folder: str) -> JobView:
        """The view for a function: the one of its last run, unless that is still going on."""
        view = next((v for v in self.views() if v.property("function") == command.id and not v.running), None)
        if view is None:
            view = JobView(command.title, command.keys, folder)
            view.setProperty("function", command.id)
            view.command = command
            view.state_changed.connect(self._mark)
            theme.adopt(view)
            index = self.addTab(view, command.title)
            close = icon_button("x", lambda v=view: self.close_tab(self.indexOf(v)), "Stop it and close this" if command.runs else "Close this", size=12)
            self.tabBar().setTabButton(index, QTabBar.ButtonPosition.RightSide, close)
        self.show()
        self.setCurrentWidget(view)
        return view

    def _mark(self) -> None:
        for i, v in enumerate(self.views()):
            self.setTabIcon(i, icons.icon("circle-play", "SUCCESS") if v.running else icons.icon("circle", "FG_SUBTLE"))
        self.changed.emit()

    def close_tab(self, index: int) -> None:
        view = self.widget(index)
        if isinstance(view, JobView):
            if view.running:                              # first stop it; the tab goes when it has ended
                view.ended.connect(lambda _code, v=view: self._drop(v))
                view.stop()
                return
            self._drop(view)

    def _drop(self, view: JobView) -> None:
        index = self.indexOf(view)
        if index >= 0:
            self.removeTab(index)
            view.deleteLater()
        self.setVisible(self.count() > 0)
        self.changed.emit()


class ToolsWindow(QWidget):
    """All functions of ``5dx`` in one place."""

    running_changed = Signal(int)                         # how many functions run now

    def __init__(self, main: Any = None, memory: Path | None = None) -> None:
        super().__init__(None)
        self.main = main
        self.memory = memory if memory is not None else self.folder() / "tools.json"
        self.kept: dict[str, dict[str, Any]] = self._load()
        self.form: Form | None = None
        self.homes: list[Jobs] = []                       # where functions run: here, and on the pages of the shows
        self.setObjectName("window")
        self.setWindowTitle("All functions")
        self._build()
        theme.adopt(self)
        self.resize(1240, 820)
        self.choose("controller", "check-platform")

    # ------------------------------------------------------------------ building
    def _build(self) -> None:
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        self.head = Header("All functions", "Everything the program can do, with a form. The same as a command stands below each.")
        whole.addWidget(self.head)
        split = QSplitter(Qt.Orientation.Horizontal, self)
        split.setContentsMargins(theme.px(14), 0, theme.px(14), theme.px(14))
        left = Card(spacing=8)
        left.setMinimumWidth(theme.px(280))
        self.search = QLineEdit(left)
        self.search.setPlaceholderText("Search   (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._first)
        left.add(self.search)
        self.tree = QTreeWidget(left)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(0)
        self.tree.setItemDelegate(RowPainter(self.tree))
        self.tree.setMouseTracking(True)
        self.tree.setAccessibleName("All functions")
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items: dict[tuple[str, ...], QTreeWidgetItem] = {}
        for part in commands.PARTS:
            top = QTreeWidgetItem([part.title])
            top.setToolTip(0, part.about)
            top.setFont(0, theme.font(9.5, medium=True))
            top.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.tree.addTopLevelItem(top)
            for c in commands.commands(part.name):
                item = QTreeWidgetItem([c.title + ("  (developers)" if c.developer else "")])
                item.setToolTip(0, f"{c.help}\n5dx {' '.join(c.id)}")
                item.setData(0, Qt.ItemDataRole.UserRole, c.id)
                top.addChild(item)
                self.items[c.id] = item
            top.setExpanded(part.name == "controller")
            if not top.childCount():
                top.setText(0, f"{part.title}  (not installed)")
        self.tree.currentItemChanged.connect(self._chosen)
        self.tree.itemClicked.connect(self._clicked)
        left.body.addWidget(self.tree, 1)
        split.addWidget(left)
        self.right = QSplitter(Qt.Orientation.Vertical, split)
        self.form_area = Card(spacing=0)
        self.form_area.body.setContentsMargins(0, 0, 0, 0)
        self.form_area.setMinimumHeight(theme.px(220))
        self.right.addWidget(self.form_area)
        lower = Card(spacing=0)
        lower.body.setContentsMargins(theme.px(16), theme.px(8), theme.px(16), theme.px(14))
        self.tabs = Jobs()
        self.add_home(self.tabs)
        lower.add(self.tabs)
        lower.hide()
        self.tabs.changed.connect(lambda: lower.setVisible(self.tabs.count() > 0))
        self.below = lower
        self.right.addWidget(lower)
        self.right.setStretchFactor(0, 3)
        self.right.setStretchFactor(1, 2)
        self.right.setChildrenCollapsible(False)
        split.addWidget(self.right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([theme.px(340), theme.px(900)])
        split.setChildrenCollapsible(False)
        whole.addWidget(split, 1)
        find = QShortcut(QKeySequence("Ctrl+F"), self, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        find.activated.connect(self.focus_search)
        go = QShortcut(QKeySequence("Ctrl+Return"), self, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        go.activated.connect(self.run_form)

    def add_home(self, jobs: Jobs) -> None:
        """Another place where functions run (the page of a show)."""
        self.homes.append(jobs)
        jobs.changed.connect(self._running)

    def focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    # ------------------------------------------------------------------ choosing a function
    def _filter(self, text: str) -> None:
        words = text.lower().split()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            assert top is not None
            shown = 0
            for k in range(top.childCount()):
                item = top.child(k)
                assert item is not None
                c = commands.find(*item.data(0, Qt.ItemDataRole.UserRole))
                hay = " ".join((c.part.title, c.title, c.help, " ".join(c.id), *(f"{f.label} {f.flag}" for f in c.all_fields))).lower()
                hit = all(w in hay for w in words)
                item.setHidden(not hit)
                shown += hit
            top.setHidden(shown == 0)
            top.setExpanded(shown > 0 if words else top.isExpanded() or self._has_current(top))

    def _has_current(self, top: QTreeWidgetItem) -> bool:
        item = self.tree.currentItem()
        return item is not None and item.parent() is top

    def _first(self) -> None:
        words = self.search.text().lower().split()
        hits = [i for i in self.items.values() if not i.isHidden()]
        titled = [i for i in hits if all(w in i.text(0).lower() for w in words)]
        if hits:
            self.tree.setCurrentItem((titled or hits)[0])

    def _clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        if item.childCount():
            item.setExpanded(not item.isExpanded())

    def _chosen(self, item: QTreeWidgetItem | None, _old: QTreeWidgetItem | None = None) -> None:
        name = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if name:
            self._show_form(commands.find(*name))

    def choose(self, *name: str, **values: Any) -> Form:
        """Show a function; ``values`` go into its form."""
        item = self.items.get(name)
        if item is None:
            raise KeyError(" ".join(name))
        if item.isHidden():
            self.search.clear()
        top = item.parent()
        if top is not None:
            top.setExpanded(True)
        if self.tree.currentItem() is item:
            self._show_form(commands.find(*name))
        else:
            self.tree.setCurrentItem(item)
        self.tree.scrollToItem(item)
        assert self.form is not None
        if values:
            self.form.fill(values)
        return self.form

    def make_form(self, command: Command, choose: Callable[..., object] | None = None, titled: bool = True) -> Form:
        """The form of a function, filled in with what is known and what was set the last time."""
        form = Form(command, self, choose, titled)
        form.fill(self._start_values(command))
        theme.adopt(form)
        return form

    def _show_form(self, command: Command) -> None:
        self.keep(self.form)
        form = self.make_form(command)
        form.run_asked.connect(self.run_form)
        if self.form is not None:
            self.form.setParent(None)
            self.form.deleteLater()
        self.form_area.body.addWidget(form, 1)
        self.form = form

    # ------------------------------------------------------------------ what is filled in
    def folder(self) -> Path:
        """Where files without a folder of their own go."""
        return default_folder().parent

    def known(self) -> dict[str, Any]:
        """What the Editor has open."""
        out: dict[str, Any] = {}
        theatre = default_folder()
        server = getattr(self.main, "server", None)
        if server is not None and server.theatre.folder != theatre.resolve():
            theatre = server.theatre.folder
            out["folder"] = str(theatre)
        out["server_config"], out["controller_config"] = str(theatre / "server.toml"), str(theatre / "controller.toml")
        m = self.main
        if m is None:
            return out
        p = m.project
        out["video"] = m.stream_source() or ""
        out["motion"] = getattr(m, "last_export", "") or (str(p.motion_path) if p.motion_path else "")
        profile = p.extraction.profile
        out["profile"] = profile.source if profile is not None and profile.source and Path(profile.source).is_file() else ""
        out["patch"] = p.patch_path if p.patch_path and Path(p.patch_path).is_file() else ""
        out["platforms"] = ",".join(m._platform_ids())
        out["programme_id"] = str(m.in_pid.value())
        out["projection"], out["stereo"] = m.in_proj.currentText(), m.in_stereo.currentText()
        if m.interaction is not None and m.interaction.path:
            out["play_config"] = m.interaction.path
        return {k: v for k, v in out.items() if v}

    def _start_values(self, command: Command) -> dict[str, Any]:
        """What is known goes into what is needed; then the settings of the last time, and of the neighbours."""
        known, values = self.known(), {}
        for f in command.all_fields:
            name = KNOWN.get(f.files, "") if f.files != commands.TOML else f"{CONFIG_KINDS.get(command.part.name, '')}_config"
            if f.required and known.get(name):
                values[f.dest] = [known[name]] if f.many else known[name]
            elif f.dest == "config" and command.part.name == "server" and known.get(name):
                values[f.dest] = known[name]
            elif f.dest in ("platforms", "programme_id", "folder") and known.get(f.dest) and known[f.dest] != f.default:
                values[f.dest] = known[f.dest]
        kept = {**self.kept.get(command.part.name, {}), **self.kept.get(" ".join(command.id), {})}
        for f in command.all_fields:
            if f.dest in kept and not (f.dest in values and f.kind == OPEN):      # what is open now goes before what was
                value = _still_there(kept[f.dest]) if f.kind == OPEN else kept[f.dest]
                if not commands._empty(value):
                    values[f.dest] = value
        if command.id in LIVE_SHOW and known.get("profile") and not values.get("config") and not values.get("platform"):
            values["platform"] = [known["profile"]]                # without one, only effects and sound would run
        return values

    def keep(self, form: Form | None) -> None:
        """Remember the settings: the neighbours of a function (check, watch, run) take over what they share."""
        if form is None:
            return
        shared = {"config", "source", "port", "host", "file", "gain", "axis", "platform", "simulate", "patch", "key", "url", "bind", "paths"}
        values = {k: v for k, v in form.values().items() if not commands._empty(v)}
        c = form.command
        self.kept[" ".join(c.id)] = {k: v for k, v in values.items() if k != "password_stdin"}
        part = self.kept.setdefault(c.part.name, {})
        for f in c.fields:
            if f.dest in shared and f.kind != SAVE:
                part.pop(f.dest, None)
                if f.dest in values:
                    part[f.dest] = values[f.dest]
                for other in commands.commands(c.part.name):                       # the newest one counts
                    if other.id != c.id:
                        self.kept.get(" ".join(other.id), {}).pop(f.dest, None)

    def _load(self) -> dict[str, dict[str, Any]]:
        try:
            data = json.loads(self.memory.read_text(encoding="utf-8"))
            return {str(k): dict(v) for k, v in data.items()} if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def _save(self) -> None:
        self.keep(self.form)
        data = {k: {n: v for n, v in values.items() if n not in NOT_KEPT} for k, values in self.kept.items()}
        try:
            self.memory.parent.mkdir(parents=True, exist_ok=True)
            self.memory.write_text(json.dumps({k: v for k, v in data.items() if v}, indent=1, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass                                          # not worth a message: the fields are simply empty next time

    # ------------------------------------------------------------------ settings files
    def config_kind(self, command: Command, f: Field) -> str:
        """Which settings file an option means (for "New from the example" and "Edit")."""
        if self.main is None or f.kind != OPEN:
            return ""
        if f.dest == "config":
            return CONFIG_KINDS.get(command.part.name, "")
        return {commands.PROFILE: "platform", commands.PATCH: "patch"}.get(f.files, "analysis" if f.dest == "settings" else "")

    def edit_config(self, kind: str, path: str, entry: Entry | None = None) -> None:
        editor = self.main.show_config(kind, path)
        if entry is not None:
            editor.on_saved = lambda p: entry.add(p) if entry.area is None else None

    # ------------------------------------------------------------------ running
    def run_form(self) -> JobView | None:
        form = self.form
        if form is None:
            return None
        values = form.values()
        problem = form.command.problem(values)
        form.say(problem)
        return None if problem else self.run(form.command, values)

    def start(self, *name: str, **values: Any) -> JobView | None:
        """Show a function with these settings and run it."""
        self.choose(*name, **values)
        return self.run_form()

    def run(self, command: Command, values: Mapping[str, Any], home: Jobs | None = None) -> JobView:
        folder = self.folder()
        folder.mkdir(parents=True, exist_ok=True)
        self._save()
        self._make_theatre(str(values.get("config") or ""))
        jobs = home if home is not None else self.tabs
        first = jobs.count() == 0
        view = jobs.take(command, str(folder))
        if jobs is self.tabs:
            self.below.show()
            if first:
                self.right.setSizes([max(self.right.height() - theme.px(330), theme.px(260)), theme.px(330)])
        view.on_end = lambda code, v=view, given=dict(values): self._ended(v, command, given, code)  # type: ignore[misc]
        secret = str(values["password_stdin"]) if values.get("password_stdin") else None
        view.run(command.argv(values), command.text(values), secret)
        return view

    def _make_theatre(self, config: str) -> None:
        """The settings files of this computer's Control Server are written when it starts. If it never has, now is the time."""
        known = self.known()
        if not config or Path(config).is_file() or Path(config).resolve() not in (
                Path(known["server_config"]).resolve(), Path(known["controller_config"]).resolve()):
            return
        from ..theatre import Theatre, TheatreError

        window = getattr(self.main, "server", None)               # its window knows the password already: the same one must be used
        with contextlib.suppress(TheatreError, OSError):          # (the function itself then says that the file is missing)
            if window is not None:
                with window.poller.lock:
                    window.theatre.write_configs()
            else:
                Theatre(Path(config).parent).write_configs()

    def views(self) -> list[JobView]:
        return [v for jobs in self.homes for v in jobs.views()]

    def running(self) -> int:
        return sum(v.running for v in self.views())

    def running_views(self) -> list[JobView]:
        return [v for v in self.views() if v.running]

    def _running(self) -> None:
        self.running_changed.emit(self.running())

    def _ended(self, view: JobView, command: Command, values: Mapping[str, Any], code: int) -> None:
        """What a function has made can be opened right there."""
        if code != 0:
            return
        for path in written(command, values, self.folder()):
            if path.is_dir():
                view.offer("Open the folder", partial(show_folder, path), str(path))
            elif path.is_file():
                if self.main is not None and path.suffix.lower() in (".motion", ".mp4", ".webm", ".5dlive"):
                    view.offer("Open in the Editor", partial(self.main.open_path, str(path)), str(path))
                view.offer("Show the folder", partial(show_folder, path.parent), str(path))

    def stop_all(self, wait: bool = False) -> None:
        for v in self.views():
            if v.running:
                v.stop()
        if wait:
            for v in self.views():
                if v.job is not None:
                    v.job.wait()

    def closeEvent(self, event: Any) -> None:
        self._save()                                      # what runs goes on; the main window shows how many
        super().closeEvent(event)


class PartPage(QWidget):
    """The functions of one part as a page of their own: its tasks in a row, the form of the chosen one, and
    beside it what the show says about itself and what the function prints."""

    def __init__(self, main: Any, part: str, title: str, subtitle: str, tasks: tuple[tuple[tuple[str, ...], str, str], ...], often: int = 4) -> None:
        """``tasks``: (the function, its name here, an icon); the first ``often`` always in sight, the others behind "More"."""
        super().__init__()
        self.main, self.part = main, part
        self.tools: ToolsWindow = main.show_tools(visible=False)
        self.form: Form | None = None
        self.setObjectName("window")
        self.setWindowTitle(title)
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        self.head = Header(title, subtitle)
        whole.addWidget(self.head)
        row = QWidget()
        flow = Flow(6)
        self.tasks: dict[tuple[str, ...], QPushButton] = {}
        self.rare = [name for name, _text, _icon in tasks[often:]]
        for name, text, icon in tasks:
            b = button(text, lambda n=name: self.choose(*n), icon, "pill", commands.find(*name).title, checkable=True)
            b.setAutoExclusive(True)
            flow.addWidget(b)
            self.tasks[name] = b
            b.setVisible(name not in self.rare)

        def fill(menu: QMenu) -> None:
            for name, text, icon in tasks[often:]:
                menu.addAction(icons.icon(icon, "FG_MUTED"), text).triggered.connect(lambda _=False, n=name: self.choose(*n))
        self.btn_more = MenuButton("More", fill, "The other functions of this part")
        self.btn_more.setObjectName("pill")
        flow.addWidget(self.btn_more)
        row.setLayout(flow)
        self.which = Segmented([("show", "Show"), ("output", "Output")])      # its meters, or what it prints
        self.which.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.which.currentTextChanged.connect(lambda _t: self._turn())
        self.which.hide()
        line = QHBoxLayout()
        line.setContentsMargins(theme.px(14), 0, theme.px(14), theme.px(10))
        line.addWidget(row, 1)
        line.addWidget(self.which)
        whole.addLayout(line)
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setContentsMargins(theme.px(14), 0, theme.px(14), theme.px(14))
        self.form_area = Card(spacing=0)
        self.form_area.body.setContentsMargins(0, 0, 0, 0)
        self.form_area.setMinimumWidth(theme.px(380))
        self.split.addWidget(self.form_area)
        self.side = QWidget()
        self.side_box = QVBoxLayout(self.side)
        self.side_box.setContentsMargins(0, 0, 0, 0)
        self.side_box.setSpacing(theme.px(10))
        self.jobs = Jobs()
        self.tools.add_home(self.jobs)
        self.jobs_card = Card(spacing=0)
        self.jobs_card.body.setContentsMargins(theme.px(16), theme.px(8), theme.px(16), theme.px(14))
        self.jobs_card.add(self.jobs)
        self.stack = QStackedWidget()                     # nothing yet; the meters of a show; what a function prints
        self.meters: Any = None
        self.jobs.changed.connect(self._jobs_changed)
        self.split.addWidget(self.side)
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([theme.px(470), theme.px(860)])
        whole.addWidget(self.split, 1)
        go = QShortcut(QKeySequence("Ctrl+Return"), self, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        go.activated.connect(self.run_form)

    def fill_side(self, nothing: QWidget, meters: Any = None) -> None:
        self.stack.addWidget(nothing)
        self.meters = meters
        if meters is not None:
            self.stack.addWidget(meters)
        self.stack.addWidget(self.jobs_card)
        self.side_box.addWidget(self.stack, 1)

    def _turn(self) -> None:
        """The side shows what there is: nothing yet, the show, or the output."""
        on = self.meters is not None and self.meters.view is not None
        self.which.setVisible(on)
        if not self.jobs.count():
            self.stack.setCurrentIndex(0)
        elif on and self.which.currentText() == "show":
            self.stack.setCurrentWidget(self.meters)
        else:
            self.stack.setCurrentWidget(self.jobs_card)

    def _jobs_changed(self) -> None:
        if self.meters is not None and self.meters.view is not None and not self.meters.view.running:
            self.meters.view = None                       # the show has ended: what it said last stands in the output
        self._turn()

    def choose(self, *name: str, **values: Any) -> Form:
        """Show the form of one of the tasks; a function of another part is shown where it is at home."""
        if name not in self.tasks:
            return self.main.show_function(*name, **values)
        self.tasks[name].setChecked(True)
        for rare in self.rare:                            # one of the others stands beside them while it is chosen
            self.tasks[rare].setVisible(rare == name)
        self.tools.keep(self.form)
        form = self.tools.make_form(commands.find(*name), self.choose, titled=False)
        form.run_asked.connect(self.run_form)
        if self.form is not None:
            self.form.setParent(None)
            self.form.deleteLater()
        self.form_area.body.addWidget(form, 1)
        self.form = form
        if values:
            form.fill(values)
        return form

    def run_form(self) -> JobView | None:
        form = self.form
        if form is None:
            return None
        values = form.values()
        problem = form.command.problem(values)
        form.say(problem)
        if problem:
            return None
        self.tools.keep(form)
        view = self.tools.run(form.command, values, self.jobs)
        self.which.setCurrentText("show" if self.started(view) else "output")
        self._turn()
        return view

    def start(self, *name: str, **values: Any) -> JobView | None:
        self.choose(*name, **values)
        return self.run_form()

    def started(self, _view: JobView) -> bool:
        """For the page of a show: whether its meters follow this function."""
        return False

    def running_view(self, *name: str) -> JobView | None:
        """The running function of this name on this page."""
        return next((v for v in self.jobs.views() if v.running and v.command is not None and v.command.id == name), None)


def empty_state(icon: str, title: str, text: str) -> QWidget:
    """What a place says before there is anything in it."""
    out = QWidget()
    sign = QHBoxLayout()
    sign.addStretch(1)
    sign.addWidget(Sign(icon, "FG_SUBTLE", 38, 1.4))
    sign.addStretch(1)
    head, words = label(title, "heading"), label(text, "small", wrap=True)
    for w in (head, words):
        w.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    lay = vbox(None, sign, head, words, None, spacing=10, margins=(24, 16, 24, 16))
    out.setLayout(lay)
    return out


def _still_there(value: Any) -> Any:
    """A file from the last time, if there still is one. An example is found again where the program is now:
    an AppImage has another place at every start."""
    if isinstance(value, list):
        return [v for v in (_still_there(x) for x in value) if v]
    path = Path(str(value))
    if not path.is_absolute() or path.exists():
        return value
    example = platforms.FOLDER / path.name
    return str(example) if path.parent.name == platforms.FOLDER.name and example.is_file() else ""


def show_folder(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def written(command: Command, values: Mapping[str, Any], folder: Path) -> list[Path]:
    """The files or folders a function has written, as far as its settings say so."""
    given = str(values.get("output") or "") if any(f.dest == "output" and f.kind in (SAVE, FOLDER) for f in command.fields) else ""
    default: dict[tuple[str, ...], Callable[[], Path]] = {
        ("extract", "generate"): lambda: Path(str(values["video"])).with_suffix(".motion"),
        ("fx", "embed"): lambda: Path(str(values["motion"])),
        ("fx", "strip"): lambda: Path(str(values["motion"])),
        ("fx", "extract"): lambda: Path(str(values["motion"])).with_suffix(".fx.json"),
        ("live", "convert"): lambda: Path(str(values["file"])).with_suffix(".motion"),
        ("stream", "prepare"): lambda: Path(str(values["source"])).with_name(Path(str(values["source"])).stem + ".stream.mp4"),
        ("stream", "cert"): lambda: folder,
        ("server", "backup"): lambda: folder,
    }
    if given:
        path = Path(given).expanduser()
        return [path if path.is_absolute() else folder / path]
    return [default[command.id]()] if command.id in default else []
