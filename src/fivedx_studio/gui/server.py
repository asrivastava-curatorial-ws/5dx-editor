"""The Theatre page: the theatre on this computer - videos by code, the devices, the venue's effects, the show.

The Control Server and this computer's motion controller - which drives the platforms and the effects -
run as processes of their own (``fivedx_studio.theatre``): closing the Editor never stops a show. This
page starts and stops them, and talks to the server over its API in a background thread.
"""

from __future__ import annotations

import contextlib
import re
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QDesktopServices, QGuiApplication, QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fivedx_motion.transport import (
    BOARDS,
    DEFAULT_BOARD,
    SerialPort,
    TransportError,
    list_serial_ports,
    serial_address,
    split_serial_address,
)

from .. import platforms
from ..theatre import (
    MOST_EARLIER_S,
    PROJECTIONS,
    STEREO,
    Client,
    Platform,
    Theatre,
    TheatreError,
    effects_errors,
    effects_reports,
    effects_state,
    lan_address,
    motion_summary,
)
from . import theme
from .boxes import Box
from .files import choose_folder, open_file
from .tools import MenuButton
from .widgets import (
    GOOD,
    OFF,
    WARN,
    Card,
    Chip,
    Elided,
    Header,
    Switch,
    Table,
    button,
    counted,
    hrow,
    label,
    ok_cancel,
    signed,
    vbox,
)

PATCH_FILTER = "Venue patch (*.toml)"

VIDEO_COLUMNS = ("Code", "Title", "Length", "Picture", "State")
DEVICE_COLUMNS = ("Device", "Connection", "State", "Video", "Drift", "Says")
PLATFORM_COLUMNS = ("Name", "Profile", "Board")


def board_text(platform: Platform) -> str:
    """Where a platform's board is, for the list of platforms."""
    if platform.driver == "simulation":
        return "simulated"
    if not platform.address:
        return "the profile's address"
    usb = split_serial_address(platform.address)
    return platform.address if usb is None else f"{BOARDS[usb[1]].title} on {usb[0]}"


