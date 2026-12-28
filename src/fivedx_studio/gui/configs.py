"""The settings files as text: a live show, an interactive show, a venue patch, a platform profile, the analysis of
a video, the show service, the Control Server.

Every setting there is can be reached here: the complete example with its explanations is one click away, beside
the file. Mistakes in the writing are shown at once, "Check" lets the program itself read the file, and what the
file is for (run it, watch it, use it in the Editor) is one click away. What has a window of its own - the blocks
of an interactive show, the devices of a venue - is easier to change there.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from importlib.resources import files
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeySequence,
    QShortcut,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import commands, platforms
from ..commands import JSON, PATCH, PROFILE, TOML
from ..theatre import default_folder
from . import theme
from .boxes import Box
from .files import open_file, save_file
from .jobs import JobView
from .tools import MenuButton
from .widgets import Card, Elided, Header, button, label, vbox


@dataclass(frozen=True)
class Kind:
    """One kind of settings file."""

    name: str
    title: str
    file: str                                       # its usual name
    files: str                                      # the file dialog's filter
    check: tuple[str, ...] = ()                     # the command that reads it, and what that calls the file
    option: str = "config"
    after: tuple[tuple[str, tuple[str, ...]], ...] = ()     # (button, command): what it is for


KINDS = {k.name: k for k in (
    Kind("live", "Live show", "live.toml", TOML, ("live", "check"), after=(("Run…", ("live", "run")), ("Watch…", ("live", "monitor")))),
    Kind("play", "Interactive show", "play.toml", TOML, ("play", "check"), after=(("Run…", ("play", "run")), ("Simulated players…", ("play", "bots")))),
    Kind("patch", "Venue patch", "patch.toml", PATCH, ("fx", "check-patch"), "patch"),
    Kind("platform", "Platform profile", "platform.toml", PROFILE, ("controller", "check-platform"), "platform"),
    Kind("analysis", "Analysis settings", "analysis.json", JSON),
    Kind("controller", "Show service", "controller.toml", TOML, ("controller", "check-config"), after=(("Run…", ("controller", "run")),)),
    Kind("server", "Control Server", "server.toml", TOML, ("server", "check-config"), after=(("Run…", ("server", "serve")),)),
)}


# ------------------------------------------------------------------ examples to begin with
def _here(text: str, profile: str, count: int) -> str:
    """An example that names the show service's file, with platforms of its own instead: it works on this computer."""
    begin = text.index('controller = "controller.toml"')
    lines = text[begin:].splitlines(keepends=True)
    stop = 1
    while stop < len(lines) and lines[stop].startswith(" "):        # the comment goes on below
        stop += 1
    entries = "".join(f"\n[[platforms]]\nconfig = {json.dumps(profile, ensure_ascii=False)}\nid = \"PLATFORM-{k:02d}\"\n"
                      + (f"link_platform_id = {k}\n" if count > 1 else "") for k in range(1, count + 1))
    rest = "".join(lines[stop:])
    end = rest.index("\n[") if "\n[" in rest else len(rest)         # the rest of [live] stays in its section
    note = '# controller = "controller.toml"  # or: platforms and venue patch from the show service\'s file, without [[platforms]] below\n'
    return text[:begin] + note + rest[:end].rstrip("\n") + "\n" + entries + rest[end:]


def examples(kind: str, profile: str = "") -> tuple[tuple[str, str, Callable[[], str]], ...]:
    """(group, title, the text) of the examples for a kind of file. ``profile``: the platform the Editor uses."""
    if kind == "live":
        from fivedx_live.config import EXAMPLE as LIVE

        own = (("", "With the Editor's platform", lambda: _here(LIVE, profile, 1)),) if profile else ()
        return (*own, ("", "With the show service's platforms (controller.toml)", lambda: LIVE))
    if kind == "play":
        from fivedx_play.config import EXAMPLE as PLAY

        own = (("", "Two seats with the Editor's platform", lambda: _here(PLAY, profile, 2)),) if profile else ()
        return (*own, ("", "With the show service's platforms (controller.toml)", lambda: PLAY))
    if kind == "patch":
        folder = files("fivedx_fx") / "examples"
        return (("", "sACN, Art-Net or USB DMX", lambda: (folder / "patch.example.toml").read_text(encoding="utf-8")),
                ("", "ESP32 boards", lambda: (folder / "patch.esp32.example.toml").read_text(encoding="utf-8")))
    if kind == "platform":
        return tuple((e.group, f"{e.name}   ({e.board})", lambda f=e.file: f.read_text(encoding="utf-8")) for e in platforms.examples())
    if kind == "analysis":
        from fivedx_extractor.pipeline import ExtractionSettings

        return (("", "The usual settings", lambda: json.dumps(ExtractionSettings().to_dict(), indent=2) + "\n"),)
    package = {"controller": "fivedx_motion", "server": "fivedx_server"}[kind]
    return (("", "All settings", lambda: (files(package) / f"{kind}.example.toml").read_text(encoding="utf-8")),)


