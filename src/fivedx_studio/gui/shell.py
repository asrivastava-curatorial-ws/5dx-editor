"""The frame of the window: the bar above with Edit | Show and the search for everything, the rail with the
places of each part, the line below - and the places themselves, which can also stand in windows of their own.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QMenu,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import commands
from . import icons, theme
from .widgets import (
    Chip,
    DropHint,
    Elided,
    Entry,
    Finder,
    Header,
    Mark,
    Rail,
    Segmented,
    button,
    hrow,
    icon_button,
    label,
    vbox,
)

if TYPE_CHECKING:
    from .main_window import StudioWindow


@dataclass(frozen=True)
class Place:
    """Somewhere to be in the window."""

    key: str
    part: str                   # "edit", "show", or "": belongs to neither (preferences, help, settings files)
    icon: str
    text: str
    tip: str = ""
    words: str = ""             # what else one might type to find it


PLACES = {p.key: p for p in (
    Place("start", "edit", "home", "Start", "Open something, or choose what you want to do", "open new recent home"),
    Place("video", "edit", "film", "Video", "The film, its format, what is worked out from it", "analyse projection stereo format 360"),
    Place("motion", "edit", "move-3d", "Motion", "The platform, its strength on every axis, drawing by hand", "platform profile gain gesture axis"),
    Place("effects", "edit", "sparkles", "Effects", "Wind, rain, fog, light, scent, seat vibration - and trying them on the devices", "add lane bass live patch fire"),
    Place("check", "edit", "package-check", "Check", "The limits of the platform and the venue, and the export", "validate limits export motion file"),
    Place("blocks", "edit", "workflow", "Interactive", "The logic of an interactive show: blocks and wires", "interaction play.toml blocks wires godot"),
    Place("overview", "show", "layout-dashboard", "Overview", "What is running, and starting it", "dashboard status running"),
    Place("theatre", "show", "theater", "Theatre", "The Control Server: videos by code, headsets, platforms, the show", "control server codes devices headsets accounts backup"),
    Place("live", "show", "gamepad-2", "Live", "A show from a running game, a picture or sound: telemetry", "telemetry game simulator racing flight"),
    Place("interactive", "show", "users", "Interactive", "Run an interactive show; the plug-in for a Godot game", "play seats score godot plug-in addon bots"),
    Place("stream", "show", "cast", "Stream", "A film for phones, headsets and browsers on this network", "viewers operator"),
    Place("venue", "show", "lightbulb", "Venue", "The devices, their DMX addresses and limits", "patch dmx sacn art-net fixtures esp32 fans"),
    Place("platforms", "show", "boxes", "Platforms", "Ready-made platforms and yours; the bench to test one", "profile hexapod servo bench board arduino"),
    Place("functions", "", "terminal", "All functions", "Every function of the program, with a form", "tools command line terminal"),
    Place("preferences", "", "settings", "Preferences", "The look, your folder, your platform", "settings theme dark light colour size font"),
    Place("help", "", "circle-question-mark", "Help", "How to make a programme; the keys", "guide shortcuts keys mouse about licence"),
)}
HOMES = {"live": "live", "play": "interactive", "stream": "stream"}      # a part of the command line -> the place of its functions
STAGES = ("video", "motion", "effects", "check")        # they share the workspace with the timeline
MENU_ICONS = {"File": "file-text", "Edit": "pencil", "Motion": "move-3d", "Effects": "sparkles", "Live": "radio-tower",
              "Server": "theater", "View": "eye", "Tools": "terminal", "Help": "circle-question-mark"}
MODES = {"edit": "Edit", "show": "Show"}


class PageFrame(QWidget):
    """A place that can also stand in a window of its own - the venue beside the timeline, say. Closing that
    window brings it back here."""

    def __init__(self, win: StudioWindow, place: Place, widget: QWidget) -> None:
        super().__init__()
        self.win, self.place, self.widget = win, place, widget
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.away = QWidget()
        text = vbox(None, label(f"{place.text} stands in a window of its own.", "title"),
                    hrow(button("Bring it back here", self.attach, "arrow-down-to-line", "primary"),
                         button("Show that window", self.raise_window, "external-link"), None), None, spacing=14)
        self.away.setLayout(hrow(None, text, None))
        self.away.hide()
        self.box.addWidget(self.away)
        self.box.addWidget(widget)
        self.button: QToolButton | None = None
        head = getattr(widget, "head", None)
        if isinstance(head, Header):
            self.button = icon_button("picture-in-picture-2", self.toggle, "Show this in a window of its own")
            head.add(self.button)
            if not place.part:
                self.back = icon_button("arrow-left", win.go_back, "Back")
                head.before(self.back)

    @property
    def detached(self) -> bool:
        return self.widget.parentWidget() is not self

    def toggle(self) -> None:
        (self.attach if self.detached else self.detach)()

    def raise_window(self) -> None:
        self.widget.raise_()
        self.widget.activateWindow()

    def detach(self) -> None:
        if self.detached:
            return
        size = self.widget.size()
        self.box.removeWidget(self.widget)
        self.widget.setParent(None)
        self.widget.setWindowFlags(Qt.WindowType.Window)
        self.widget.setObjectName(self.widget.objectName() or "window")
        self.widget.resize(size)
        self.widget.installEventFilter(self)
        self.widget.show()
        self.away.show()
        if self.button is not None:
            icons.put(self.button, "arrow-down-to-line")
            self.button.setToolTip("Bring this back into the main window")

    def attach(self) -> None:
        if not self.detached:
            return
        self.widget.removeEventFilter(self)
        self.widget.setWindowFlags(Qt.WindowType.Widget)
        self.box.addWidget(self.widget)
        self.widget.show()
        self.away.hide()
        if self.button is not None:
            icons.put(self.button, "picture-in-picture-2")
            self.button.setToolTip("Show this in a window of its own")

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.widget and event.type() == QEvent.Type.Close and not self.win.closing:
            event.ignore()
            self.attach()
            return True
        return super().eventFilter(watched, event)


# ================================================================ putting the frame together
def build(win: StudioWindow) -> None:
    central = QWidget()
    central.setObjectName("page")
    root = QVBoxLayout(central)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)
    root.addWidget(_top_bar(win))
    middle = QHBoxLayout()
    middle.setSpacing(0)
    win.rail = Rail()
    for place in PLACES.values():
        if place.part:
            win.rail.add(place.part, place.key, place.icon, place.text, place.tip)
    win.rail.add_stretch()
    win.rail.chosen.connect(win.go)
    middle.addWidget(win.rail)
    win.stack = QStackedWidget()
    middle.addWidget(win.stack, 1)
    root.addLayout(middle, 1)
    root.addWidget(_footer(win))
    win.setCentralWidget(central)
    win.finder = Finder(central, lambda: list(entries(win)))
    win.drop_hint = DropHint(central)
    win.setAcceptDrops(True)


def _top_bar(win: StudioWindow) -> QWidget:
    bar = QFrame()
    bar.setObjectName("topbar")
    bar.setFixedHeight(theme.px(54))
    grid = QGridLayout(bar)
    grid.setContentsMargins(theme.px(16), 0, theme.px(12), 0)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(2, 1)
    left = QWidget()
    left.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    win.lbl_name = Elided("", "heading")
    win.lbl_mode = Elided("no programme", "hint")
    names = vbox(None, win.lbl_name, win.lbl_mode, None, spacing=0)
    row = hrow(Mark(28), 4, names)
    row.setStretch(2, 1)
    left.setLayout(row)
    grid.addWidget(left, 0, 0)

    win.mode = Segmented([(k, t) for k, t in MODES.items()], icons_=("pencil", "monitor-play"))
    win.mode.setFixedWidth(theme.px(220))
    win.mode.setToolTip("Edit: make a programme  [Ctrl+1]      Show: run one  [Ctrl+2]")
    win.mode.currentTextChanged.connect(lambda part: win.go(win.last_place[part]) if win.part != part else None)
    grid.addWidget(win.mode, 0, 1)

    right = QWidget()
    right.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    win.lbl_live = Chip("", "off", "The effects are going to the devices. Click: stop")
    win.lbl_live.setCursor(Qt.CursorShape.PointingHandCursor)
    win.lbl_live.clicked.connect(lambda: win.set_live(False))
    win.lbl_live.hide()
    win.btn_find = button("Find anything      Ctrl+K", lambda: win.finder.open(), "search", "plain", "Pages, menu entries, every function, recent files  [Ctrl+K]")
    win.btn_find.setObjectName("find")
    icons.put(win.btn_find, "search", "FG_SUBTLE")
    win.btn_menu = icon_button("menu", None, "The menus: everything there is, by subject")
    win.btn_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    menu = QMenu(win.btn_menu)
    for action in win.menuBar().actions():
        menu.addAction(action)
    win.btn_menu.setMenu(menu)
    win.btn_functions = icon_button("terminal", lambda: win.go("functions"), "All functions, with a form for each")
    win.btn_help = icon_button("circle-question-mark", lambda: win.go("help"), "Help: how to make a programme; the keys  [F1]")
    win.btn_preferences = icon_button("settings", lambda: win.go("preferences"), "Preferences: the look, your folder, your platform")
    for b in (win.btn_functions, win.btn_help, win.btn_preferences):
        b.setCheckable(True)
    right.setLayout(hrow(None, win.lbl_live, 4, win.btn_find, 6, win.btn_functions, win.btn_help, win.btn_preferences, win.btn_menu, spacing=2))
    grid.addWidget(right, 0, 2)
    return bar


def _footer(win: StudioWindow) -> QWidget:
    foot = QFrame()
    foot.setObjectName("footer")
    foot.setFixedHeight(theme.px(30))
    win.status_text = Elided("Ready", "small")
    win.progress = QProgressBar()
    win.progress.setFixedWidth(theme.px(220))
    win.progress.setRange(0, 1000)
    win.progress.setTextVisible(False)
    win.progress.hide()
    win.btn_cancel = QPushButton("Stop")
    win.btn_cancel.setObjectName("quiet")
    win.btn_cancel.setToolTip("Stop what is being worked out")
    win.btn_cancel.clicked.connect(lambda _on=False: win.cancel_work())
    win.btn_cancel.hide()
    win.btn_running = QPushButton("")
    win.btn_running.setObjectName("quiet")
    win.btn_running.setToolTip("Functions that are running: show them")
    win.btn_running.clicked.connect(lambda _on=False: win._show_job())
    win.btn_running.hide()
    row = hrow(win.status_text, win.progress, win.btn_cancel, win.btn_running, margins=(16, 0, 12, 0))
    row.setStretch(0, 1)
    foot.setLayout(row)
    return foot


# ================================================================ what the search finds
def entries(win: StudioWindow) -> Iterator[Entry]:
    ranks = {"start": 9, "video": 8, "motion": 7, "effects": 6, "check": 5, "overview": 4, "theatre": 3, "live": 3, "interactive": 3, "stream": 3,
             "venue": 2, "platforms": 2, "functions": 1, "preferences": 1, "help": 1}
    for place in PLACES.values():
        where = f"{MODES[place.part]}" if place.part else "Window"
        name = f"{place.text}: run it" if place.key == "interactive" else f"{place.text}: blocks and wires" if place.key == "blocks" else place.text
        yield Entry(name, where, partial(win.go, place.key), place.icon, words=f"{place.tip} {place.words}", rank=ranks.get(place.key, 0))
    for path in win.prefs.recent_files():
        yield Entry(path.name, str(path.parent), partial(win.open_path, str(path)), "history", words="recent open", rank=0)
    named = set()
    for action in win.menuBar().actions():
        title = action.text().replace("&", "")
        for entry in _menu_entries(action.menu(), title, MENU_ICONS.get(title, "arrow-right")):
            named.add(entry.title)
            yield entry
    for command in commands.every():
        if command.title in named:                          # (a menu has it under the same name)
            continue
        yield Entry(command.title, command.part.title, partial(win.show_function, *command.id), "terminal",
                    words=" ".join((*command.id, command.help)))


def _menu_entries(menu: Any, where: str, icon: str) -> Iterator[Entry]:
    if menu is None or menu.property("functions"):          # (the functions of a part come from the catalogue)
        return
    for action in menu.actions():
        sub = action.menu()
        title = action.text().replace("&", "").rstrip("…")
        if sub is not None:
            yield from _menu_entries(sub, f"{where} ▸ {title}", icon)
        elif not action.isSeparator() and action.isEnabled() and title:
            yield Entry(title, where, action.trigger, icon, action.shortcut().toString())