def clock(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    seconds = max(0.0, float(seconds))
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def video_state(programme: dict[str, Any]) -> str:
    if programme.get("published"):
        return "ready"
    failed = [c["check"] for c in programme.get("validation", {}).get("report", []) if c.get("status") == "fail"]
    return "not ready: " + ", ".join(failed) if failed else "not ready"


def show_line(state: dict[str, Any] | None, programmes: list[dict[str, Any]]) -> tuple[str, float]:
    """What the show is doing, in a line, and how far the video is (0..1)."""
    if not state:
        return "", 0.0
    tl = state.get("timeline", {})
    what = str(tl.get("state", ""))
    code = tl.get("programme_id")
    if code is None:
        return (state.get("phase_detail") or what.capitalize() or "Stopped"), 0.0
    duration = next((p.get("duration_s") for p in programmes if p.get("programme_id") == code), None) or tl.get("duration_s")
    position = state.get("position_s")
    name = f"video {code}  {state.get('programme_name') or ''}"
    ahead = float(tl.get("start_at") or 0.0) - float(state.get("server_time") or 0.0)
    if what == "PLAYING" and ahead > 0.05:           # the start is set a few seconds ahead: every device starts then
        return f"Starting in {ahead:.1f} s  ·  {name}", 0.0
    text = f"{what.capitalize()}  ·  {name}  ·  {clock(position)}"
    if duration:
        text += f" of {clock(duration)}"
    if state.get("black_screen"):
        text += "  ·  black screens"
    if state.get("phase_detail"):
        text += f"  ·  {state['phase_detail']}"
    done = min(1.0, float(position or 0.0) / float(duration)) if duration else 0.0
    return text, done


def command_outcome(last: dict[str, Any]) -> tuple[str, bool]:
    """What the status line says of the server's last command, and whether that is bad news."""
    action = str(last.get("action", "")).replace("_", " ").capitalize()
    detail = str(last.get("detail", ""))
    bad = last.get("result") != "ok"
    started = re.fullmatch(r"started at master [-\d.]+; ready (\d+)/(\d+)(?:; late/failed: (.*))?", detail)
    if started and not bad:
        ready, total, late = started.groups()
        code = last.get("programme_id")
        if int(total) == 0:
            return f"Play {code}: no device is connected - only the server's clock runs", True
        text = f"Play {code}: {ready} of {counted(int(total), 'connected device')} ready"
        if late:
            return f"{text} - late or failed: {late}", True
        return text, False
    return f"{action}: {detail}", bad


class Poller(QObject):
    """Asks the Control Server how things are, in a thread; runs the window's commands in threads too."""

    news = Signal(dict)
    done = Signal(str, bool, str)          # what, whether it worked, what to say
    progress = Signal(str)

    def __init__(self, theatre: Theatre) -> None:
        super().__init__()
        self.theatre = theatre
        self.lock = threading.RLock()       # the theatre's files and processes: one thread at a time
        self._stop = threading.Event()      # of the thread that asks now: each one has its own
        self._stop.set()
        self._thread: threading.Thread | None = None
        self._client: Client | None = None
        self._key: tuple[str, str] = ("", "")
        self.refresh_videos = threading.Event()
        self.last: dict[str, Any] = {}

    def client(self) -> Client:
        with self.lock:
            key = (self.theatre.base_url, self.theatre.settings.admin_password)
            if self._client is None or key != self._key:
                self._client, self._key = self.theatre.client(), key
            return self._client

    def start(self) -> None:
        if self._stop.is_set():
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._poll, args=(self._stop,), name="control-server-poll", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(2.5)

    def _emit(self, signal: Any, *args: Any) -> bool:
        try:
            signal.emit(*args)
        except RuntimeError:                # the window has gone
            return False
        return True

    def _poll(self, stop: threading.Event) -> None:
        videos_at = 0.0
        videos: list[dict[str, Any]] = []
        while not stop.is_set():
            news: dict[str, Any] = {"up": False, "controller": False, "videos": videos}
            try:
                with self.lock:
                    news["controller"] = self.theatre.pid("controller") is not None
                    news["effects_off"] = self.theatre.effects_off()
                client = self.client()
                news["up"] = client.up(timeout=1.5)
                if news["up"]:
                    news["state"] = client.state()
                    news["devices"] = client.devices()
                    news["joining"] = client.joining()
                    if self.refresh_videos.is_set() or time.monotonic() - videos_at > 3.0:
                        self.refresh_videos.clear()
                        videos = client.programmes()
                        videos_at = time.monotonic()
                    news["videos"] = videos
                else:
                    videos, videos_at = [], 0.0
                    news["videos"] = videos
            except TheatreError as exc:
                news["error"] = str(exc)
            if stop.is_set():
                return
            self.last = news
            if not self._emit(self.news, news):
                return
            stop.wait(0.7)

    def run(self, what: str, job: Callable[[], Any]) -> None:
        """A command in a thread of its own; ``done`` tells the window how it went."""
        def go() -> None:
            try:
                message = job()
            except (TheatreError, OSError, ValueError, KeyError) as exc:
                self._emit(self.done, what, False, str(exc))
                return
            self.refresh_videos.set()
            self._emit(self.done, what, True, str(message or ""))
        threading.Thread(target=go, name=f"control-server-{what}", daemon=True).start()


def _fill(table: QTableWidget, rows: list[list[str]], colours: Sequence[str | None] | None = None,
          colour_column: int = -1) -> None:
    """Put rows into a table, changing only what differs (so the chosen row and the scroll position stay)."""
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            item = table.item(r, c)
            if item is None:
                item = QTableWidgetItem(text)
                table.setItem(r, c, item)
            elif item.text() != text:
                item.setText(text)
            if item.toolTip() != text:
                item.setToolTip(text)                # a long path or message can be read whole
            if colours is not None and c == colour_column:
                item.setForeground(theme.colour(colours[r] or theme.FG))


class JoiningCard(Card):
    """5Dx Players that ask to be let in: what they are, the code they show, and yes or no. Only there while one waits."""

    def __init__(self, let_in: Callable[[str, str, str], None], refuse: Callable[[str, str], None]) -> None:
        super().__init__("A player wants to join", "Let it in if it shows the same code. It then gets its videos and plays with the others.")
        self._let_in, self._refuse = let_in, refuse
        self.setObjectName("invite")
        self.rows = QVBoxLayout()
        self.rows.setSpacing(theme.px(8))
        self.body.addLayout(self.rows)
        self.names: dict[str, QComboBox] = {}
        self.setVisible(False)

    def show_players(self, joining: dict[str, Any]) -> None:
        waiting = list(joining.get("waiting") or [])
        if [str(p["id"]) for p in waiting] == list(self.names):
            return                                   # the same ones: what is being typed stays
        while (item := self.rows.takeAt(0)) is not None:
            if (row := item.widget()) is not None:
                row.deleteLater()
        self.names.clear()
        suggested = str(joining.get("suggested") or "VR-01")
        prefix, number = suggested.rstrip("0123456789"), int(re.sub(r"\D", "", suggested[len(suggested.rstrip("0123456789")):]) or 1)
        for n, player in enumerate(waiting):
            self.rows.addWidget(self._row(player, f"{prefix}{number + n:02d}"))
        self.title.setText("A player wants to join" if len(waiting) < 2 else f"{len(waiting)} players want to join")
        self.setVisible(bool(waiting))

    def _row(self, player: dict[str, Any], suggested: str) -> QWidget:
        key, device = str(player["id"]), str(player.get("device") or "A player")
        code = label(" ".join(str(player["code"])), "digits")
        code.setToolTip("The player shows these four digits")
        name = QComboBox()
        name.setEditable(True)
        name.addItems([f"VR-{n:02d}" for n in range(1, 21)])
        name.setCurrentText(suggested)
        name.setAccessibleName("Name of the player")
        name.setToolTip("Its name in this theatre. A name that is in use goes over to this player.")
        name.setFixedWidth(theme.px(120))
        self.names[key] = name
        yes = button("Let it in", lambda: self._let_in(key, device, name.currentText().strip()), "check", "primary")
        no = button("Refuse", lambda: self._refuse(key, device), "x", "plain")
        row = QWidget()
        row.setLayout(hrow(code, 6, label(device), label(str(player.get("address", "")), "small"), None, label("as", "small"), name, no, yes))
        return row


class EffectsCard(Card):
    """The venue's fans, fog, light and shakers in this theatre: whose they are, how they stand, off and on again."""

    NONE = "No effects"
    ABOUT = "Choose the venue's patch: its fans, fog, light and shakers then run with every film."

    def __init__(self, menu: Callable[[QMenu], None], switch: Callable[[bool], None]) -> None:
        self.btn_choose = MenuButton("Choose…", menu, "The venue's patch: which device hangs where")
        super().__init__("Effects", "", self.btn_choose)
        self.what = Elided(self.NONE)
        self.state = label(self.ABOUT, "small", wrap=True)
        self.state.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.state.setMinimumHeight(self.state.fontMetrics().lineSpacing() * 2)          # what is below stays where it is
        self.btn_off = button("Effects off", None, "lightbulb-off", tip="Fans, fog, light and shakers off at once, also during a show. Film and platforms go on.", checkable=True)
        self.btn_off.clicked.connect(lambda on: switch(not on))
        self.btn_off.setMinimumHeight(theme.px(38))
        row = hrow(vbox(self.what, self.state, None, spacing=4), 6, vbox(self.btn_off, None))
        row.setStretch(0, 1)
        self.body.addLayout(row, 1)

    def show_state(self, patch: str, words: str, state: str, text: str, off: bool, can_switch: bool) -> None:
        self.what.setText(f"{patch}  ·  {words}" if patch and words else patch or self.NONE)
        self.state.setText(text if patch else self.ABOUT)
        self.state.setObjectName({"bad": "danger", "warn": "warning"}.get(state, "small") if patch else "small")
        self.state.style().unpolish(self.state)
        self.state.style().polish(self.state)
        self.btn_off.setVisible(bool(patch))
        self.btn_off.setEnabled(can_switch)
        if self.btn_off.isChecked() != off:
            self.btn_off.setChecked(off)


class AddVideoDialog(QDialog):
    """A video and its .motion file; the code is the one the .motion file was exported with."""

    def __init__(self, parent: QWidget | None, video: str = "", motion: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Add a video")
        self.setMinimumWidth(theme.px(620))
        form = QFormLayout(self)
        self.video = QLineEdit(video)
        self.motion = QLineEdit(motion)
        for edit, title, pattern in ((self.video, "The video", "Video (*.mp4 *.ogv);;All files (*)"),
                                     (self.motion, "Its .motion file", "Motion (*.motion)")):
            row = QHBoxLayout()
            row.addWidget(edit, 1)
            choose = QPushButton("Choose…")
            choose.clicked.connect(lambda _=False, e=edit, t=title, p=pattern: self._choose(e, t, p))
            row.addWidget(choose)
            form.addRow(title, row)
        self.code = QLabel("-")
        self.code.setObjectName("heading")
        form.addRow("Code", self.code)
        self.title = QLineEdit()
        self.title.setPlaceholderText("the video's file name")
        form.addRow("Title", self.title)
        self.projection = QComboBox()
        self.projection.addItems(PROJECTIONS)
        self.stereo = QComboBox()
        self.stereo.addItems(STEREO)
        picture = QHBoxLayout()
        picture.addWidget(self.projection)
        picture.addWidget(self.stereo)
        picture.addStretch(1)
        form.addRow("Picture", picture)
        self.loop = Switch("Play it again and again until Stop")
        self.loop.setChecked(True)
        form.addRow("", self.loop)
        self.note = QLabel("The code is the programme number the .motion file was exported with (Video ▸ Details). "
                           "The headsets and the platforms fetch the files by themselves.")
        self.note.setObjectName("small")
        self.note.setWordWrap(True)
        form.addRow(self.note)
        form.addRow(ok_cancel(self, "Add"))
        self.motion.textChanged.connect(self._read_motion)
        self._read_motion()

    def _choose(self, edit: QLineEdit, title: str, pattern: str) -> None:
        start = edit.text() or self.video.text() or self.motion.text()
        path = open_file(self, title, start, pattern)
        if path:
            edit.setText(path)
            if edit is self.video and not self.motion.text() and Path(path).with_suffix(".motion").is_file():
                self.motion.setText(str(Path(path).with_suffix(".motion")))

    def _read_motion(self) -> None:
        path = self.motion.text().strip()
        if not path or not Path(path).is_file():
            self.code.setText("-")
            return
        try:
            info = motion_summary(path)
        except TheatreError as exc:
            self.code.setText(str(exc))
            return
        self.code.setText(f"{info['code']}   ({clock(info['duration_s'])}" + (", with effects)" if info["effects"] else ")"))
        if info["projection"]:
            self.projection.setCurrentText(info["projection"])
        if info["stereo"]:
            self.stereo.setCurrentText(info["stereo"])


class PlatformDialog(QDialog):
    """A motion platform this computer drives: its name on the server, its profile, where its board is."""

    HOW = ("As the profile says", "On a USB cable", "At another address (network)")
    NOTES = (
        "The board is where the profile's [platform] address says. The name is the one the Control Server shows.",
        "An Arduino (UNO, Nano, Mega 2560, Leonardo, Micro) runs the firmware's -servo environment for its board, "
        "and is given 2 s to start each time its port is opened.",
        "A board on the network: udp://192.168.10.101:47000. A serial port with a speed of its own: "
        "serial:///dev/ttyUSB0?baud=460800.",
    )

    def __init__(self, parent: QWidget | None, platform: Platform | None, suggested: str) -> None:
        super().__init__(parent)
        self.setWindowTitle("Motion platform")
        self.setMinimumWidth(theme.px(640))
        form = QFormLayout(self)
        self.name = QLineEdit(platform.id if platform else suggested)
        form.addRow("Name", self.name)
        self.profile = QLineEdit(platform.profile if platform else "")
        row = QHBoxLayout()
        row.addWidget(self.profile, 1)
        choose = QPushButton("Choose…")
        choose.clicked.connect(self._choose)
        row.addWidget(choose)
        self.btn_examples = MenuButton("Examples", self._fill_examples, "A ready-made platform; it is copied to your own folder (5Dx/platforms), to be changed there")
        row.addWidget(self.btn_examples)
        form.addRow("Profile", row)
        self.how = QComboBox()                   # where the board is: one of HOW
        self.how.addItems(self.HOW)
        form.addRow("Board", self.how)
        self.usb_port = QComboBox()              # its text: a port's label, or a port typed in
        self.usb_port.setEditable(True)
        self.usb_port.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.usb_port.setMinimumWidth(theme.px(300))
        self.usb_board = QComboBox()
        for board in BOARDS.values():
            self.usb_board.addItem(board.title, board.name)
            self.usb_board.setItemData(self.usb_board.count() - 1, board.models or board.title, Qt.ItemDataRole.ToolTipRole)
        self.usb_board.setToolTip("The kind of board on that port")
        again = QPushButton("Look again")
        again.setToolTip("List the USB ports anew - after plugging the board in")
        again.clicked.connect(lambda: self._list_ports(self._port()))
        self._usb = QWidget()
        row = QHBoxLayout(self._usb)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.usb_port, 1)
        row.addWidget(self.usb_board)
        row.addWidget(again)
        form.addRow("Port", self._usb)
        self.address = QLineEdit()
        self.address.setPlaceholderText("udp://192.168.10.101:47000")
        form.addRow("Address", self.address)
        self.simulate = Switch("No board: simulated actuators (to try things out)")
        self.simulate.setChecked(bool(platform and platform.driver == "simulation"))
        form.addRow("", self.simulate)
        self.note = QLabel()
        self.note.setObjectName("small")
        self.note.setWordWrap(True)
        self.note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.note.setMinimumHeight(self.note.fontMetrics().lineSpacing() * 3)      # room for the longest note
        form.addRow(self.note)
        form.addRow(ok_cancel(self))
        self._form = form
        self._ports: list[SerialPort] = []
        self._board_chosen = False               # by hand: a port's guess no longer changes it
        usb = split_serial_address(platform.address) if platform and platform.address else None
        if usb is not None:
            self.how.setCurrentIndex(1)
            self.usb_board.setCurrentIndex(max(0, self.usb_board.findData(usb[1])))
            self._board_chosen = True
        elif platform and platform.address:
            self.how.setCurrentIndex(2)
            self.address.setText(platform.address)
        self._list_ports(usb[0] if usb else "")
        self.usb_board.activated.connect(self._board_by_hand)
        self.usb_port.currentIndexChanged.connect(self._port_chosen)
        self.how.currentIndexChanged.connect(self._show_how)
        self._show_how()

    def _list_ports(self, keep: str = "") -> None:
        """Fill the list of USB ports; ``keep`` (a port's name) stays chosen, listed or not."""
        try:
            self._ports = list_serial_ports()
        except TransportError:
            self._ports = []                     # no pyserial: the port can still be typed
        self.usb_port.blockSignals(True)
        self.usb_port.clear()
        for port in self._ports:
            self.usb_port.addItem(port.label(), port.device)
        index = self.usb_port.findData(keep) if keep else (0 if self._ports else -1)
        self.usb_port.setCurrentIndex(index)
        if index < 0:
            self.usb_port.setEditText(keep)
        edit = self.usb_port.lineEdit()
        if edit is not None:
            edit.setPlaceholderText("/dev/ttyACM0 or COM3" if self._ports else
                                    "no USB port found - plug the board in, or type its port")
        self.usb_port.blockSignals(False)
        self._port_chosen()

    def _port(self) -> str:
        """The chosen port's name: the one of the list entry shown, or what was typed."""
        text = self.usb_port.currentText().strip()
        for port in self._ports:
            if text == port.label():
                return port.device
        return text.split("  -  ")[0].strip()          # a list entry that was typed over: its port's name

    def _board_by_hand(self, _index: int = 0) -> None:
        self._board_chosen = True

    def _port_chosen(self, _index: int = 0) -> None:
        """A port whose USB maker tells the kind of board sets the kind - until it was chosen by hand."""
        guess = next((p.board for p in self._ports if p.device == self._port()), "")
        if guess and not self._board_chosen:
            self.usb_board.setCurrentIndex(max(0, self.usb_board.findData(guess)))

    def _show_how(self, _index: int = 0) -> None:
        how = self.how.currentIndex()
        self._form.setRowVisible(self._usb, how == 1)
        self._form.setRowVisible(self.address, how == 2)
        self.note.setText(self.NOTES[how])
        self.note.setStyleSheet("")

    def board_address(self) -> str:
        """The address the choices make ("": the profile's). Raises ``TransportError`` if a USB port is missing."""
        how = self.how.currentIndex()
        if how == 1:
            return serial_address(self._port(), str(self.usb_board.currentData() or DEFAULT_BOARD))
        return self.address.text().strip() if how == 2 else ""

    def accept(self) -> None:
        try:
            self.board_address()
        except TransportError:
            self.note.setText("Choose the board's USB port, or type it (/dev/ttyACM0, COM3).")
            self.note.setStyleSheet(f"color: {theme.DANGER};")
            return
        super().accept()

    def _choose(self) -> None:
        path = open_file(self, "Platform profile", self.profile.text() or str(platforms.own_folder()), "Platform profile (*.toml)")
        if path:
            self.profile.setText(path)

    def _fill_examples(self, menu: QMenu) -> None:
        groups: dict[str, QMenu] = {}
        for e in (*platforms.own_profiles(), *platforms.examples()):
            sub = groups.get(e.group) or groups.setdefault(e.group, menu.addMenu(e.group))
            sub.addAction(f"{e.name}   ({e.board})").triggered.connect(lambda _=False, f=e.file: self.profile.setText(str(platforms.own_copy(f))))

    def platform(self) -> Platform:
        return Platform(self.name.text().strip(), self.profile.text().strip(), self.board_address(),
                        "simulation" if self.simulate.isChecked() else "")


class ServerWindow(QWidget):
    """Start and stop the theatre on this computer; its videos by code, its devices, the show."""

    def __init__(self, main: Any = None, folder: str | Path | None = None) -> None:
        super().__init__(None)
        self.main = main
        self.problem = ""
        try:
            self.theatre = Theatre(folder)
        except TheatreError as exc:              # a theatre.toml that cannot be read: start from defaults, and say so
            self.problem = f"{exc} - starting with new settings (the file is kept as theatre.toml.unreadable)"
            self.theatre = Theatre(folder, load=False)
        self.poller = Poller(self.theatre)
        self.news: dict[str, Any] = {}
        self.busy: set[str] = set()
        self._shown_command: tuple[str, str] | None = None    # the server's last command the status line has told of
        self._patch_words = ("", False)      # the venue's patch in a few words, and whether it can be used
        self._effects_errors = 0             # frames that could not be sent, when last looked at
        self.ask: Callable[..., bool] = lambda *what: Box.ask(self, *what)
        self.setObjectName("window")
        self.setWindowTitle("Theatre")
        self._build()
        theme.adopt(self)
        self.resize(1280, 780)
        self.poller.news.connect(self._news)
        self.poller.done.connect(self._done)
        self.poller.progress.connect(self.say)
        self._settings_to_widgets()
        self._refresh()
        if self.problem:
            self.say(self.problem, bad=True)

    # ------------------------------------------------------------------ building the window
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.head = Header("Theatre")
        self.lbl_address = self.head.subtitle
        self.lbl_server = Chip("", OFF, "The Control Server: videos, devices, the show")
        self.lbl_controller = Chip("", OFF, "This computer's motion controller: the platforms below")
        self.lbl_effects = Chip("", OFF, "The venue's fans, fog, light and shakers")
        self.btn_web = button("Web page", self.open_web_page, "globe", tip="The Control Server's own page in the browser: users, the log of commands, every detail")
        self.btn_more = MenuButton("More", self._fill_more, "Accounts, keys for devices, backup, logs")
        self.btn_more.setVisible(self.main is not None)
        self.btn_stop = button("Switch off", self.stop_theatre, "power", "danger", "Stop the Control Server and the motion controller: every headset, platform and effect stops")
        self.btn_start = button("Start the theatre", self.start_theatre, "play", "primary",
                                "Start the Control Server and this computer's motion controller: platforms and effects.\nThey keep running when the Editor is closed.")
        self.head.add(self.lbl_server, self.lbl_controller, self.lbl_effects, self.btn_web, self.btn_more, self.btn_stop, self.btn_start)
        outer.addWidget(self.head)

        body = QWidget()
        inner = QVBoxLayout(body)
        m = theme.px(14)
        inner.setContentsMargins(m, 0, m, theme.px(10))
        inner.setSpacing(theme.px(10))
        self.joining = JoiningCard(self.let_in, self.refuse_player)
        inner.addWidget(self.joining)
        inner.addWidget(self._show_card())
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._left())
        split.addWidget(self._right())
        split.setSizes([theme.px(620), theme.px(640)])
        split.setChildrenCollapsible(False)
        inner.addWidget(split, 1)
        self.status = label("", "muted", wrap=True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        inner.addWidget(self.status)
        outer.addWidget(body, 1)

    def _show_card(self) -> QWidget:
        """What is playing, and the keys of the show: as large as what one presses in the dark has to be."""
        card = Card(spacing=10)
        self.lbl_show = label("", "title", wrap=True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        card.add(self.lbl_show, self.bar)
        self.code = QComboBox()
        self.code.setMinimumWidth(theme.px(220))
        self.code.setAccessibleName("Code of the video")
        self.code.setToolTip("The video to play, by its code")
        self.code.setPlaceholderText("No video yet")
        self.btn_play = button("Play", self.play, "play", "primary", "Send this code to every headset and platform: they start together, on the server's clock")
        self.btn_play.setMinimumWidth(theme.px(110))
        row = QHBoxLayout()
        row.setSpacing(theme.px(8))
        row.addWidget(self.code)
        row.addWidget(self.btn_play)
        row.addSpacing(theme.px(8))
        self.transport: dict[str, QPushButton] = {}
        for text, action, icon, tip in (("Pause", "pause", "pause", "Hold the video and the platforms where they are"),
                                        ("Resume", "resume", "circle-play", "Go on"),
                                        ("Stop", "stop", "square", "End the show: the platforms go to neutral"),
                                        ("Sync all", "sync", "refresh-cw", "Bring every device back onto the clock (a headset that joined late)")):
            b = button(text, lambda a=action: self.command(a), icon, tip=tip)
            self.transport[action] = b
            row.addWidget(b)
        row.addStretch(1)
        self.btn_black = button("Black screens", None, "eye-off", tip="Every headset shows black (somebody has to take a headset off); the show goes on underneath", checkable=True)
        self.btn_black.clicked.connect(lambda on: self.command("black_screen", enabled=bool(on)))
        row.addWidget(self.btn_black)
        for w in (self.code, self.btn_play, *self.transport.values(), self.btn_black):
            w.setMinimumHeight(theme.px(38))
        card.body.addLayout(row)
        return card

    def _left(self) -> QWidget:
        column = QSplitter(Qt.Orientation.Vertical)
        column.setChildrenCollapsible(False)
        column.addWidget(self._videos_card())
        self.effects = EffectsCard(self._fill_patches, self.switch_effects)
        column.addWidget(self.effects)
        column.setSizes([theme.px(330), theme.px(210)])
        return column

    def _videos_card(self) -> QWidget:
        self.btn_add = button("Add a video…", self.add_video_dialog, "plus", tip="A video and the .motion file exported for it; its code comes from the .motion file")
        self.btn_remove = button("Remove", self.remove_video, "trash-2", "plain")
        card = Card("Videos by code", "", self.btn_remove, self.btn_add)
        self.videos = Table(VIDEO_COLUMNS, 1, choose=True, empty="Start the theatre, then add a video with the .motion file made for it.")
        card.body.addWidget(self.videos, 1)
        card.setMinimumWidth(theme.px(380))
        return card

    def _right(self) -> QWidget:
        column = QSplitter(Qt.Orientation.Vertical)
        column.setChildrenCollapsible(False)
        self.btn_players = button("Setup files for the players…", self.player_files_dialog, "file-cog", "plain",
                                  "Writes a config.json for each VR player (VR-01 ..): its name, this server's address, its key")
        card = Card("Devices", "", self.btn_players)
        self.devices = Table(DEVICE_COLUMNS, 5, empty="Headsets and platforms appear here when the theatre runs.")
        card.body.addWidget(self.devices, 1)
        self.players = QSpinBox()
        self.players.setRange(1, 99)
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        for box, name, tip in ((self.players, "VR players", "How many VR players this theatre has (VR-01 ..)"),
                               (self.port, "Port", "The headsets, the motion controller and the web page connect to this port of this computer")):
            box.setToolTip(tip)
            box.setAccessibleName(name)
            box.setFixedWidth(theme.px(78))
            box.editingFinished.connect(self._widgets_to_settings)
        self.btn_password = button("Copy password", self.copy_password, "key-round", "plain", 'The password of the account "admin" of the web page, to the clipboard')
        self.btn_folder = button("Folder…", self.choose_folder, "folder", "plain", "Where this theatre keeps its settings, videos and logs")
        card.add(hrow(label("VR players", "small"), self.players, 8, label("Port", "small"), self.port, None, self.btn_password, self.btn_folder, spacing=6))
        column.addWidget(card)

        self.btn_platform_add = button("Add…", lambda: self.platform_dialog(None), "plus")
        self.btn_platform_change = button("Change…", lambda: self.platform_dialog(self._chosen_platform()), "pencil", "plain")
        self.btn_platform_remove = button("Remove", self.remove_platform, "trash-2", "plain")
        self.btn_platform_test = button("Test…", self.test_platform, "activity", "plain", "Move its actuators one after the other, or to a pose, on the test bench")
        self.btn_platform_test.setVisible(self.main is not None)
        card = Card("Motion platforms", "", self.btn_platform_test, self.btn_platform_change, self.btn_platform_remove, self.btn_platform_add)
        self.platforms = Table(PLATFORM_COLUMNS, 1, choose=True, empty="No platform is driven by this computer. Add one: a profile, and where its board is.")
        self.platforms.itemDoubleClicked.connect(lambda _item: self.platform_dialog(self._chosen_platform()))
        card.body.addWidget(self.platforms, 1)
        column.addWidget(card)
        column.setSizes([theme.px(330), theme.px(210)])
        return column

    # ------------------------------------------------------------------ the functions of `5dx server` and `5dx theatre`
    def _fill_more(self, menu: QMenu) -> None:
        menu.addAction("Bring the platforms into step…").triggered.connect(self.earlier_dialog)
        menu.addSeparator()
        accounts = menu.addMenu("Accounts")
        for text, what in (("List", "list"), ("Add…", "add"), ("New password…", "passwd"), ("Change the role…", "role"), ("Lock…", "disable"), ("Unlock…", "enable")):
            accounts.addAction(text).triggered.connect(lambda _=False, w=what: self.run_function("server", "user", w, now=w == "list"))
        for text, name, now in (("Keys for devices…", ("server", "device-key"), False), ("Back up…", ("server", "backup"), False),
                                ("Restore a backup…", ("server", "restore"), False), ("", (), False), ("Read a log…", ("theatre", "log"), False),
                                ("What is running?", ("theatre", "status"), True), ("Check the server's settings", ("server", "check-config"), True),
                                ("USB ports and boards", ("controller", "ports"), True)):
            if name:
                menu.addAction(text).triggered.connect(lambda _=False, n=name, at_once=now: self.run_function(*n, now=at_once))
            else:
                menu.addSeparator()

    def run_function(self, *name: str, now: bool = False) -> None:
        """Open a function of the command line for this theatre, or run it."""
        values = {"server": {"config": str(self.theatre.folder / "server.toml")}, "theatre": {"folder": str(self.theatre.folder)}}.get(name[0], {})
        tools = self.main.show_tools()
        if now:
            tools.start(*name, **values)
        else:
            tools.choose(*name, **values)

    def test_platform(self) -> None:
        """The chosen platform on the test bench - which needs its board for itself."""
        platform = self._chosen_platform()
        if platform is None:
            return
        if self.up() and platform.driver != "simulation":
            self.say("Switch the theatre off first: its motion controller uses this platform's board.", bad=True)
            return
        profile = Path(platform.profile).expanduser()
        self.main.show_platforms().test(str(profile if profile.is_absolute() else self.theatre.folder / profile), platform.address, platform.driver == "simulation")

    # ------------------------------------------------------------------ small things
    def say(self, text: str, bad: bool = False) -> None:
        self.status.setObjectName("danger" if bad else "muted")
        self.status.setVisible(bool(text))
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)

    def up(self) -> bool:
        return bool(self.news.get("up"))

    def _settings_to_widgets(self) -> None:
        s = self.theatre.settings
        self.port.setValue(s.port)
        self.players.setValue(s.players)
        rows = [[p.id, p.profile, board_text(p)] for p in s.platforms]
        _fill(self.platforms, rows)
        wrong = self.theatre.check_effects()
        self._patch_words = ("; ".join(wrong) or self.theatre.effects_words(), not wrong)

    def _widgets_to_settings(self) -> bool:
        """The port and the number of players into the settings (a running server keeps its port until restarted)."""
        s = self.theatre.settings
        if (s.port, s.players) == (self.port.value(), self.players.value()):
            return True
        if self.up() and s.port != self.port.value():
            self.port.setValue(s.port)
            self.say("Switch the theatre off before changing its port.", bad=True)
            return False
        with self.poller.lock:
            s.port, s.players = self.port.value(), self.players.value()
            try:
                self.theatre.save()
            except (TheatreError, OSError) as exc:
                self.say(str(exc), bad=True)
                return False
        return True

    def _chosen_platform(self) -> Platform | None:
        row = self.platforms.currentRow()
        platforms = self.theatre.settings.platforms
        return platforms[row] if 0 <= row < len(platforms) else None

    def _chosen_code(self) -> int | None:
        row = self.videos.currentRow()
        item = self.videos.item(row, 0) if row >= 0 else None
        return int(item.text()) if item is not None and item.text().isdigit() else None

    # ------------------------------------------------------------------ what the server says
    def _news(self, news: dict[str, Any]) -> None:
        self.news = news
        self._refresh()

    def _refresh(self) -> None:
        news = self.news
        up = self.up()
        port = self.theatre.settings.port
        self.lbl_server.set("Server", GOOD if up else OFF, "The Control Server is running" if up else "The Control Server is off")
        has_platforms = bool(self.theatre.settings.platforms)
        drives = has_platforms or bool(self.theatre.settings.patch)          # something for the motion controller to do
        controller = bool(news.get("controller"))
        self.lbl_controller.set("Motion", GOOD if controller else WARN if up and has_platforms else OFF,
                                "This computer's motion controller is running" if controller else
                                "This computer's motion controller is off" if has_platforms else "No motion platform is driven by this computer")
        self.lbl_controller.setVisible(has_platforms)
        self._refresh_effects(up, controller)
        self.lbl_address.setText(f"Running at http://{lan_address()}:{port}/   ·   {self.theatre.folder}" if up else
                                 f"Off. It keeps running when the Editor is closed.   ·   {self.theatre.folder}")
        videos: list[dict[str, Any]] = list(news.get("videos") or [])
        _fill(self.videos, [[str(p["programme_id"]), str(p["name"]), clock(p.get("duration_s")),
                             f"{p['projection']} {p['stereo']}", video_state(p)] for p in videos],
              [theme.SUCCESS if p.get("published") else theme.ATTENTION for p in videos], 4)
        ready = [(int(p["programme_id"]), str(p["name"])) for p in videos if p.get("published")]
        wanted = [f"{code}  {name}" for code, name in ready]
        if [self.code.itemText(i) for i in range(self.code.count())] != wanted:
            current = self.code.currentData()
            self.code.blockSignals(True)
            self.code.clear()
            for (code, _name), text in zip(ready, wanted, strict=True):
                self.code.addItem(text, code)
            index = self.code.findData(current)
            self.code.setCurrentIndex(index if index >= 0 else 0)
            self.code.blockSignals(False)
        devices = news.get("devices") or {}
        rows, colours = [], []
        for d in list(devices.get("motion_platforms", [])) + list(devices.get("vr_players", [])):
            connected = d.get("connection") == "CONNECTED"
            if not (connected or has_platforms or d.get("registered")) and d in devices["motion_platforms"]:
                continue                                  # the server expects one platform at least: this theatre has none
            drift = d.get("drift_ms")
            rows.append([str(d["device_id"]), str(d.get("connection", "")).capitalize(), str(d.get("state", "")).capitalize()
                         if connected else "", "" if d.get("programme_id") is None else str(d["programme_id"]),
                         "" if drift is None else f"{signed(drift)} ms", "; ".join(str(e) for e in d.get("errors", [])[-2:])])
            colours.append(theme.SUCCESS if connected else theme.FG_SUBTLE)
        _fill(self.devices, rows, colours, 1)
        self.joining.show_players((news.get("joining") or {}) if up else {})
        state = news.get("state")
        text, done = show_line(state, videos)
        self.lbl_show.setText(text if up else "The theatre is off.")
        self.bar.setValue(round(done * 1000))
        black = bool(state and state.get("black_screen"))
        if self.btn_black.isChecked() != black:
            self.btn_black.setChecked(black)
        starting = "start" in self.busy
        idle = not ({"start", "stop"} & self.busy)        # while the theatre starts or stops its settings are left alone
        self.btn_start.setEnabled(idle and (not up or (drives and not controller)))
        self.btn_start.setText("Starting…" if starting else "Start the theatre" if not up else "The theatre is running" if controller or not drives else
                               "Start the motion controller" if has_platforms else "Start the effects")
        self.btn_start.setVisible(not up or (drives and not controller) or starting)       # running: Switch off is what is left to do
        self.btn_stop.setVisible(up or controller)
        self.btn_stop.setEnabled(idle and (up or controller))
        for b in (self.btn_web, self.btn_add, self.btn_black, *self.transport.values()):
            b.setEnabled(up)
        self.btn_remove.setEnabled(up and self.videos.currentRow() >= 0)
        self.btn_play.setEnabled(up and self.code.count() > 0 and "play" not in self.busy)
        self.port.setEnabled(idle and not up)
        for w in (self.players, self.btn_players, self.btn_folder, self.btn_password, self.btn_platform_add, self.effects.btn_choose):
            w.setEnabled(idle)
        self.btn_platform_change.setEnabled(idle and self.platforms.currentRow() >= 0)
        self.btn_platform_remove.setEnabled(idle and self.platforms.currentRow() >= 0)
        self.btn_platform_test.setEnabled(idle and self.platforms.currentRow() >= 0)
        if up:
            # what became of the last command (given from here, the web page or a terminal): a PLAY that was
            # accepted has started by now, or failed. What was there when the window first looked is old news.
            last = (state or {}).get("last_command") or {}
            key = (str(last.get("request_id", "")), str(last.get("result", "")))
            if self._shown_command is not None and key != self._shown_command and key[1] in ("ok", "rejected", "error"):
                text, bad = command_outcome(last)
                self.say(text, bad=bad)
            self._shown_command = key

    def _refresh_effects(self, up: bool, controller: bool) -> None:
        """The card of the effects and their sign, from what the motion controller reports."""
        words, usable = self._patch_words
        patch = self.theatre.patch_path.name if self.theatre.settings.patch else ""
        state, text = "off", "They start with the theatre."
        if not usable:
            state, text = "bad", words                    # what is wrong with the file; the platforms run without it
        elif up and controller:
            reports = effects_reports(self.news.get("devices") or {}, [p.id for p in self.theatre.drives()])
            playing = ((self.news.get("state") or {}).get("timeline") or {}).get("state") == "PLAYING"
            state, text = effects_state(reports, playing, self._effects_errors)
            self._effects_errors = effects_errors(reports)
        elif up:
            state, text = "warn", "They do not run: this computer's motion controller is off."
        self.effects.show_state(patch, words if usable else "", state, text, bool(self.news.get("effects_off")) and up and controller, up and controller and usable)
        self.lbl_effects.set("Effects", state, text)
        self.lbl_effects.setVisible(bool(patch))

    def _done(self, what: str, ok: bool, message: str) -> None:
        self.busy.discard(what)
        if message:
            self.say(message, bad=not ok)
        elif ok:
            self.say("")
        self._settings_to_widgets()
        self._refresh()

    def _run(self, what: str, job: Callable[[], Any], saying: str = "") -> None:
        self.busy.add(what)
        if saying:
            self.say(saying)
        self._refresh()
        self.poller.run(what, job)

    # ------------------------------------------------------------------ the theatre
    def start_theatre(self) -> None:
        if not self._widgets_to_settings():
            return
        theatre, lock = self.theatre, self.poller.lock
        if theatre.settings.patch and getattr(self.main, "live", None) is not None:
            self.main.set_live(False)                     # two senders to one device make it flicker: from now on the theatre is it

        def job() -> str:
            with lock:
                theatre.up()
            names = ", ".join(p.id for p in theatre.settings.platforms)
            effects = f"the effects of {theatre.patch_path.name}" if theatre.settings.patch and not theatre.check_effects() else ""
            drives = " and ".join(x for x in (names, effects) if x)
            return "The theatre is running" + (f"; this computer drives {drives}." if drives else
                                               ". No motion platform is set up on this computer.")
        self._run("start", job, "Starting the Control Server…")

    def stop_theatre(self) -> None:
        state = self.news.get("state") or {}
        playing = state.get("timeline", {}).get("state") in ("PLAYING", "PAUSED", "PREPARING")
        if not self.ask("Switch the theatre off?", "This stops the Control Server and the motion controller."
                        + (" A show is running: every headset, platform and effect stops." if playing else ""), "Switch off", True):
            return
        theatre, lock = self.theatre, self.poller.lock

        def job() -> str:
            with lock:
                ended = theatre.down()
            return "Switched off: " + (", ".join(ended) or "nothing was running") + "."
        self._run("stop", job, "Switching off…")

    def choose_folder(self) -> None:
        path = choose_folder(self, "The theatre's folder", str(self.theatre.folder))
        if path:
            self.set_folder(path)

    def set_folder(self, path: str | Path) -> None:
        try:
            theatre = Theatre(path)
        except TheatreError as exc:
            self.say(str(exc), bad=True)
            return
        self.poller.stop()
        self.theatre = theatre
        self.poller.theatre = theatre
        self.news = {}
        self._settings_to_widgets()
        self._refresh()
        self.say(f"Theatre folder: {theatre.folder}")
        if self.isVisible():
            self.poller.start()

    def open_web_page(self) -> None:
        QDesktopServices.openUrl(QUrl(f"http://127.0.0.1:{self.theatre.settings.port}/"))
        self.say("The web page asks for a user: \"admin\", with the password that \"Copy password\" puts on the clipboard.")

    def copy_password(self) -> None:
        if not self.theatre.settings.admin_password:
            with self.poller.lock:
                self.theatre.save()
        QGuiApplication.clipboard().setText(self.theatre.settings.admin_password)
        self.say("The password of \"admin\" is on the clipboard (it is kept in theatre.toml in the theatre's folder).")

    # ------------------------------------------------------------------ videos
    def suggested_files(self) -> tuple[str, str]:
        """The video open in the Editor and the .motion file last exported from it, if any."""
        main = self.main
        if main is None:
            return "", ""
        motion = str(getattr(main, "last_export", "") or "")
        video = ""
        try:
            info = main.project.extraction.video
            video = str(info.path) if info is not None else str(main.attached_video or "")
        except AttributeError:
            pass
        return video, motion

    def add_video_dialog(self) -> None:
        video, motion = self.suggested_files()
        dialog = AddVideoDialog(self, video, motion)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.add_video(dialog.video.text().strip(), dialog.motion.text().strip(), dialog.title.text().strip(),
                       dialog.projection.currentText(), dialog.stereo.currentText(), dialog.loop.isChecked())

    def add_video(self, video: str, motion: str, title: str = "", projection: str = "", stereo: str = "", loop: bool = True) -> None:
        client, progress, venue = self.poller.client(), self.poller.progress, bool(self.theatre.settings.patch)

        def job() -> str:
            programme = client.add_video(Path(video), Path(motion), title, projection, stereo, loop, progress=progress.emit)
            effects = "" if venue or not motion_summary(motion)["effects"] else " It has effects: choose the venue's patch under Effects, and they run with it."
            return f"Video {programme['programme_id']} \"{programme['name']}\" is ready: the devices fetch it now.{effects}"
        self._run("add", job, "Adding the video…")

    def remove_video(self) -> None:
        code = self._chosen_code()
        if code is None or not self.ask(f"Remove video {code}?", "The theatre forgets it; the headsets and platforms delete their copies. "
                                        "Your own files stay.", "Remove", True):
            return
        client = self.poller.client()

        def job() -> str:
            client.remove(code)
            return f"Video {code} is removed."
        self._run("remove", job)

    # ------------------------------------------------------------------ the show
    def play(self) -> None:
        code = self.code.currentData()
        if code is None:
            return
        client = self.poller.client()

        def job() -> str:
            result = client.command("play", int(code))
            return f"Play {code}: {result.get('detail') or result.get('result')}"
        self._run("play", job, f"Play {code}…")

    def command(self, action: str, enabled: bool | None = None) -> None:
        client = self.poller.client()

        def job() -> str:
            result = client.command(action, enabled=enabled)
            return f"{action.replace('_', ' ').capitalize()}: {result.get('detail') or result.get('result')}"
        self._run(action, job)

    # ------------------------------------------------------------------ platforms and players
    def _free_id(self) -> str:
        taken = {p.id for p in self.theatre.settings.platforms}
        return next(f"PLATFORM-{n:02d}" for n in range(1, 100) if f"PLATFORM-{n:02d}" not in taken)

    def platform_dialog(self, platform: Platform | None) -> None:
        dialog = PlatformDialog(self, platform, self._free_id())
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_platform(dialog.platform(), replacing=platform.id if platform else None)

    def add_platform(self, profile: str, address: str = "", simulated: bool = False) -> None:
        """The dialog for one more platform, filled in (from the Platforms window)."""
        dialog = PlatformDialog(self, Platform(self._free_id(), profile, address, "simulation" if simulated else ""), "")
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_platform(dialog.platform())

    def set_platform(self, platform: Platform, replacing: str | None = None) -> bool:
        """Add a platform (or put it in the place of the one named ``replacing``); restarts a running controller."""
        with self.poller.lock:
            before = list(self.theatre.settings.platforms)
            kept = [p for p in before if p.id not in (replacing, platform.id)]
            self.theatre.settings.platforms = [*kept, platform]
            try:
                self.theatre.check()
                problems = [x for x in self.theatre.check_platforms() if x.startswith(platform.id + ":")]
                if problems:
                    raise TheatreError(problems[0])
                self.theatre.save()
            except (TheatreError, OSError) as exc:
                self.theatre.settings.platforms = before
                self.say(str(exc), bad=True)
                return False
        self._drives_changed(f"{platform.id} is set up.")
        return True

    def remove_platform(self) -> None:
        platform = self._chosen_platform()
        if platform is None:
            return
        with self.poller.lock:
            self.theatre.settings.platforms = [p for p in self.theatre.settings.platforms if p.id != platform.id]
            self.theatre.save()
        self._drives_changed(f"{platform.id} is no longer driven by this computer.")

    def _drives_changed(self, text: str) -> None:
        """Another platform, patch or lead: a running theatre takes it by starting its motion controller again."""
        self._settings_to_widgets()
        self.say(text)
        if not (self.up() or self.theatre.pid("server") is not None):
            self._refresh()
            return
        theatre, lock = self.theatre, self.poller.lock

        def job() -> str:
            with lock:
                if theatre.settings.platforms or theatre.settings.patch:
                    theatre.start_controller()
                    return text + " The motion controller was started again."
                theatre._end("controller")
                return text + " The motion controller was stopped."
        self._run("start", job)

    def earlier_dialog(self) -> None:
        """How much earlier the platforms start: what they are slower than the picture."""
        ms = Box.number(self, "Bring the platforms into step", "A platform follows a little later than the picture. Film the screen and the platform together with a phone, "
                        "in slow motion, at a hard drop: the time between the two is what belongs here. It counts for all platforms of this computer.",
                        self.theatre.settings.platforms_earlier_s * 1000.0, 0.0, MOST_EARLIER_S * 1000.0, " ms earlier")
        if ms is not None:
            self.set_earlier(ms / 1000.0)

    def set_earlier(self, seconds: float) -> None:
        with self.poller.lock:
            if self.theatre.settings.platforms_earlier_s == round(seconds, 3):
                return
            self.theatre.settings.platforms_earlier_s = round(seconds, 3)
            self.theatre.save()
        self._drives_changed(f"The platforms start {round(seconds * 1000)} ms earlier now." if seconds else "The platforms start with the picture.")

    # ------------------------------------------------------------------ the venue's effects
    def _fill_patches(self, menu: QMenu) -> None:
        """Which patch: the one of the Editor, another file, a new one - or none."""
        chosen = self.theatre.patch_path if self.theatre.settings.patch else None
        editor = self._editors_patch()
        if editor is not None and editor != chosen:
            menu.addAction(f"{editor.name}, open in the Editor").triggered.connect(lambda: self.set_patch(editor))
        menu.addAction("A file…").triggered.connect(self.choose_patch)
        if self.main is not None:
            menu.addSeparator()
            menu.addAction(f"Change {chosen.name} on the page Venue" if chosen else "Make one on the page Venue").triggered.connect(self.open_venue)
        if chosen is not None:
            menu.addSeparator()
            menu.addAction("No effects").triggered.connect(lambda: self.set_patch(""))

    def _editors_patch(self) -> Path | None:
        path = str(getattr(getattr(self.main, "project", None), "patch_path", "") or "")
        return Path(path).resolve() if path and Path(path).is_file() else None

    def choose_patch(self) -> None:
        start = self.theatre.settings.patch or str(self._editors_patch() or self.theatre.folder.parent)
        path = open_file(self, "The venue's patch", start, PATCH_FILTER)
        if path:
            self.set_patch(path)

    def open_venue(self) -> None:
        """The page Venue, with this theatre's patch if there is one."""
        venue, chosen = self.main.show_venue(), self.theatre.settings.patch
        if chosen and Path(venue.path or ".").resolve() != self.theatre.patch_path.resolve() and venue._may_discard():
            self.main._guarded(lambda: venue.open_path(str(self.theatre.patch_path)))

    def set_patch(self, path: str | Path) -> bool:
        """The devices of this venue patch run with the show from now on ("": none); a running theatre takes it at once."""
        with self.poller.lock:
            settings = self.theatre.settings
            before, settings.patch = settings.patch, str(Path(path).expanduser().resolve()) if path else ""
            wrong = self.theatre.check_effects()
            if wrong:
                settings.patch = before
                self.say(f"{Path(path).name}: {'; '.join(wrong)}", bad=True)
                return False
            self.theatre.save()
        self._effects_errors = 0
        self._drives_changed(f"{Path(path).name} is chosen: its fans, fog, water, heat and flashes start with the film." if path else
                             "The show runs without effects.")
        return True

    def patch_saved(self, path: str | Path) -> None:
        """The page Venue has written a patch: if it is this theatre's, a running theatre takes it - unless a show is on."""
        if not self.theatre.settings.patch or Path(path).resolve() != self.theatre.patch_path.resolve():
            return
        self._settings_to_widgets()
        running, playing = self.theatre.effects_run(), False
        if running:                                       # (asked directly: this page may never have been open)
            with contextlib.suppress(TheatreError, KeyError):
                playing = self.poller.client().state()["timeline"]["state"] in ("PLAYING", "PAUSED", "PREPARING")
        if running and not playing:
            self._drives_changed(f"{Path(path).name} was changed.")
        else:
            self.say(f"{Path(path).name} was changed: " + ("the running show keeps the earlier one, the theatre takes the new one when it is started again."
                                                           if running else "the theatre starts with it."))
            self._refresh()

    def switch_effects(self, on: bool) -> None:
        """Off at once, also in the middle of a show, and on again."""
        self.theatre.switch_effects(on)
        self.news["effects_off"] = not on
        self.say("The effects are on again." if on else "All effects are off. Film and platforms go on.")
        self._refresh()

    def player_files_dialog(self) -> None:
        address = Box.text(self, "Setup files for the players", "This computer's address on the headsets' network:", lan_address(), "Write them")
        if address:
            files = self.write_player_files(address)
            if files:
                Box.tell(self, f"{counted(len(files), 'setup file')} written", f"In {files[0].parent}\n\n"
                         "Copy each one onto its headset as config.json (5Dx Player: INSTALL.md).", "good")

    def write_player_files(self, address: str) -> list[Path]:
        if not self._widgets_to_settings():
            return []
        try:
            with self.poller.lock:
                files = self.theatre.player_files(address)
        except (TheatreError, OSError) as exc:
            self.say(str(exc), bad=True)
            return []
        self.say(f"{counted(len(files), 'player setup file')} written to {files[0].parent}")
        return files

    def let_in(self, request_id: str, device: str, name: str) -> None:
        """A player that asks to join: its code was compared, it gets its name and its key."""
        client = self.poller.client()
        self._run("let-in", lambda: f"{device} is {client.let_in(request_id, name)} now")

    def refuse_player(self, request_id: str, device: str) -> None:
        client = self.poller.client()

        def job() -> str:
            client.refuse(request_id)
            return f"{device} was not let in"
        self._run("let-in", job)

    # ------------------------------------------------------------------ the window
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.poller.start()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.poller.stop()
        super().closeEvent(event)