# ------------------------------------------------------------------ colours
class Colours(QSyntaxHighlighter):
    """TOML and JSON: comments, sections, names, texts, numbers."""

    RULES = (
        ("number", re.compile(r"(?<![\w.\"-])[-+]?(?:0x[0-9a-fA-F]+|\d[\d_]*\.?\d*(?:[eE][-+]?\d+)?)(?![\w.\"])")),
        ("word", re.compile(r"\b(?:true|false|null|inf|nan)\b")),
        ("name", re.compile(r"^\s*[\w.\-\"]+(?=\s*=)|(?<=[{,])\s*[\w\-]+(?=\s*=)|\"[^\"]*\"(?=\s*:)")),
        ("section", re.compile(r"^\s*\[\[?\s*[A-Za-z_\"'][^\],]*\]\]?")),       # (not a row of numbers in a table over several lines)
    )
    TEXT = re.compile(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'')

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self.formats = {}
        for name, colour, bold in (("comment", theme.FG_SUBTLE, False), ("section", theme.DONE, True), ("name", theme.CYAN, False), ("text", theme.SUCCESS, False),
                                   ("number", theme.ATTENTION, False), ("word", theme.ATTENTION, False)):
            f = QTextCharFormat()
            f.setForeground(QColor(colour))
            if bold:
                f.setFontWeight(QFont.Weight.DemiBold)
            self.formats[name] = f

    def highlightBlock(self, text: str) -> None:
        texts = [m.span() for m in self.TEXT.finditer(text)]
        comment = next((i for i, c in enumerate(text) if c == "#" and not any(a < i < b for a, b in texts)), len(text))
        body = text[:comment]
        for name, rule in self.RULES[:2]:
            for m in rule.finditer(body):
                self.setFormat(m.start(), m.end() - m.start(), self.formats[name])
        for a, b in texts:
            if a < comment:
                self.setFormat(a, b - a, self.formats["text"])
        for name, rule in self.RULES[2:]:
            for m in rule.finditer(body):
                self.setFormat(m.start(), m.end() - m.start(), self.formats[name])
        if comment < len(text):
            self.setFormat(comment, len(text) - comment, self.formats["comment"])


def mistake(text: str, json_file: bool) -> tuple[str, int]:
    """What is wrong with the writing ("" = nothing), and in which line (0: not known)."""
    try:
        if json_file:
            json.loads(text)
        else:
            tomllib.loads(text)
    except json.JSONDecodeError as exc:
        return exc.msg, exc.lineno
    except tomllib.TOMLDecodeError as exc:
        found = re.search(r"\(at line (\d+), column \d+\)", str(exc))
        if found:
            return str(exc)[:found.start()].strip(), int(found.group(1))
        return str(exc).replace("(at end of document)", "at the end").strip(), text.count("\n") + 1
    return "", 0


def _pane(read_only: bool = False) -> QPlainTextEdit:
    edit = QPlainTextEdit()
    edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    edit.setObjectName("sheet")
    edit.setFont(theme.mono(9.5))
    edit.setTabStopDistance(4 * edit.fontMetrics().horizontalAdvance(" "))
    edit.setReadOnly(read_only)
    return edit


