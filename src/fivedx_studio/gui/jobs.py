"""A function of ``5dx`` running beside the Editor: started as a process of its own, its output shown as it
comes, its keys as buttons, and Stop, which ends it the way Ctrl+C does in a terminal."""

from __future__ import annotations

import codecs
import json
import os
import re
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from .. import STATE_MARK, WINDOW_ENV, self_command
from . import icons, theme
from .files import save_file
from .widgets import BAD, BUSY, GOOD, OFF, WARN, Chip, icon_button

STOP_WAIT_MS = 12_000                   # a platform takes a few seconds to go to rest; then it is ended
MAX_LINES = 5000
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_URL = re.compile(r"https?://[^\s\"'<>()]+")
_BAD = re.compile(r"^\s*(error|usage)?.*\berror: |\b(FAIL|FAULT|ERROR|NOT READY|OUTSIDE)\b|^Traceback|\bdid not follow\b|^no reply|^link lost")
_WARN = re.compile(r"\b(WARN|warning|note|NOTE)\b:?")
_GOOD = re.compile(r"^\s*ok\b|\bOK\b|\bPASSED\b|\bREADY\b")


class Job(QObject):
    """One running function."""

    output = Signal(str)
    told = Signal(dict)                 # the state of a show, as data (fivedx_studio.tell_window)
    changed = Signal()                  # started, ended

    def __init__(self, args: list[str], secret: str | None = None, folder: str = "", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.args = args
        self.secret = secret            # a password for its standard input; such a function takes no keys
        self.code: int | None = None
        self.stopping = False
        self.failed_to_start = ""
        self._decode = codecs.getincrementaldecoder("utf-8")("replace")
        self._half = ""                 # the beginning of a state whose end has not come yet
        p = QProcess(self)
        self.process = p
        env = QProcessEnvironment.systemEnvironment()
        if secret is None:
            env.insert(WINDOW_ENV, "1")
        # it works in the user's folder: Python takes no modules from there, and finds this program although it is elsewhere
        env.insert("PYTHONSAFEPATH", "1")
        env.insert("PYTHONPATH", os.pathsep.join(x for x in (str(Path(__file__).resolve().parents[2]), env.value("PYTHONPATH")) if x))
        p.setProcessEnvironment(env)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        if folder:
            p.setWorkingDirectory(folder)
        p.readyRead.connect(self._read)
        p.started.connect(self.changed)
        p.finished.connect(self._finished)
        p.errorOccurred.connect(self._error)
        self._grace = QTimer(self)
        self._grace.setSingleShot(True)
        self._grace.setInterval(STOP_WAIT_MS)
        self._grace.timeout.connect(p.kill)

    @property
    def running(self) -> bool:
        return self.process.state() != QProcess.ProcessState.NotRunning

    def start(self) -> None:
        program, *rest = self_command()
        self.process.start(program, [*rest, *self.args])
        if self.secret is not None:
            self.process.write((self.secret + "\n").encode())
            self.process.closeWriteChannel()

    def key(self, char: str) -> None:
        if self.running and self.secret is None:
            self.process.write(char.encode())

    def stop(self) -> None:
        """Ask it to end; if it does not within some seconds, end it."""
        if not self.running or self.stopping:
            return
        self.stopping = True
        if self.secret is None:
            self.process.write(b"\x03")
        else:
            self.process.terminate()
        self._grace.start()
        self.changed.emit()

    def wait(self, ms: int = STOP_WAIT_MS) -> None:
        """For the end of the program: until it has ended, or been ended."""
        if self.running and not self.process.waitForFinished(ms):
            self.process.kill()
            self.process.waitForFinished(2000)

    def _read(self) -> None:
        text = self._half + self._decode.decode(bytes(self.process.readAll().data()))
        self._half = ""
        if STATE_MARK in text:
            first, *states = text.split(STATE_MARK)
            for n, part in enumerate(states):
                state, end, rest = part.partition("\n")
                if not end and n == len(states) - 1:
                    self._half = STATE_MARK + part
                    break
                try:
                    self.told.emit(json.loads(state))
                except ValueError:
                    pass
                first += rest
            text = first
        if text:
            self.output.emit(_ANSI.sub("", text))

    def _error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self.failed_to_start = self.process.errorString()
            self.changed.emit()

    def _finished(self, code: int, _status: QProcess.ExitStatus) -> None:
        self._grace.stop()
        self._read()
        self.code = code
        self.changed.emit()


class Console(QPlainTextEdit):
    """The output of a function: good and bad news in colour. A line that is written over again and again
    (a status line) is not collected here; ``now`` tells what it says."""

    now = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setReadOnly(True)
        self.setMaximumBlockCount(MAX_LINES)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setObjectName("code")
        self._rest = ""

    def add(self, text: str) -> None:
        *lines, rest = (self._rest + text).replace("\r\n", "\n").split("\n")
        for line in lines:
            self.line(line.rsplit("\r", 1)[-1])
        over = "\r" in rest.rstrip("\r")                 # (a lone one at the end may be half of a line's end)
        self._rest = ("\r" + rest.rstrip("\r").rsplit("\r", 1)[-1] + ("\r" if rest.endswith("\r") else "")) if over else rest[-4000:]
        self.now.emit(self._rest.strip("\r\n") if over or lines else "")

    def finish(self) -> None:
        if self._rest.strip():
            self.line(self._rest.strip("\r"))
        self._rest = ""
        self.now.emit("")

    def line(self, text: str, kind: str = "") -> None:
        if not kind:
            kind = "bad" if _BAD.search(text) else "warn" if _WARN.search(text) else "good" if _GOOD.search(text) else ""
        bar = self.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 4
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.document().isEmpty():
            cursor.insertBlock()
        ink = QTextCharFormat()
        ink.setForeground(QColor({"bad": theme.DANGER, "warn": theme.ATTENTION, "good": theme.SUCCESS, "mine": theme.FG_SUBTLE}.get(kind, theme.FG)))
        cursor.insertText(text, ink)
        if follow:
            bar.setValue(bar.maximum())


class JobView(QWidget):
    """A running (or ended) function: what it says, its keys, the pages it opened, Stop and Run again."""

    ended = Signal(int)
    state_changed = Signal()
    told = Signal(dict)

    def __init__(self, title: str, keys: tuple[tuple[str, str], ...] = (), folder: str = "") -> None:
        super().__init__()
        self.title = title
        self.keys = keys
        self.folder = folder
        self.job: Job | None = None
        self.command: Any = None                        # the function (commands.Command), where one is known
        self.args: list[str] = []
        self.secret: str | None = None
        self.shown = ""                                 # the command line as text
        self.on_end: Callable[[int], None] | None = None
        self._links: dict[str, QPushButton] = {}         # pages it opened, files it wrote
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, theme.px(8), 0, 0)
        outer.setSpacing(theme.px(8))
        row = QHBoxLayout()
        row.setSpacing(theme.px(6))
        self.state = Chip("", OFF)
        row.addWidget(self.state)
        self.links = QHBoxLayout()
        self.links.setSpacing(theme.px(6))
        row.addLayout(self.links)
        row.addStretch(1)
        self.btn_stop = QPushButton("Stop", self)
        self.btn_stop.setObjectName("danger")
        icons.put(self.btn_stop, "square")
        self.btn_stop.clicked.connect(self.stop)
        self.btn_again = QPushButton("Run again", self)
        icons.put(self.btn_again, "repeat-2")
        self.btn_again.clicked.connect(self.again)
        self.btn_save = icon_button("download", self.save_dialog, "Save the text…", size=16)
        for b in (self.btn_stop, self.btn_again, self.btn_save):
            row.addWidget(b)
        outer.addLayout(row)
        self.key_row = QHBoxLayout()
        self.key_row.setSpacing(theme.px(6))
        self.key_buttons: list[QPushButton] = []
        for char, text in keys:
            b = QPushButton(text, self)
            b.setToolTip(f"The key {'Space' if char == ' ' else char!r} in a terminal")
            b.clicked.connect(lambda _=False, c=char: self.press(c))
            self.key_row.addWidget(b)
            self.key_buttons.append(b)
        self.key_row.addStretch(1)
        outer.addLayout(self.key_row)
        self.console = Console()
        outer.addWidget(self.console, 1)
        self.now = QLabel("", self)                      # what a status line says at this moment
        self.now.setObjectName("note")
        self.now.setWordWrap(True)
        self.now.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.now.hide()
        self.console.now.connect(self._say_now)
        outer.addWidget(self.now)
        self._refresh()

    @property
    def running(self) -> bool:
        return self.job is not None and self.job.running

    def run(self, args: list[str], shown: str = "", secret: str | None = None) -> None:
        if self.running:
            return
        self.args, self.secret, self.shown = args, secret, shown
        for b in self._links.values():
            b.deleteLater()
        self._links.clear()
        self.console.line(f"$ {shown or ' '.join(['5dx', *args])}", "mine")
        self.job = Job(args, secret, self.folder, self)
        self.job.output.connect(self._output)
        self.job.told.connect(self.told)
        self.job.changed.connect(self._changed)
        self.job.start()
        self._refresh()

    def again(self) -> None:
        self.run(self.args, self.shown, self.secret)

    def stop(self) -> None:
        if self.job is not None:
            self.job.stop()

    def press(self, char: str) -> None:
        if self.job is not None:
            self.job.key(char)

    def _say_now(self, text: str) -> None:
        text = re.sub(r"\s+", " ", text).strip()
        self.now.setText(text)
        self.now.setVisible(bool(text))

    def _output(self, text: str) -> None:
        self.console.add(text)
        for line in text.splitlines():
            for url in _URL.findall(line):
                url = url.rstrip(".,;")
                if url in self._links or len(self._links) >= 5:
                    continue
                word = line.strip().split()[0].strip(":").lower() if not line.strip().startswith("http") else "page"
                self.offer(f"Open {word if word.isalpha() else 'page'}", partial(QDesktopServices.openUrl, QUrl(url)), url)

    def offer(self, text: str, slot: Callable[[], object], tip: str) -> None:
        """A button for something the function has opened or made."""
        old = self._links.pop(f"{text} {tip}" if not tip.startswith("http") else tip, None)
        if old is not None:
            old.deleteLater()
        b = QPushButton(text, self)
        b.setToolTip(tip)
        b.clicked.connect(lambda _=False: slot())
        self.links.addWidget(b)
        self._links[tip if tip.startswith("http") else f"{text} {tip}"] = b

    def _changed(self) -> None:
        job = self.job
        if job is not None and not job.running:
            self.console.finish()
            if job.failed_to_start:
                self.console.line(f"It could not be started: {job.failed_to_start}", "bad")
            elif job.code is not None:
                self.console.line("- stopped -" if job.stopping else "- done -" if job.code == 0 else f"- ended with code {job.code} -",
                                  "mine" if job.stopping or job.code == 0 else "bad")
        self._refresh()
        if job is not None and not job.running and (job.code is not None or job.failed_to_start):
            code = job.code if job.code is not None else 127
            if self.on_end is not None:
                self.on_end(code)
            self.ended.emit(code)

    def _refresh(self) -> None:
        job, on = self.job, self.running
        text, state = "", OFF
        if job is not None:
            if on:
                text, state = ("stopping …", WARN) if job.stopping else ("running", BUSY)
            elif job.stopping:
                text = "stopped"
            elif job.code == 0:
                text, state = "done", GOOD
            else:
                text, state = "ended with an error", BAD
        self.state.set(text, state)
        self.state.setVisible(bool(text))
        for b in self.key_buttons:
            b.setVisible(on)
        self.btn_stop.setVisible(on)
        self.btn_stop.setEnabled(job is not None and not job.stopping)
        self.btn_again.setVisible(job is not None and not on)
        self.btn_save.setVisible(job is not None)
        self.state_changed.emit()

    def save_dialog(self) -> None:
        path = save_file(self, "Save the text", "output.txt", "Text file (*.txt);;All files (*)")
        if path:
            self.save(path)

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.console.toPlainText() + "\n")

    def text(self) -> str:
        return self.console.toPlainText()
