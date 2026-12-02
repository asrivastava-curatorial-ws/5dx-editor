"""The Control Server window: the theatre on this computer - videos by code, the devices, the show.

The Control Server and this computer's motion controller run as processes of their own
(``fivedx_studio.theatre``): closing the Editor never stops a show. This window starts and stops
them, and talks to the server over its API in a background thread.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QDesktopServices, QGuiApplication, QShowEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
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

from ..theatre import PROJECTIONS, STEREO, Client, Platform, Theatre, TheatreError, lan_address, motion_summary
from . import theme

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
        text = f"Play {code}: {ready} of {total} connected device(s) ready"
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
                client = self.client()
                news["up"] = client.up(timeout=1.5)
                if news["up"]:
                    news["state"] = client.state()
                    news["devices"] = client.devices()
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


def _table(columns: tuple[str, ...], stretch: int) -> QTableWidget:
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels(list(columns))
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    return table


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


class AddVideoDialog(QDialog):
    """A video and its .motion file; the code is the one the .motion file was exported with."""

    def __init__(self, parent: QWidget | None, video: str = "", motion: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Add a video")
        self.setMinimumWidth(620)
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
        self.loop = QCheckBox("Play it again and again until Stop")
        self.loop.setChecked(True)
        form.addRow("", self.loop)
        self.note = QLabel("The code is the Programme ID the .motion file was exported with (Programme tab). "
                           "The headsets and the platforms fetch the files by themselves.")
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        form.addRow(self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.motion.textChanged.connect(self._read_motion)
        self._read_motion()

    def _choose(self, edit: QLineEdit, title: str, pattern: str) -> None:
        start = edit.text() or self.video.text() or self.motion.text()
        path, _ = QFileDialog.getOpenFileName(self, title, start, pattern)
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
        self.setMinimumWidth(640)
        form = QFormLayout(self)
        self.name = QLineEdit(platform.id if platform else suggested)
        form.addRow("Name", self.name)
        self.profile = QLineEdit(platform.profile if platform else "")
        row = QHBoxLayout()
        row.addWidget(self.profile, 1)
        choose = QPushButton("Choose…")
        choose.clicked.connect(self._choose)
        row.addWidget(choose)
        form.addRow("Profile", row)
        self.how = QComboBox()                   # where the board is: one of HOW
        self.how.addItems(self.HOW)
        form.addRow("Board", self.how)
        self.usb_port = QComboBox()              # its text: a port's label, or a port typed in
        self.usb_port.setEditable(True)
        self.usb_port.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.usb_port.setMinimumWidth(300)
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
        self.simulate = QCheckBox("No board: simulated actuators (to try things out)")
        self.simulate.setChecked(bool(platform and platform.driver == "simulation"))
        form.addRow("", self.simulate)
        self.note = QLabel()
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        self.note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.note.setMinimumHeight(self.note.fontMetrics().lineSpacing() * 3)      # room for the longest note
        form.addRow(self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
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
        path, _ = QFileDialog.getOpenFileName(self, "Platform profile", self.profile.text(), "Platform profile (*.toml)")
        if path:
            self.profile.setText(path)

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
        self.ask: Callable[[str, str], bool] = self._ask
        self.setWindowTitle("Control Server")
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
        bar = QFrame()
        bar.setObjectName("bar")
        top = QHBoxLayout(bar)
        top.setContentsMargins(10, 7, 10, 7)
        top.setSpacing(6)
        self.btn_start = QPushButton("Start the theatre")
        self.btn_start.setObjectName("primary")
        self.btn_start.setToolTip("Start the Control Server and this computer's motion controller.\n"
                                  "They keep running when the Editor is closed.")
        self.btn_stop = QPushButton("Switch off")
        self.btn_stop.setObjectName("danger")
        self.btn_stop.setToolTip("Stop the Control Server and the motion controller: every headset and platform stops")
        self.lbl_server = QLabel("")
        self.lbl_server.setObjectName("badge")
        self.lbl_controller = QLabel("")
        self.lbl_controller.setObjectName("badge")
        self.lbl_address = QLabel("")
        self.lbl_address.setObjectName("muted")
        self.lbl_address.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.btn_web = QPushButton("Web page")
        self.btn_web.setToolTip("The Control Server's own page in the browser: users, the log of commands, every detail")
        self.btn_password = QPushButton("Copy password")
        self.btn_password.setToolTip("The password of the account \"admin\" of the web page, to the clipboard")
        self.btn_folder = QPushButton("Folder…")
        self.btn_folder.setToolTip("Where this theatre keeps its settings, videos and logs")
        for w in (self.btn_start, self.btn_stop, self.lbl_server, self.lbl_controller):
            top.addWidget(w)
        top.addSpacing(8)
        top.addWidget(self.lbl_address, 1)
        for w in (self.btn_web, self.btn_password, self.btn_folder):
            top.addWidget(w)
        outer.addWidget(bar)

        body = QWidget()
        inner = QVBoxLayout(body)
        inner.setContentsMargins(10, 10, 10, 8)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._left())
        split.addWidget(self._right())
        split.setSizes([640, 620])
        split.setChildrenCollapsible(False)
        inner.addWidget(split, 1)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        inner.addWidget(self.status)
        outer.addWidget(body, 1)

        self.btn_start.clicked.connect(self.start_theatre)
        self.btn_stop.clicked.connect(self.stop_theatre)
        self.btn_web.clicked.connect(self.open_web_page)
        self.btn_password.clicked.connect(self.copy_password)
        self.btn_folder.clicked.connect(self.choose_folder)

    def _left(self) -> QWidget:
        column = QWidget()
        lay = QVBoxLayout(column)
        lay.setContentsMargins(0, 0, 6, 0)
        box = QGroupBox("Videos by code")
        v = QVBoxLayout(box)
        self.videos = _table(VIDEO_COLUMNS, 1)
        v.addWidget(self.videos, 1)
        row = QHBoxLayout()
        self.btn_add = QPushButton("Add a video…")
        self.btn_add.setToolTip("A video and the .motion file exported for it; its code comes from the .motion file")
        self.btn_remove = QPushButton("Remove")
        row.addWidget(self.btn_add)
        row.addWidget(self.btn_remove)
        row.addStretch(1)
        v.addLayout(row)
        lay.addWidget(box, 1)

        box = QGroupBox("The show")
        v = QVBoxLayout(box)
        row = QHBoxLayout()
        row.addWidget(QLabel("Code"))
        self.code = QComboBox()
        self.code.setMinimumWidth(190)
        row.addWidget(self.code)
        self.btn_play = QPushButton("▶  Play")
        self.btn_play.setObjectName("primary")
        self.btn_play.setToolTip("Send this code to every headset and platform: they start together, on the server's clock")
        row.addWidget(self.btn_play)
        self.transport: dict[str, QPushButton] = {}
        for text, action, tip in (("Pause", "pause", "Hold the video and the platforms where they are"),
                                  ("Resume", "resume", "Go on"),
                                  ("Stop", "stop", "End the show: the platforms go to neutral"),
                                  ("Sync all", "sync", "Bring every device back onto the clock (a headset that joined late)")):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, a=action: self.command(a))
            self.transport[action] = b
            row.addWidget(b)
        self.btn_black = QPushButton("Black screens")
        self.btn_black.setCheckable(True)
        self.btn_black.setToolTip("Every headset shows black (somebody has to take a headset off); the show goes on underneath")
        row.addWidget(self.btn_black)
        row.addStretch(1)
        v.addLayout(row)
        self.lbl_show = QLabel("")
        self.lbl_show.setObjectName("heading")
        self.lbl_show.setWordWrap(True)
        v.addWidget(self.lbl_show)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        v.addWidget(self.bar)
        lay.addWidget(box)
        self.btn_add.clicked.connect(self.add_video_dialog)
        self.btn_remove.clicked.connect(self.remove_video)
        self.btn_play.clicked.connect(self.play)
        self.btn_black.clicked.connect(lambda on: self.command("black_screen", enabled=bool(on)))
        return column

    def _right(self) -> QWidget:
        column = QWidget()
        lay = QVBoxLayout(column)
        lay.setContentsMargins(6, 0, 0, 0)
        box = QGroupBox("Devices")
        v = QVBoxLayout(box)
        self.devices = _table(DEVICE_COLUMNS, 5)
        v.addWidget(self.devices, 1)
        row = QHBoxLayout()
        self.btn_players = QPushButton("Player setup files…")
        self.btn_players.setToolTip("Writes a config.json for each VR player (VR-01 ..): its name, this server's address, its key")
        row.addWidget(self.btn_players)
        row.addWidget(QLabel("Players"))
        self.players = QSpinBox()
        self.players.setRange(1, 99)
        self.players.setToolTip("How many VR players this theatre has (VR-01 ..)")
        row.addWidget(self.players)
        row.addSpacing(10)
        row.addWidget(QLabel("Port"))
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setToolTip("The headsets, the motion controller and the web page connect to this port of this computer")
        row.addWidget(self.port)
        row.addStretch(1)
        v.addLayout(row)
        lay.addWidget(box, 3)

        box = QGroupBox("This computer's motion platforms")
        v = QVBoxLayout(box)
        self.platforms = _table(PLATFORM_COLUMNS, 1)
        v.addWidget(self.platforms, 1)
        row = QHBoxLayout()
        self.btn_platform_add = QPushButton("Add…")
        self.btn_platform_change = QPushButton("Change…")
        self.btn_platform_remove = QPushButton("Remove")
        for b in (self.btn_platform_add, self.btn_platform_change, self.btn_platform_remove):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        lay.addWidget(box, 2)
        self.btn_players.clicked.connect(self.player_files_dialog)
        self.btn_platform_add.clicked.connect(lambda: self.platform_dialog(None))
        self.btn_platform_change.clicked.connect(lambda: self.platform_dialog(self._chosen_platform()))
        self.btn_platform_remove.clicked.connect(self.remove_platform)
        self.platforms.itemDoubleClicked.connect(lambda _item: self.platform_dialog(self._chosen_platform()))
        self.port.editingFinished.connect(self._widgets_to_settings)
        self.players.editingFinished.connect(self._widgets_to_settings)
        return column

    # ------------------------------------------------------------------ small things
    def _ask(self, title: str, text: str) -> bool:
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def say(self, text: str, bad: bool = False) -> None:
        self.status.setObjectName("danger" if bad else "muted")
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
        self.lbl_server.setText("server  running" if up else "server  off")
        self.lbl_server.setStyleSheet(f"color: {theme.SUCCESS if up else theme.FG_MUTED};")
        has_platforms = bool(self.theatre.settings.platforms)
        controller = bool(news.get("controller"))
        self.lbl_controller.setText("motion controller  running" if controller else
                                    "motion controller  off" if has_platforms else "no motion platform here")
        self.lbl_controller.setStyleSheet(f"color: {theme.SUCCESS if controller else theme.FG_MUTED};")
        self.lbl_address.setText(f"http://{lan_address()}:{port}/   ·   {self.theatre.folder}" if up else str(self.theatre.folder))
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
            drift = d.get("drift_ms")
            rows.append([str(d["device_id"]), str(d.get("connection", "")).capitalize(), str(d.get("state", "")).capitalize()
                         if connected else "", "" if d.get("programme_id") is None else str(d["programme_id"]),
                         "" if drift is None else f"{drift:+.0f} ms", "; ".join(str(e) for e in d.get("errors", [])[-2:])])
            colours.append(theme.SUCCESS if connected else theme.FG_SUBTLE)
        _fill(self.devices, rows, colours, 1)
        state = news.get("state")
        text, done = show_line(state, videos)
        self.lbl_show.setText(text if up else "The theatre is off.")
        self.bar.setValue(round(done * 1000))
        black = bool(state and state.get("black_screen"))
        if self.btn_black.isChecked() != black:
            self.btn_black.setChecked(black)
        starting = "start" in self.busy
        idle = not ({"start", "stop"} & self.busy)        # while the theatre starts or stops its settings are left alone
        self.btn_start.setEnabled(idle and (not up or (has_platforms and not controller)))
        self.btn_start.setText("Starting…" if starting else "Start the theatre" if not up else
                               "Start the motion controller" if has_platforms and not controller else "The theatre is running")
        self.btn_stop.setEnabled(idle and (up or controller))
        for b in (self.btn_web, self.btn_add, self.btn_black, *self.transport.values()):
            b.setEnabled(up)
        self.btn_remove.setEnabled(up and self.videos.currentRow() >= 0)
        self.btn_play.setEnabled(up and self.code.count() > 0 and "play" not in self.busy)
        self.port.setEnabled(idle and not up)
        for w in (self.players, self.btn_players, self.btn_folder, self.btn_password, self.btn_platform_add):
            w.setEnabled(idle)
        self.btn_platform_change.setEnabled(idle and self.platforms.currentRow() >= 0)
        self.btn_platform_remove.setEnabled(idle and self.platforms.currentRow() >= 0)
        if up:
            # what became of the last command (given from here, the web page or a terminal): a PLAY that was
            # accepted has started by now, or failed. What was there when the window first looked is old news.
            last = (state or {}).get("last_command") or {}
            key = (str(last.get("request_id", "")), str(last.get("result", "")))
            if self._shown_command is not None and key != self._shown_command and key[1] in ("ok", "rejected", "error"):
                text, bad = command_outcome(last)
                self.say(text, bad=bad)
            self._shown_command = key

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

        def job() -> str:
            with lock:
                theatre.up()
            names = ", ".join(p.id for p in theatre.settings.platforms)
            return "The theatre is running" + (f"; the motion controller drives {names}." if names else
                                               ". No motion platform is set up on this computer.")
        self._run("start", job, "Starting the Control Server…")

    def stop_theatre(self) -> None:
        state = self.news.get("state") or {}
        playing = state.get("timeline", {}).get("state") in ("PLAYING", "PAUSED", "PREPARING")
        if not self.ask("Switch the theatre off", "Stop the Control Server and the motion controller?\n"
                        + ("A show is running: every headset and platform stops." if playing else "")):
            return
        theatre, lock = self.theatre, self.poller.lock

        def job() -> str:
            with lock:
                ended = theatre.down()
            return "Switched off: " + (", ".join(ended) or "nothing was running") + "."
        self._run("stop", job, "Switching off…")

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "The theatre's folder", str(self.theatre.folder))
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
        client, progress = self.poller.client(), self.poller.progress

        def job() -> str:
            programme = client.add_video(Path(video), Path(motion), title, projection, stereo, loop, progress=progress.emit)
            return f"Video {programme['programme_id']} \"{programme['name']}\" is ready: the devices fetch it now."
        self._run("add", job, "Adding the video…")

    def remove_video(self) -> None:
        code = self._chosen_code()
        if code is None or not self.ask("Remove the video", f"Remove video {code} from the theatre?\n"
                                        "The headsets and platforms delete their copies."):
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
    def platform_dialog(self, platform: Platform | None) -> None:
        taken = {p.id for p in self.theatre.settings.platforms}
        suggested = next(f"PLATFORM-{n:02d}" for n in range(1, 100) if f"PLATFORM-{n:02d}" not in taken)
        dialog = PlatformDialog(self, platform, suggested)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_platform(dialog.platform(), replacing=platform.id if platform else None)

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
        self._platforms_changed(f"{platform.id} is set up.")
        return True

    def remove_platform(self) -> None:
        platform = self._chosen_platform()
        if platform is None:
            return
        with self.poller.lock:
            self.theatre.settings.platforms = [p for p in self.theatre.settings.platforms if p.id != platform.id]
            self.theatre.save()
        self._platforms_changed(f"{platform.id} is no longer driven by this computer.")

    def _platforms_changed(self, text: str) -> None:
        self._settings_to_widgets()
        self.say(text)
        if not self.up():
            self._refresh()
            return
        theatre, lock = self.theatre, self.poller.lock

        def job() -> str:
            with lock:
                if theatre.settings.platforms:
                    theatre.start_controller()
                    return text + " The motion controller was started again."
                theatre._end("controller")
                return text + " The motion controller was stopped."
        self._run("start", job)

    def player_files_dialog(self) -> None:
        address, ok = QInputDialog.getText(self, "Player setup files", "This computer's address on the headsets' network:",
                                           text=lan_address())
        if ok and address.strip():
            files = self.write_player_files(address.strip())
            if files:
                QMessageBox.information(self, "Player setup files", f"{len(files)} file(s) in\n{files[0].parent}\n\n"
                                        "Copy each one onto its headset as config.json (5Dx Player: INSTALL.md).")

    def write_player_files(self, address: str) -> list[Path]:
        if not self._widgets_to_settings():
            return []
        try:
            with self.poller.lock:
                files = self.theatre.player_files(address)
        except (TheatreError, OSError) as exc:
            self.say(str(exc), bad=True)
            return []
        self.say(f"{len(files)} player setup file(s) written to {files[0].parent}")
        return files

    # ------------------------------------------------------------------ the window
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.poller.start()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.poller.stop()
        super().closeEvent(event)