# ------------------------------------------------------------------ the window
class ConfigWindow(QWidget):
    def __init__(self, kind: str, main: Any = None) -> None:
        super().__init__(None)
        self.kind = KINDS[kind]
        self.main = main
        self.path = ""
        self.saved = ""                                   # the text as it is in the file, or as the example has it
        self.on_saved: Callable[[str], object] | None = None
        self.ask_save_name: Callable[[], str] = self._ask_save_name
        self.ask_discard: Callable[[], str] = self._ask_discard
        self.setObjectName("window")
        self._build()
        theme.adopt(self)
        self.resize(1080, 820)
        self._look = QTimer(self)
        self._look.setSingleShot(True)
        self._look.setInterval(250)
        self._look.timeout.connect(self._spelling)
        self._title()

    # ------------------------------------------------------------------ building
    def _build(self) -> None:
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        self.head = Header(self.kind.title)
        self.btn_new = MenuButton("New", self._fill_new, "Begin with a complete example, with every setting explained", self)
        self.btn_save = button("Save", self.save, "save", "primary", "Ctrl+S")
        self.head.add(self.btn_new, button("Open…", self.open_dialog, "folder-open"), button("Save as…", self.save_as, "copy"), self.btn_save)
        whole.addWidget(self.head)
        card = Card(spacing=8)
        outer = card.body
        bar = QHBoxLayout()
        bar.setSpacing(theme.px(6))
        self.btn_example = button("Example beside it", None, "panel-right", "plain", "Every setting there is, explained, beside this file", checkable=True)
        self.btn_example.toggled.connect(self._show_example)
        bar.addWidget(self.btn_example)
        self.btn_insert = MenuButton("Insert a file's path", self._fill_insert, "At the cursor, written as the file needs it", self)
        self.btn_insert.setObjectName("plain")
        bar.addWidget(self.btn_insert)
        bar.addStretch(1)
        self.words = QLineEdit(self)
        self.words.setPlaceholderText("Find   (Ctrl+F)")
        self.words.setClearButtonEnabled(True)
        self.words.setFixedWidth(theme.px(210))
        self.words.returnPressed.connect(self.find_next)
        bar.addWidget(self.words)
        outer.addLayout(bar)

        self.down = QSplitter(Qt.Orientation.Vertical, self)
        self.across = QSplitter(Qt.Orientation.Horizontal, self.down)
        self.edit = _pane()
        self.edit.setAccessibleName(f"{self.kind.title}: the file's text")
        self.edit.textChanged.connect(self._changed)
        self.edit.cursorPositionChanged.connect(self._where)
        self.across.addWidget(self.edit)
        self.example = _pane(read_only=True)
        self.example.setAccessibleName("The example")
        self.example.hide()
        self.across.addWidget(self.example)
        self.across.setChildrenCollapsible(False)
        self.colours = (Colours(self.edit.document()), Colours(self.example.document()))
        self.down.addWidget(self.across)
        self.job = JobView("Check", folder="")
        self.job.hide()
        self.down.addWidget(self.job)
        self.down.setStretchFactor(0, 3)
        self.down.setStretchFactor(1, 2)
        self.down.setChildrenCollapsible(False)
        outer.addWidget(self.down, 1)

        row = QHBoxLayout()
        row.setSpacing(theme.px(6))
        self.state = Elided("", "small")
        row.addWidget(self.state, 1)
        self.where = label("", "hint")
        row.addWidget(self.where)
        row.addSpacing(theme.px(10))
        self.buttons: dict[str, QPushButton] = {}

        def offer(text: str, slot: Callable[[], object], icon: str, tip: str = "") -> None:
            b = button(text, slot, icon, tip=tip)
            row.addWidget(b)
            self.buttons[text] = b
        if self.kind.check:
            offer("Save and check", self.check, "shield-check", "Let the program read the file, and say what it understood")
        for text, name in self.kind.after:
            offer(text, partial(self._use_in_tools, name), "play" if text == "Run…" else "activity", commands.find(*name).title)
        if self.main is not None:
            if self.kind.name == "play":
                offer("Its blocks…", self._blocks, "workflow", "Open the file as blocks and wires")
            elif self.kind.name == "patch":
                offer("Its devices…", self._devices, "lightbulb", "Open the file on the Venue page: devices, addresses, DMX")
            elif self.kind.name == "platform":
                offer("Test it…", self._platform, "activity", "Open the file on the Platforms page: 3D view, single movements, a dry run")
            if self.kind.name in ("patch", "platform", "analysis"):
                offer("Use in the Editor", self.use, "check", "Save it, and make programmes with it")
        outer.addLayout(row)
        frame = QWidget()
        frame.setLayout(vbox(card, margins=(theme.px(14), 0, theme.px(14), theme.px(14))))
        whole.addWidget(frame, 1)
        for keys, slot in (("Ctrl+S", self.save), ("Ctrl+F", self._to_find), ("F3", self.find_next)):
            s = QShortcut(QKeySequence(keys), self)
            s.activated.connect(slot)

    # ------------------------------------------------------------------ what the Editor has open
    def _profile(self) -> str:
        """The Editor's platform as a file that stays where it is."""
        if self.main is None:
            return ""
        source = getattr(self.main.project.extraction.profile, "source", "")
        return str(platforms.own_copy(Path(source))) if source and Path(source).is_file() else ""

    def examples(self) -> tuple[tuple[str, str, Callable[[], str]], ...]:
        found = examples(self.kind.name, self._profile() if self.kind.name in ("live", "play") else "")
        if self.kind.name == "analysis" and self.main is not None:
            found = (("", "The Editor's present settings", self.present), *found)
        return found

    def present(self) -> str:
        """The analysis settings of the open programme."""
        self.main._apply_settings()
        return json.dumps(self.main.project.extraction.settings.to_dict(), indent=2) + "\n"

    def _fill_new(self, menu: QMenu) -> None:
        groups: dict[str, QMenu] = {}
        for group, title, text in self.examples():
            where = menu if not group else groups.get(group) or groups.setdefault(group, menu.addMenu(group))
            where.addAction(title).triggered.connect(lambda _=False, t=text: self.new(t()))

    def _fill_insert(self, menu: QMenu) -> None:
        profile = self._profile()
        if profile:
            menu.addAction(f"The Editor's platform  ({Path(profile).name})").triggered.connect(lambda: self.insert(profile))
        patch = self.main.project.patch_path if self.main is not None else ""
        if patch:
            menu.addAction(f"The venue patch in use  ({Path(patch).name})").triggered.connect(lambda: self.insert(str(patch)))
        groups: dict[str, QMenu] = {}
        for e in platforms.examples():
            sub = groups.get(e.group) or groups.setdefault(e.group, menu.addMenu(f"Platform example: {e.group}"))
            sub.addAction(f"{e.name}   ({e.board})").triggered.connect(lambda _=False, f=e.file: self.insert(str(platforms.own_copy(f))))
        menu.addSeparator()
        menu.addAction("Another file…").triggered.connect(self._insert_dialog)

    def _insert_dialog(self) -> None:
        path = open_file(self, "The file whose path to insert", str(self.folder()), "All files (*)")
        if path:
            self.insert(path)

    def insert(self, path: str) -> None:
        """A path as a text of the file; if the cursor stands in a text, that one is replaced."""
        cursor = self.edit.textCursor()
        line, column = cursor.block().text(), cursor.positionInBlock()
        for m in Colours.TEXT.finditer(line):
            if m.start() <= column <= m.end():
                start = cursor.block().position()
                cursor.setPosition(start + m.start())
                cursor.setPosition(start + m.end(), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(json.dumps(path, ensure_ascii=False))
        self.edit.setTextCursor(cursor)
        self.edit.setFocus()

    def _show_example(self, on: bool) -> None:
        if on:
            found = self.examples()
            self.example.setPlainText((found[-1] if self.kind.name != "platform" else found[0])[2]())
        self.example.setVisible(on)
        if on:
            self.across.setSizes([self.across.width() // 2] * 2)

    # ------------------------------------------------------------------ the file
    def folder(self) -> Path:
        if self.path:
            return Path(self.path).parent
        return platforms.own_folder() if self.kind.name == "platform" else default_folder().parent

    @property
    def dirty(self) -> bool:
        return self.edit.toPlainText() != self.saved

    def text(self) -> str:
        return self.edit.toPlainText()

    def begin(self) -> None:
        """An empty window starts with the first example."""
        if not self.path and not self.text().strip():
            self.new(self.examples()[0][2]())

    def new(self, text: str) -> bool:
        if not self._may_discard():
            return False
        self.path = ""
        self.edit.setPlainText(text)
        self.saved = self.text()
        self._title()
        return True

    def open_dialog(self) -> None:
        path = open_file(self, self.kind.title, str(self.folder()), f"{self.kind.files};;All files (*)")
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> bool:
        if not self._may_discard():
            return False
        if Path(path).parent == platforms.FOLDER:          # the program's own examples stay as they are: a copy is edited
            path = str(platforms.own_copy(Path(path)))
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            self.say(f"{Path(path).name}: {exc}", bad=True)
            return False
        self.path, self.saved = str(path), text
        self.edit.setPlainText(text)
        self.saved = self.text()                          # (line ends as the edit field gives them back)
        self._title()
        self._spelling()
        return True

    def save(self) -> bool:
        return self.save_to(self.path) if self.path else self.save_as()

    def save_as(self) -> bool:
        path = self.ask_save_name()
        return bool(path) and self.save_to(path)

    def save_to(self, path: str) -> bool:
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(self.text(), encoding="utf-8")
        except OSError as exc:
            self.say(f"Not saved: {exc}", bad=True)
            return False
        self.path, self.saved = str(path), self.text()
        self._title()
        self.say(f"Saved: {path}")
        if self.on_saved is not None:
            self.on_saved(self.path)
        return True

    def _ask_save_name(self) -> str:
        folder = self.folder()
        folder.mkdir(parents=True, exist_ok=True)
        name = Path(self.path).name if self.path else self.kind.file
        path = save_file(self, f"{self.kind.title}: save as", str(folder / name), f"{self.kind.files};;All files (*)")
        return path

    def _ask_discard(self) -> str:
        return Box.unsaved(self, Path(self.path).name if self.path else self.kind.file)

    def _may_discard(self) -> bool:
        if not self.dirty or not self.text().strip():
            return True
        answer = self.ask_discard()
        return self.save() if answer == "save" else answer == "discard"

    # ------------------------------------------------------------------ what is shown
    def say(self, text: str, bad: bool = False) -> None:
        self.state.setText(text)
        self.state.setObjectName("danger" if bad else "small")
        self.state.style().unpolish(self.state)
        self.state.style().polish(self.state)

    def _title(self) -> None:
        name = Path(self.path).name if self.path else f"new {self.kind.file}"
        self.setWindowTitle(f"{self.kind.title}: {name}{' •' if self.dirty else ''}")
        self.head.say(f"{name}{', not saved' if self.dirty or not self.path else ''}   ·   the settings as text; mistakes in the writing are shown at once")

    def _changed(self) -> None:
        self._title()
        self._look.start()

    def _spelling(self) -> None:
        text, line = mistake(self.text(), self.kind.files == JSON) if self.text().strip() else ("", 0)
        if text:
            self.say(f"Line {line}: {text}", bad=True)
        else:
            self.say(self.path or f"Not saved yet. Usual name: {self.kind.file}")

    def _where(self) -> None:
        cursor = self.edit.textCursor()
        self.where.setText(f"line {cursor.blockNumber() + 1}, column {cursor.positionInBlock() + 1}")

    def _to_find(self) -> None:
        self.words.setFocus()
        self.words.selectAll()

    def find_next(self) -> bool:
        """The next place with the words of the search field, in the file or else in the example."""
        word = self.words.text()
        if not word:
            return False
        for pane in (self.edit, self.example):
            if pane.isHidden() and pane is self.example:
                self.btn_example.setChecked(True)
            if pane.find(word):
                return True
            cursor = pane.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            pane.setTextCursor(cursor)
            if pane.find(word):
                return True
        self.say(f"“{word}” is in neither the file nor the example.", bad=True)
        return False

    # ------------------------------------------------------------------ what it is for
    def check(self) -> bool:
        if (self.dirty or not self.path) and not self.save():
            return False
        if self.job.running:
            return False
        command = commands.find(*self.kind.check)
        values = {self.kind.option: self.path}
        self.job.folder = str(self.folder())
        self.job.show()
        self.down.setSizes([self.down.height() * 3 // 5, self.down.height() * 2 // 5])
        self.job.run(command.argv(values), command.text(values))
        return True

    def _ready(self) -> bool:
        return self.save() if self.dirty or not self.path else True

    def _use_in_tools(self, name: tuple[str, ...]) -> None:
        if self._ready() and self.main is not None:
            self.main.show_function(*name, **{self.kind.option: self.path})

    def _blocks(self) -> None:
        if self._ready():
            window = self.main.show_interaction()
            self.main._guarded(lambda: window.open_path(self.path))

    def _devices(self) -> None:
        if self._ready():
            window = self.main.show_venue()
            self.main._guarded(lambda: window.open_path(self.path))

    def _platform(self) -> None:
        if self._ready():
            self.main.show_platforms().open_path(self.path)

    def use(self) -> bool:
        """The file into the Editor: a venue patch, a platform, the settings of the analysis."""
        if not self._ready():
            return False
        slot = {"patch": self.main.load_patch, "platform": self.main._load_profile, "analysis": self.main.load_analysis_settings}[self.kind.name]
        done = self.main._guarded(lambda: slot(self.path))
        if done:
            self.say(f"The Editor now uses {self.path}")
        return bool(done)

    def closeEvent(self, event: Any) -> None:
        if self._may_discard():
            self.job.stop()
            self.edit.setPlainText(self.saved)            # what was thrown away does not come back
            super().closeEvent(event)
        else:
            event.ignore()
