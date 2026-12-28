"""5Dx Editor - the desktop application.

One window, two parts. Edit: from a video to one .motion file, in steps - Video, Motion, Effects, Check -
around one timeline with three groups of lanes: MOTION (intensity and the six axes), VIBRATION AND SOUND (the
sound track with its bass, the seat-vibration level) and EFFECTS (one lane per effect); and the blocks of an
interactive show. Show: the theatre, live shows from a game's telemetry, interactive shows, streaming, the
venue, the platforms.

This module is what the window knows and does. How it looks is elsewhere: ``shell`` (the frame around the
places), ``editing`` (the steps of a programme), ``showing`` (the Show part), ``widgets`` and ``theme``.
"""

from __future__ import annotations

import math
import sys
import time
import traceback
from base64 import b64decode, b64encode
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QByteArray, QObject, QPoint, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QGuiApplication,
    QKeySequence,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from fivedx_extractor import scene as scene_mod
from fivedx_extractor.cueing import AXES
from fivedx_extractor.manual import GESTURES, MotionEdits, insert_shape
from fivedx_extractor.pipeline import DEFAULT_PROFILE, ExtractionSettings
from fivedx_extractor.signals import derivatives
from fivedx_extractor.soundtrack import FEATURE_RATE, available_decoder
from fivedx_extractor.suggest import SUGGESTABLE
from fivedx_extractor.video import FrameReader
from fivedx_fx import BUILTIN_TYPES, EffectsDocument, effect_type
from fivedx_fx.dmx import DmxOutput
from fivedx_fx.embed import read_effects, write_effects
from fivedx_fx.model import ID_RE, RAW_DMX
from fivedx_fx.patch import ESP32_PLATFORM_UNIVERSE, ESP32_THEATRE_UNIVERSES, Patch, default_limits, load_patch
from fivedx_fx.preflight import PreflightReport, default_patch, preflight

from .. import PRODUCT_NAME, PRODUCT_TITLE, __version__, child_flags, commands, self_command
from ..live import LiveSession, preview_patch
from ..platforms import own_copy
from ..preferences import Preferences
from ..project import PROJECT_SUFFIX, StudioProject
from . import editing, garbage, icons, shell, showing, theme
from .boxes import Box
from .configs import KINDS, ConfigWindow
from .editing import AXIS_HINTS
from .files import open_file, save_file
from .helping import HelpPage, manual
from .interaction import InteractionWindow
from .jobs import JobView
from .platform import PlatformWindow
from .preferring import PreferencesPage
from .server import ServerWindow
from .shell import PLACES, STAGES, PageFrame, Place
from .timeline import Lane, TimelineCanvas, TimelinePanel
from .tools import PartPage, ToolsWindow, fill_part_menu
from .venue import VenueWindow
from .views import LimitsView, PictureView, PlatformView
from .widgets import (
    BAD,
    BUSY,
    GOOD,
    LIVE,
    OFF,
    WARN,
    Card,
    Chip,
    DropHint,
    Elided,
    Finder,
    Header,
    Rail,
    Segmented,
    Switch,
    Tile,
    ValueRow,
    axis_text,
    counted,
    mark_icon,
)

CLASS_COLOURS = {
    "cut": (248, 81, 73, 70),
    "handheld": (139, 148, 158, 45),
    "vehicle": (88, 166, 255, 50),
    "flight": (63, 185, 80, 50),
    "rapid": (210, 153, 34, 60),
}
AUTO_PROCESS_MAX_SAMPLES = 60000        # hand-made motion is re-processed automatically up to this length
UNDO_LIMIT = 200
MEDIA_SUFFIXES = (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".ogv", ".avi")
MEDIA_FILTER = "Video (*.mp4 *.m4v *.mov *.mkv *.webm *.ogv *.avi);;All files (*)"
OPEN_FILTER = ("Video, project, motion file or live session (*.mp4 *.m4v *.mov *.mkv *.webm *.ogv *.avi *.5dx *.motion *.5dlive);;"
               "Video (*.mp4 *.m4v *.mov *.mkv *.webm *.ogv *.avi);;Editor project (*.5dx);;Motion file (*.motion);;"
               "Recorded live session (*.5dlive);;All files (*)")
SESSION_SUFFIX = ".5dlive"
LIVE_CONFIG_FILTER = "Live show configuration (*.toml);;All files (*)"
STREAM_START = "Stream the video to the devices on the network…"
STREAM_STOP = "Stop streaming"
GROUP_MOTION = "Motion"
GROUP_SOUND = "Vibration and sound"
GROUP_FX = "Effects"
SCENE_WORDS = {"rain": "rain", "fog": "fog or smoke", "fire": "fire", "bubbles": "bubbles / underwater", "snow": "snow",
               "forest": "forest", "sea": "sea", "flowers": "flowers", "splash": "splashing water",
               "thunder": "thunder", "explosion": "explosions", "wind": "wind"}
# how the workspace is arranged for a step: (what is above, the share of the upper half, the groups folded away)
ARRANGED: dict[str, tuple[int, float, set[str]]] = {
    "video": (0, 0.62, {GROUP_MOTION, GROUP_FX}),
    "motion": (0, 0.42, {GROUP_FX}),
    "effects": (0, 0.36, {GROUP_MOTION}),
    "check": (1, 0.46, set()),
}
EMPTY_TEXT = "Open a video, or drop one here"


class Worker(QObject):
    progress = Signal(float, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[..., Any]) -> None:
        super().__init__()
        self.fn = fn
        self.cancelled = False

    def run(self) -> None:
        try:
            result = self.fn(lambda f, m: self.progress.emit(f, m), lambda: self.cancelled)
            self.finished.emit(result)
        except Exception as exc:  # noqa: BLE001 - shown to the user
            self.failed.emit("" if self.cancelled else f"{exc}\n\n{traceback.format_exc(limit=3)}")


def _length(seconds: float) -> str:
    """How long something is, as one says it."""
    return f"{seconds:.1f} s" if seconds < 60 else f"{int(seconds // 60)}:{round(seconds % 60):02d} min"


def _sentence(text: str) -> str:
    """A note of the program with a capital letter and a full stop."""
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "!", "?")) else ".")


def _fmt(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:05.2f}"


class StudioWindow(QMainWindow):
    # --- the frame (shell.py)
    rail: Rail
    stack: QStackedWidget
    mode: Segmented
    finder: Finder
    drop_hint: DropHint
    lbl_name: Elided
    lbl_mode: Elided
    lbl_live: Chip
    status_text: Elided
    progress: QProgressBar
    btn_cancel: QPushButton
    btn_running: QPushButton
    btn_find: QPushButton
    btn_menu: QToolButton
    btn_functions: QToolButton
    btn_help: QToolButton
    btn_preferences: QToolButton
    # --- the start page and the workspace (editing.py)
    btn_start_open: QPushButton
    recent_card: Card
    recent_box: QVBoxLayout
    head: Header
    lbl_next: Elided
    btn_open: QPushButton
    btn_analyse: QPushButton
    btn_update: QPushButton
    btn_to_motion: QPushButton
    btn_to_effects: QPushButton
    btn_to_check: QPushButton
    btn_check: QPushButton
    btn_export: QPushButton
    across: QSplitter
    upright: QSplitter
    abreast: QSplitter
    views: QStackedWidget
    picture: PictureView
    view3d: PlatformView
    readout: LimitsView
    chip_motion: Chip
    chip_effects: Chip
    val_summary: QLabel
    table: QTableWidget
    fx_results: QStackedWidget
    btn_as_text: QToolButton
    lbl_check: QLabel
    table_fx: QTableWidget
    lbl_check_notes: QLabel
    txt_check: QPlainTextEdit
    btn_first: QToolButton
    btn_play: QPushButton
    time_label: QLabel
    btn_add_track: QToolButton
    btn_undo: QToolButton
    btn_redo: QToolButton
    btn_snap: QToolButton
    btn_curves: QPushButton
    btn_live: QPushButton
    btn_blackout: QPushButton
    bottom_tabs: QStackedWidget
    timeline_panel: TimelinePanel
    timeline: TimelineCanvas
    plots: Any
    p_trans: Any
    p_rot: Any
    p_util: Any
    curves: dict[str, list[Any]]
    playheads: list[Any]
    regions: list[Any]
    selection: Card
    panels: dict[str, QWidget]
    panel_scroll: QScrollArea
    # the Video step
    lbl_video: QLabel
    lbl_video_facts: QLabel
    btn_attach: QPushButton
    in_proj: Segmented
    in_stereo: Segmented
    in_hfov: QDoubleSpinBox
    row_hfov: ValueRow
    chk_auto: Switch
    chk_scenes: Switch
    in_pid: QSpinBox
    in_rate: QComboBox
    in_width: QSpinBox
    # the Motion step
    lbl_profile: QLabel
    lbl_platform: QLabel
    in_gain: QDoubleSpinBox
    in_axis: dict[str, QDoubleSpinBox]
    in_rot: QDoubleSpinBox
    in_tilt: Switch
    in_maxtilt: QDoubleSpinBox
    in_force: QDoubleSpinBox
    in_hp: QDoubleSpinBox
    in_vib: QDoubleSpinBox
    in_imp: QDoubleSpinBox
    in_fade: QDoubleSpinBox
    gesture_buttons: list[QPushButton]
    # the Effects step
    lbl_fx_summary: QLabel
    effect_tiles: dict[str, Tile]
    lbl_scene: QLabel
    btn_suggest: QPushButton
    lbl_bass: QLabel
    lbl_patch: QLabel
    in_platforms: QLineEdit
    chk_hold: Switch
    in_fire_s: QDoubleSpinBox
    in_fire_level: QDoubleSpinBox
    fixtures: QTableWidget
    nodes: QTableWidget
    lbl_live_status: QLabel
    # the Check step
    export_rows: dict[str, QLabel]
    lbl_exported: QLabel
    btn_server: Tile
    next_tiles: list[Tile]
    # what is selected on the timeline
    insp_title: QLabel
    insp_about: QLabel
    insp_hint: QLabel
    box_cue: QWidget
    cue_start: QDoubleSpinBox
    cue_duration: QDoubleSpinBox
    cue_level: QDoubleSpinBox
    cue_fade_in: QDoubleSpinBox
    cue_fade_out: QDoubleSpinBox
    cue_param: QDoubleSpinBox
    row_cue_param: ValueRow
    cue_param_label: QLabel
    cue_label: QLineEdit
    box_point: QWidget
    pt_time: QDoubleSpinBox
    pt_value: QDoubleSpinBox
    box_track: QWidget
    trk_label: QLineEdit
    trk_enabled: Switch
    trk_param: QDoubleSpinBox
    row_trk_param: ValueRow
    trk_param_label: QLabel
    trk_universe: QSpinBox
    trk_channel: QSpinBox
    row_trk_dmx: QWidget
    btn_trk_scale: QPushButton
    btn_trk_clear: QPushButton
    btn_trk_delete: QPushButton
    box_motion: QWidget
    axis_amount: QDoubleSpinBox
    row_axis_amount: ValueRow
    axis_amount_label: QLabel
    btn_gesture: QToolButton
    box_sound: QWidget
    chk_bass: Switch
    in_bass_cut: QDoubleSpinBox

    def __init__(self) -> None:
        super().__init__()
        self.prefs = Preferences.load()
        self.project = StudioProject()
        self.reader: FrameReader | None = None
        self.current_t = 0.0
        self.playing = False
        self._anchor = (0.0, 0.0)                     # (monotonic time, programme position) of the running playback
        self._thread: QThread | None = None
        self.worker: Worker | None = None
        self._done: Callable[[Any], None] = lambda _r: None
        self._deriv: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
        self.dirty = False
        self.patch: Patch | None = None               # the venue patch (None: sound-only preview when live)
        self.live: LiveSession | None = None
        self.venue: VenueWindow | None = None    # the venue: patch, devices, DMX
        self.interaction: InteractionWindow | None = None   # an interactive show's blocks and wires
        self.server: ServerWindow | None = None   # the Control Server: videos by code, devices, the show
        self.tools: ToolsWindow | None = None    # every function of the command line, with a form
        self.platforms: PlatformWindow | None = None   # the example platforms, and a bench to test one
        self.configs: dict[str, ConfigWindow] = {}     # the settings files as text, one editor per kind
        self.last_export = ""                 # the .motion file exported last (the theatre's page offers it)
        self.live_show: Any = None            # the live show (5dx live run), started from here as its own process
        self.stream_process: Any = None       # the stream server (5dx stream serve), likewise
        self.attached_video: str | None = None    # the video attached to a .motion file for the preview
        self.stream_urls: tuple[str, str] = ("", "")
        self.live_output: Callable[[], DmxOutput | None] = lambda: None   # tests: capture instead of the network
        self.audio_backend = ""
        self.ask: Callable[..., bool] = lambda *what: Box.ask(self, *what)
        self.ask_unsaved: Callable[[str], str] = lambda what: Box.unsaved(self, what)
        self._loading_settings = False
        self._shown_settings: dict[QWidget, tuple[Any, Any]] = {}    # field -> (what it shows, the exact setting)
        self._undo: list[tuple[EffectsDocument, MotionEdits]] = []
        self._redo: list[tuple[EffectsDocument, MotionEdits]] = []
        self._undo_key: tuple[Any, float] = (None, 0.0)
        self._processed_edits: dict[str, Any] = MotionEdits().to_dict()
        self._loading_inspector = False
        self.closing = False                          # the window is on its way out: nothing comes back into it
        self.part = "edit"                            # which part of the window is shown, and which place in it
        self.page = ""
        self.stage = "video"                          # the step the workspace is arranged for
        self.last_place = {"edit": "start", "show": "overview"}
        self.frames: dict[str, PageFrame] = {}        # the places made so far (they are made when first gone to)
        self._folded: dict[str, set[str]] = {k: set(v[2]) for k, v in ARRANGED.items()}
        self._shares: dict[str, list[int]] = {}       # the sizes of the workspace's halves, for each step
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)
        self._reprocess = self._single_shot(450, self._auto_process)
        self._live_sync = self._single_shot(120, self._push_live_document)
        self._check_timer = self._single_shot(800, self.run_preflight)
        self._regenerate = self._single_shot(500, self._auto_regenerate)
        self._monitor = QTimer(self)
        self._monitor.setInterval(200)
        self._monitor.timeout.connect(self._update_monitor)
        self._watch = QTimer(self)                    # what runs beside the window can end by itself: the signs on the rail
        self._watch.setInterval(1000)
        self._watch.timeout.connect(lambda: self._refresh_badges(self._thread is not None))
        self._own_platform()
        self._build_actions()
        self._build()
        self._rebuild_lanes()
        self._refresh_buttons()
        self._refresh_effects_panel()
        self._refresh_live_panel()
        self._load_inspector()
        self._update_title()
        self.go("start")
        self._place_window()
        self._watch.start()
        theme.adopt(self)

    def _single_shot(self, ms: int, slot: Callable[[], object]) -> QTimer:
        t = QTimer(self)
        t.setSingleShot(True)
        t.setInterval(ms)
        t.timeout.connect(slot)
        return t

    def _place_window(self) -> None:
        """Where it was the last time, or as large as is good on this screen."""
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        self.setMinimumSize(min(theme.px(1080), screen.width()), min(theme.px(620), screen.height()))
        if self.prefs.geometry and self.restoreGeometry(QByteArray(b64decode(self.prefs.geometry, validate=False))):
            return
        self.resize(min(theme.px(1480), max(screen.width() - 40, 600)), min(theme.px(930), max(screen.height() - 60, 400)))

    def _own_platform(self) -> None:
        """A new programme is made for the platform chosen in the preferences."""
        if self.prefs.profile and Path(self.prefs.profile).is_file():
            try:
                self.project.load_profile(self.prefs.profile)
            except (ValueError, OSError, KeyError):
                pass

    # ================================================================ actions / menus
    def _action(self, text: str, slot: Callable[..., Any], shortcut: str | QKeySequence.StandardKey | None = None,
                checkable: bool = False, workspace: bool = False) -> QAction:
        """``workspace``: works on the timeline; on the other places of the window its keys belong to them."""
        act = QAction(text, self)
        if workspace:
            self._workspace_actions.append(act)
        if shortcut is not None:
            act.setShortcut(QKeySequence(shortcut))
        act.setCheckable(checkable)
        act.triggered.connect(slot)
        self.addAction(act)
        return act

    def _tool(self, menu: QMenu, text: str, *command: str, **values: Any) -> None:
        """A menu entry that opens a function of the Tools window with its form."""
        menu.addAction(self._action(text, lambda: self.show_function(*command, **values)))

    def _part_menu(self, menu: QMenu, title: str, *parts: str) -> None:
        """A submenu with every function of a part (``5dx <part> …``); filled when it is opened."""
        sub = menu.addMenu(title)
        sub.setProperty("functions", True)
        sub.aboutToShow.connect(lambda: fill_part_menu(sub, parts, lambda *name: self.show_function(*name)))

    def _build_actions(self) -> None:
        self._workspace_actions: list[QAction] = []
        mb = self.menuBar()
        mb.setVisible(self.prefs.menu_bar)
        m = mb.addMenu("&File")
        m.addAction(self._action("New", self.new_project, "Ctrl+N"))
        m.addAction(self._action("Open…  (video, project, .motion file or live session)", self.open_dialog, "Ctrl+O"))
        m.addAction(self._action("Attach video for preview…", self.attach_media_dialog))
        m.addSeparator()
        self.act_save = self._action("Save project", self.save_project, "Ctrl+S")
        m.addAction(self.act_save)
        self.act_save_as = self._action("Save project as…", self.save_project_as, "Ctrl+Shift+S")
        m.addAction(self.act_save_as)
        m.addSeparator()
        m.addAction(self._action("Import effects (.fx.json / .motion)…", self.import_effects_dialog))
        m.addAction(self._action("Export effects (.fx.json)…", self.export_effects_dialog))
        self.act_export = self._action("Export .motion…", self.export_dialog, "Ctrl+E")
        m.addAction(self.act_export)
        m.addSeparator()
        sub = m.addMenu("What is in a file?")
        self._tool(sub, "A video…", "extract", "info")
        self._tool(sub, "A motion file…", "controller", "motion-info")
        self._tool(sub, "The effects of a file…", "fx", "info")
        self._tool(sub, "A recorded live session…", "live", "info")
        self._tool(m, "Make a motion file from a video in one go…", "extract", "generate")
        m.addSeparator()
        m.addAction(self._action("Quit", self.close, QKeySequence.StandardKey.Quit))

        m = mb.addMenu("&Edit")
        self.act_undo = self._action("Undo", self.undo, "Ctrl+Z")
        self.act_redo = self._action("Redo", self.redo, "Ctrl+Shift+Z")
        m.addAction(self.act_undo)
        m.addAction(self.act_redo)
        m.addSeparator()
        m.addAction(self._action("Cut", lambda: self._timeline_key("cut"), "Ctrl+X", workspace=True))
        m.addAction(self._action("Copy", lambda: self._timeline_key("copy"), "Ctrl+C", workspace=True))
        m.addAction(self._action("Paste at playhead", lambda: self._timeline_key("paste"), "Ctrl+V", workspace=True))
        m.addAction(self._action("Duplicate", lambda: self._timeline_key("duplicate"), "Ctrl+D", workspace=True))
        m.addAction(self._action("Delete", lambda: self._timeline_key("delete"), "Del", workspace=True))
        m.addAction(self._action("Select all", lambda: self._timeline_key("all"), "Ctrl+A", workspace=True))

        m = mb.addMenu("&Motion")
        self.act_auto = self._action("Automatic motion from the video", self._auto_motion_toggled, checkable=True)
        self.act_auto.setChecked(True)
        m.addAction(self.act_auto)
        self.menu_gesture = m.addMenu("Insert gesture at playhead")
        for g in GESTURES.values():
            self.menu_gesture.addAction(self._action(f"{g.label}  ({g.axis})", lambda _=False, n=g.name: self.insert_gesture(n)))
        m.addAction(self._action("Remove all manual motion", self.clear_manual_motion))
        m.addSeparator()
        m.addAction(self._action("Update the motion now", self.update_motion, "Ctrl+R"))
        m.addAction(self._action("Analyse the video again without drafting effects", lambda: self.start_analysis()))
        m.addAction(self._action("All settings of the analysis…", self.show_analysis_settings))
        m.addSeparator()
        m.addAction(self._action("Platform examples and test…", self.show_platforms))
        self._tool(m, "Check a motion file against a platform…", "extract", "validate")
        self._tool(m, "Dry run: a motion file on a simulated platform…", "controller", "play-local")

        m = mb.addMenu("E&ffects")
        self.menu_add = m.addMenu("Add effect")
        self._fill_add_menu(self.menu_add)
        m.addAction(self._action("Suggest effects from the video again", self.suggest_effects))
        self.act_scenes = self._action("Look for rain, fog, fire, bubbles, snow and scent scenes when analysing",
                                       self._scenes_toggled, checkable=True)
        self.act_scenes.setChecked(True)
        m.addAction(self.act_scenes)
        m.addSeparator()
        m.addAction(self._action("Bass track from another audio file…", self.bass_from_file_dialog))
        m.addAction(self._action("Check the effects against the venue's limits", self.run_preflight))
        m.addSeparator()
        sub = m.addMenu("Effects in files")
        self._tool(sub, "Check a file's effects against a venue…", "fx", "check")
        self._tool(sub, "Play a file's effects on the devices…", "fx", "play")
        sub.addSeparator()
        self._tool(sub, "Put effects into a motion file…", "fx", "embed")
        self._tool(sub, "Copy the effects out of a motion file…", "fx", "extract")
        self._tool(sub, "Remove the effects from a motion file…", "fx", "strip")

        m = mb.addMenu("&Live")
        m.addAction(self._action("Venue: patch, devices and DMX…", self.show_venue, "Ctrl+Shift+D"))
        m.addAction(self._action("Is the venue ready?…", self.show_venue_ready))
        m.addSeparator()
        m.addAction(self._action("Load venue patch…", self.load_patch_dialog))
        m.addAction(self._action("Use the sound-only preview (no patch)", self.clear_patch))
        self.act_live = self._action("Go live", self.toggle_live, "Ctrl+L", checkable=True)
        m.addAction(self.act_live)
        m.addAction(self._action("Blackout", self.blackout, "Ctrl+B"))
        self._part_menu(m, "Effects and DMX: all functions", "fx")
        m.addSeparator()
        m.addAction(self._action("Live show from a game or a picture…  (live.toml)", self.start_live_show_dialog))
        m.addAction(self._action("Live show: demonstration drive (no game needed)", self.show_demonstration))
        m.addAction(self._action("Live show: demonstration drive in a window of its own", lambda: self.start_live_show(None)))
        self._tool(m, "Live show: choose the game, the platform, the strength…", "live", "run")
        self._tool(m, "Live show: watch what the game sends…", "live", "monitor")
        m.addAction(self._action("Live show: its settings…", lambda: self.show_config("live")))
        self._part_menu(m, "Live show: all functions", "live")
        m.addSeparator()
        m.addAction(self._action("Interactive show: blocks and wires…  (play.toml)", self.show_interaction, "Ctrl+Shift+I"))
        self._tool(m, "Interactive show: run it…", "play", "run")
        self._tool(m, "Interactive show: plug-in for a Godot game…", "play", "addon")
        m.addAction(self._action("Interactive show: its settings…", lambda: self.show_config("play")))
        self._part_menu(m, "Interactive show: all functions", "play")
        m.addSeparator()
        self.act_stream = self._action(STREAM_START, self.toggle_stream)
        m.addAction(self.act_stream)
        self._part_menu(m, "Streaming: all functions", "stream")

        m = mb.addMenu("&Server")
        m.addAction(self._action("Control Server: videos by code, devices, the show…", self.show_server, "Ctrl+Shift+K"))
        m.addAction(self._action("Add the exported programme to the Control Server…", self.send_to_server))
        m.addSeparator()
        sub = m.addMenu("Accounts")
        for text, what in (("List…", "list"), ("Add…", "add"), ("New password…", "passwd"), ("Change the role…", "role"),
                           ("Lock…", "disable"), ("Unlock…", "enable")):
            self._tool(sub, text, "server", "user", what)
        self._tool(m, "Keys for devices…", "server", "device-key")
        self._tool(m, "Back up…", "server", "backup")
        self._tool(m, "Restore a backup…", "server", "restore")
        self._tool(m, "Read a log…", "theatre", "log")
        self._part_menu(m, "Theatre and Control Server: all functions", "theatre", "server")

        m = mb.addMenu("&View")
        m.addAction(self._action("Edit: make a programme", lambda: self.go(self.last_place["edit"]), "Ctrl+1"))
        m.addAction(self._action("Show: run one", lambda: self.go(self.last_place["show"]), "Ctrl+2"))
        m.addSeparator()
        m.addAction(self._action("Play / pause", self.toggle_play, "Space", workspace=True))
        m.addAction(self._action("To the beginning", lambda: self.seek(0.0), "Home", workspace=True))
        m.addAction(self._action("Zoom in", lambda: self.timeline.zoom(1.4), "Ctrl++", workspace=True))
        m.addAction(self._action("Zoom out", lambda: self.timeline.zoom(1 / 1.4), "Ctrl+-", workspace=True))
        m.addAction(self._action("Whole programme", lambda: self.timeline.zoom_fit(), "Ctrl+0", workspace=True))
        m.addAction(self._action("Timeline or curves of the motion", lambda: self.bottom_tabs.setCurrentIndex(1 - self.bottom_tabs.currentIndex()), "C", workspace=True))
        m.addAction(self._action("Fold / unfold the motion lanes", lambda: self.timeline.toggle_group(GROUP_MOTION), "M", workspace=True))
        m.addAction(self._action("Fold / unfold the effect lanes", lambda: self.timeline.toggle_group(GROUP_FX), "E", workspace=True))
        self.act_snap = self._action("Snap", self._toggle_snap, checkable=True)
        self.act_snap.setChecked(True)
        m.addAction(self.act_snap)
        m.addSeparator()
        self.act_menu_bar = self._action("Menu bar", self.show_menu_bar, "Ctrl+M", checkable=True)
        self.act_menu_bar.setChecked(self.prefs.menu_bar)
        m.addAction(self.act_menu_bar)
        m.addAction(self._action("Preferences…", lambda: self.go("preferences"), "Ctrl+,"))

        m = mb.addMenu("&Tools")
        m.addAction(self._action("Find anything…", lambda: self.finder.open(), "Ctrl+K"))
        m.addAction(self._action("All functions…", lambda: self.show_tools().focus_search(), "Ctrl+Shift+F"))
        m.addAction(self._action("Platform examples and test…", self.show_platforms, "Ctrl+Shift+P"))
        sub = m.addMenu("Settings files")
        for kind in KINDS.values():
            sub.addAction(self._action(f"{kind.title}…  ({kind.file})", lambda _=False, n=kind.name: self.show_config(n)))
        m.addSeparator()
        for part in commands.PARTS:
            self._part_menu(m, part.title, part.name)

        m = mb.addMenu("&Help")
        m.addAction(self._action("How to make a programme", self.show_guide))
        m.addAction(self._action("User manual (PDF)", self.open_manual))
        m.addAction(self._action("Keys and mouse on the timeline", self.show_help, "F1"))
        m.addAction(self._action("About", self.show_about))

    def _fill_add_menu(self, menu: QMenu) -> None:
        for et in BUILTIN_TYPES.values():
            act = menu.addAction(f"{et.label}" if et.name != RAW_DMX else "DMX channel (lighting, auxiliaries)")
            act.setToolTip(et.description)
            act.triggered.connect(lambda _=False, n=et.name: self.add_track(n))
        menu.addSeparator()
        menu.addAction("Other effect type…").triggered.connect(self.add_custom_track)

    # ================================================================ the places of the window
    def _build(self) -> None:
        shell.build(self)
        self.work = editing.workspace(self)
        self.start_page = editing.start_page(self)
        self.stack.addWidget(self.start_page)
        self.stack.addWidget(self.work)
        self._refresh_recent()

    def go(self, key: str) -> QWidget:
        """Show a place of the window. The four steps of a programme share the workspace; it is arranged for each."""
        place = PLACES.get(key) or self.frames[key].place
        if key in STAGES:
            self._arrange(key)
            widget: QWidget = self.work
        else:
            widget = self.start_page if key == "start" else self._frame(key)
        if place.part:
            self.part = place.part
            self.last_place[place.part] = key
            self.mode.setCurrentText(place.part)
            self.rail.show_group(place.part)
        self.rail.choose(key)
        for name, b in (("functions", self.btn_functions), ("help", self.btn_help), ("preferences", self.btn_preferences)):
            b.setChecked(key == name)
        self.page = key
        self.stack.setCurrentWidget(widget)
        for act in self._workspace_actions:             # (their keys are letters, Space and Del: elsewhere they mean something else)
            act.setEnabled(key in STAGES)
        self._refresh_buttons(busy=self._thread is not None)
        frame = self.frames.get(key)
        own = frame is not None and not frame.detached and hasattr(frame.widget, "save_to")
        for act in (self.act_save, self.act_save_as):       # Ctrl+S is the page's own where the page is a file
            act.setEnabled(not own)
        if frame is not None and frame.detached:
            frame.raise_window()
        return widget

    def go_back(self) -> None:
        """From the preferences, the help or a settings file to where one was."""
        self.go(self.last_place[self.part])

    def _frame(self, key: str) -> PageFrame:
        """The place, made when it is first wanted."""
        if key not in self.frames:
            make: dict[str, Callable[[], QWidget]] = {
                "blocks": self._make_interaction, "venue": self._make_venue, "theatre": self._make_server,
                "platforms": self._make_platforms, "functions": self._make_tools,
                "overview": lambda: showing.Overview(self), "live": lambda: showing.LivePage(self),
                "interactive": lambda: showing.InteractivePage(self), "stream": lambda: showing.StreamPage(self),
                "preferences": lambda: PreferencesPage(self), "help": lambda: HelpPage(self),
            }
            self._embed(PLACES[key], make[key]())
        return self.frames[key]

    def _embed(self, place: Place, widget: QWidget) -> None:
        frame = PageFrame(self, place, widget)
        self.frames[place.key] = frame
        self.stack.addWidget(frame)
        theme.adopt(frame)

    def _make_venue(self) -> QWidget:
        self.venue = VenueWindow(self)
        return self.venue

    def _make_interaction(self) -> QWidget:
        self.interaction = InteractionWindow(self)
        return self.interaction

    def _make_server(self) -> QWidget:
        self.server = ServerWindow(self)
        return self.server

    def _make_platforms(self) -> QWidget:
        self.platforms = PlatformWindow(self)
        return self.platforms

    def _make_tools(self) -> QWidget:
        self.tools = ToolsWindow(self)
        self.tools.running_changed.connect(self._show_running)
        return self.tools

    def _arrange(self, stage: str) -> None:
        """The workspace for a step: what is above the timeline, how much room it gets, which lanes are folded away."""
        if stage != self.stage or not self._shares:
            if self.stack.currentWidget() is self.work:
                self._folded[self.stage] = set(self.timeline.collapsed)
                self._shares[self.stage] = self.upright.sizes()
            self.stage = stage
            above, share, _folded = ARRANGED[stage]
            self.views.setCurrentIndex(above)
            height = max(self.upright.height(), theme.px(500))
            self.upright.setSizes(self._shares.get(stage) or [round(height * share), round(height * (1 - share))])
            self._shares.setdefault(stage, self.upright.sizes())
            self.timeline.fold(self._folded[stage])
            self.panel_scroll.verticalScrollBar().setValue(0)
        for name, panel in self.panels.items():
            panel.setVisible(name == stage)

    # ---------------------------------------------------------------- files dropped on the window, recent files
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile() and self._thread is None:
            event.acceptProposedAction()
            self.drop_hint.cover()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self.drop_hint.hide()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self.drop_hint.hide()
        path = event.mimeData().urls()[0].toLocalFile()
        event.acceptProposedAction()
        QTimer.singleShot(0, lambda: self.open_path(path))      # (a question may follow: not while the other program waits)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.finder.hide()

    def _remember(self, path: str | Path) -> None:
        self.prefs.remember(path)
        self.prefs.save()
        self._refresh_recent()

    def clear_recent(self) -> None:
        self.prefs.recent = []
        self.prefs.save()
        self._refresh_recent()

    def _refresh_recent(self) -> None:
        while self.recent_box.count():
            item = self.recent_box.takeAt(0)
            if item is not None and item.widget() is not None:
                item.widget().deleteLater()  # type: ignore[union-attr]
        files = self.prefs.recent_files()
        for path in files[:6]:
            self.recent_box.addWidget(editing.recent_row(self, path))
        self.recent_card.setVisible(bool(files))

    # ================================================================ small state helpers
    def _update_title(self) -> None:
        self.setWindowTitle(f"{self.project.title()}{' *' if self.dirty else ''}  —  {PRODUCT_TITLE} {__version__}")
        self.lbl_name.setText(self.project.title() if self.project.mode != "empty" else PRODUCT_TITLE)
        self.lbl_mode.setText(self._mode_text())

    def _set_dirty(self, dirty: bool = True) -> None:
        if dirty != self.dirty:
            self.dirty = dirty
            self._update_title()

    def _mode_text(self) -> str:
        kind = {"empty": "no programme", "video": "video project", "motion": "effects on an existing .motion"}[self.project.mode]
        return kind + (" · changed" if self.dirty and self.project.mode != "empty" else "")

    def _duration(self) -> float:
        return self.project.duration_s

    def _motion(self) -> np.ndarray | None:
        return self.project.motion

    def _platform_ids(self) -> list[str]:
        return list(self.project.platform_ids)

    def _refresh_buttons(self, busy: bool = False) -> None:
        p = self.project
        ex = p.extraction
        video = p.mode == "video"
        analysed = video and ex.raw is not None
        ready = analysed or p.mode == "motion"
        self.btn_open.setEnabled(not busy)
        self.btn_start_open.setEnabled(not busy)
        self.btn_analyse.setEnabled(not busy and video)
        self.btn_update.setEnabled(not busy and video)
        for b in (self.btn_to_effects, self.btn_to_check, self.btn_check, self.btn_export, self.act_export):
            b.setEnabled(not busy and ready)
        self.btn_play.setEnabled(not busy and p.mode != "empty")
        self.btn_add_track.setEnabled(not busy and p.mode != "empty")
        for tile in self.effect_tiles.values():
            tile.setEnabled(not busy and p.mode != "empty")
        for g in self.gesture_buttons:
            g.setEnabled(not busy and video)
        self.lbl_mode.setText(self._mode_text())
        # what the step's heading offers: one filled button, the thing to do next
        stage = self.stage
        self.btn_open.setVisible(stage == "video")
        self.btn_open.setText("Open another…" if p.mode != "empty" else "Open…")
        self.btn_analyse.setVisible(stage == "video" and p.mode != "motion")
        self.btn_analyse.setText("Analyse again" if analysed else "Analyse the video")
        self.btn_to_motion.setVisible(stage == "video" and analysed)
        self.btn_update.setVisible(stage == "motion" and analysed)
        self.btn_to_effects.setVisible((stage == "motion" and ready) or (stage == "video" and p.mode == "motion"))
        self.btn_to_check.setVisible(stage == "effects" and ready)
        self.btn_check.setVisible(stage == "check")
        self.btn_export.setVisible(stage == "check")
        devices = stage in ("effects", "check") or self.live is not None        # what belongs to the effects, where they are at hand
        self.btn_add_track.setVisible(stage in ("effects", "check"))
        self.btn_live.setVisible(devices)
        self.btn_blackout.setVisible(self.live is not None)
        role = "" if analysed else "primary"
        if self.btn_analyse.objectName() != role:       # analysed: going on is the thing to do, not doing it again
            self.btn_analyse.setObjectName(role)
            icons.put(self.btn_analyse, "wand-sparkles")
            self.btn_analyse.style().unpolish(self.btn_analyse)
            self.btn_analyse.style().polish(self.btn_analyse)
        self.head.title.setText(PLACES[stage].text if stage != "check" else "Check and export")
        self.lbl_next.setText(self._next_step(busy))
        on_stage = self.page in STAGES
        self.act_undo.setEnabled(bool(self._undo) and on_stage)
        self.act_redo.setEnabled(bool(self._redo) and on_stage)
        self.btn_undo.setEnabled(bool(self._undo))
        self.btn_redo.setEnabled(bool(self._redo))
        self._refresh_facts()
        self._refresh_badges(busy)

    def _next_step(self, busy: bool) -> str:
        """What to do now, in the heading of the step."""
        p = self.project
        if busy:
            return "Working… the progress is shown below."
        if p.mode == "empty":
            return "Open a video first."
        if p.mode == "motion":
            return {"video": "A finished .motion file: its motion is fixed. Attach its video to see the picture; add or change effects.",
                    "motion": "The motion of this file is fixed. Open the video itself to make it anew.",
                    "effects": "The motion of this file is fixed. Add or change effects on the timeline, then check and export.",
                    "check": "The effects against the venue's limits; the motion is taken over as it is."}[self.stage]
        if p.extraction.raw is None:
            return ("Look whether the format on the right is right, then analyse the video." if self.stage == "video"
                    else "Not analysed yet: go to Video and analyse it first - or draw on the timeline and update the motion.")
        return {"video": "Analysed. Go on with the motion, or change something on the right and analyse again.",
                "motion": "Edit on the timeline: draw on an axis, click a lane for its options. The strength is on the right.",
                "effects": "Edit on the timeline: move and stretch cues, click a lane for its options. New effects are on the right.",
                "check": "Red marks on the timeline show what a limit will shorten. Then export one .motion file with everything."}[self.stage]

    def _refresh_facts(self) -> None:
        """What is open, and for which platform."""
        p = self.project
        v = p.extraction.video
        self.btn_attach.setVisible(p.mode == "motion")
        if p.mode == "empty":
            self.lbl_video.setText("No video")
            self.lbl_video_facts.setText("mp4, m4v, mov, mkv, webm, ogv, avi · flat, 180° or 360° · mono or stereo")
        elif v is not None:
            self.lbl_video.setText(Path(v.path).name)
            self.lbl_video_facts.setText(f"{v.width} × {v.height} · {v.fps:.4g} pictures a second · {_length(v.duration_s)}")
            self.lbl_video_facts.setToolTip(f"{v.path}\nSHA-256 {v.sha256}")
        else:
            self.lbl_video.setText(p.title())
            attached = f" · picture from {Path(self.attached_video).name}" if self.attached_video and self.reader is not None else ""
            self.lbl_video_facts.setText(f"a finished motion file · {_length(self._duration())}{attached}")
        profile = p.extraction.profile
        self.lbl_profile.setText(profile.name or Path(p.profile_path or DEFAULT_PROFILE).stem)
        self.lbl_profile.setToolTip(str(p.profile_path or DEFAULT_PROFILE))
        lim = profile.limits
        axes = [a for k, a in enumerate(AXES) if profile.geometry.dof_mask[k]]
        heave = min(abs(float(lim.position_min[2])), abs(float(lim.position_max[2]))) * 1000
        tilt = math.degrees(min(abs(float(lim.position_min[3])), abs(float(lim.position_max[3]))))
        self.lbl_platform.setText(f"{profile.geometry.legs} actuators · " + (", ".join(axes) if len(axes) < 6 else "six axes")
                                  + f" · ±{heave:.0f} mm, ±{tilt:.0f}° · {Path(p.profile_path or DEFAULT_PROFILE).name}")
        doc = p.effects
        rep = p.extraction.report
        motion = ("nothing yet" if p.mode == "empty" else "from the file, as it is" if p.mode == "motion" else "not worked out yet" if p.extraction.raw is None else
                  "changed since the check" if rep is None or self._motion_stale() else f"inside the limits of {rep.profile}" if rep.passed else "OUTSIDE the platform's limits")
        self.export_rows["motion"].setText(motion)
        shakes = next((t for t in doc.tracks if t.type == "vibration" and not t.is_empty()), None)
        self.export_rows["sound"].setText(" + ".join(x for x in ("seat vibration" if shakes else "", f"bass track, {_length(doc.bass.duration_s)}" if doc.bass is not None else "") if x) or "none")
        names = [t.label or effect_type(t.type).label for t in doc.tracks if t.type != "vibration" and not t.is_empty() and t.enabled]
        self.export_rows["effects"].setText(", ".join(names) if names else "none: motion only")
        for tile in self.next_tiles:
            tile.setEnabled(tile is self.btn_server or bool(self.last_export))
        self.lbl_exported.setText(f"Exported: {Path(self.last_export).name}" if self.last_export else "Export it first: one .motion file with everything.")
        self.lbl_exported.setToolTip(self.last_export)

    def _refresh_badges(self, busy: bool = False) -> None:
        """How each step stands, on the rail."""
        p = self.project
        rep = p.extraction.report
        analysed = p.mode == "video" and p.extraction.raw is not None
        stale = self._motion_stale() if p.mode == "video" else False
        fx = any(not t.is_empty() for t in p.effects.tracks)
        states = {
            "video": BUSY if busy else GOOD if analysed or p.mode == "motion" else "",
            "motion": "" if not analysed else BAD if rep is not None and not rep.passed and not stale else GOOD if rep is not None and rep.passed and not stale else BUSY,
            "effects": WARN if self.timeline.held and any(self.timeline.held.values()) else GOOD if fx else "",
            "check": GOOD if self.last_export and not self.dirty and p.mode != "empty" else "",
            "live": LIVE if self._runs("live") else "", "interactive": LIVE if self._runs("play") else "",
            "stream": LIVE if self.streaming() else "", "venue": LIVE if self.live is not None else "",
            "theatre": GOOD if self.server is not None and self.server.up() else "",
        }
        for key, state in states.items():
            self.rail.buttons[key].set_badge(state)

    def _runs(self, part: str) -> bool:
        """Whether a function of this part is running (started here)."""
        if part == "live" and self.live_show is not None and self.live_show.poll() is None:
            return True
        return self.tools is not None and any(view.command.id[0] == part and view.command.runs for view in self.tools.running_views())

    # ================================================================ settings of the analysis and the motion
    def _apply_settings(self) -> None:
        def value(field: QSpinBox | QDoubleSpinBox | QComboBox) -> Any:
            """What a field says - or, untouched since a file filled it, the exact setting: the field may round it."""
            now = field.currentText() if isinstance(field, QComboBox) else field.value()
            shown, exact = self._shown_settings.get(field, (None, None))
            return exact if shown is not None and now == shown else now

        s = self.project.extraction.settings
        s.programme_id = value(self.in_pid)
        s.sample_rate_hz = float(value(self.in_rate))
        s.hfov_deg = value(self.in_hfov)
        s.analysis.max_width = value(self.in_width)
        c = s.cueing
        c.global_gain = value(self.in_gain)
        c.axis_gains = {a: value(self.in_axis[a]) for a in AXES}
        c.rotation_gain = value(self.in_rot)
        c.peak_specific_force = value(self.in_force)
        c.tilt_coordination = self.in_tilt.isChecked()
        c.max_tilt_deg = value(self.in_maxtilt)
        c.translation_hp_hz = value(self.in_hp)
        c.vibration_gain = value(self.in_vib)
        c.impact_gain = value(self.in_imp)
        c.fade_s = value(self.in_fade)
        ex = self.project.extraction
        if ex.video is not None:
            v = ex.video
            if (self.in_proj.currentText(), self.in_stereo.currentText()) != (v.projection, v.stereo) or v.hfov_deg != s.hfov_deg:
                ex.apply_format(self.in_proj.currentText(), self.in_stereo.currentText(), s.hfov_deg)
                if self.reader:
                    self.reader.stereo = self.in_stereo.currentText()

    def _settings_to_widgets(self) -> None:
        s = self.project.extraction.settings
        c = s.cueing
        self._loading_settings = True              # filling the form is not a change made by the user
        try:
            fields: list[tuple[QSpinBox | QDoubleSpinBox, Any]] = [
                (self.in_pid, s.programme_id), (self.in_hfov, s.hfov_deg), (self.in_width, s.analysis.max_width),
                (self.in_gain, c.global_gain), *((self.in_axis[a], c.axis_gains[a]) for a in AXES), (self.in_rot, c.rotation_gain),
                (self.in_force, c.peak_specific_force), (self.in_maxtilt, c.max_tilt_deg), (self.in_hp, c.translation_hp_hz),
                (self.in_vib, c.vibration_gain), (self.in_imp, c.impact_gain), (self.in_fade, c.fade_s)]
            for field, exact in fields:
                field.setValue(exact)
                self._shown_settings[field] = (field.value(), exact)
            self.in_rate.setCurrentText(f"{s.sample_rate_hz:g}")
            self._shown_settings[self.in_rate] = (self.in_rate.currentText(), s.sample_rate_hz)
            self.in_tilt.setChecked(c.tilt_coordination)
        finally:
            self._loading_settings = False

    def _motion_setting_changed(self) -> None:
        """A number that shapes the automatic motion was changed: the motion follows by itself."""
        if self._loading_settings or self.project.mode != "video" or self.project.extraction.raw is None:
            return
        self._set_dirty()
        self._regenerate.start()

    def _auto_regenerate(self) -> None:
        p = self.project
        if p.mode != "video" or p.extraction.raw is None:
            return
        if self._thread is not None:               # an analysis is running: try again after it
            self._regenerate.start()
            return
        if len(p.extraction.raw) > AUTO_PROCESS_MAX_SAMPLES:
            self.status_text.setText("Setting changed: a long programme - Update the motion (Ctrl+R) to see the result")
            return
        self.update_motion()

    def update_motion(self) -> None:
        """Generate the motion again from the analysis with the current settings and apply the platform's limits."""
        p = self.project
        if p.mode != "video" or self._thread is not None:
            return
        if p.extraction.analysis is None and self.act_auto.isChecked():
            self.status_text.setText("Analyse the video first (Video ▸ Analyse)")
            return
        if self._guarded(self.do_generate) and self._guarded(self.do_process):
            self._load_inspector()
            self.status_text.setText("Motion updated. Check says whether it is inside the platform's limits")

    # ================================================================ opening / saving
    def _guarded(self, fn: Callable[[], None]) -> bool:
        try:
            self._apply_settings()
            fn()
            return True
        except Exception as exc:  # noqa: BLE001 - user-facing error dialog
            Box.tell(self, "That did not work", str(exc))
            return False
        finally:
            self._refresh_buttons()

    def _may_discard(self) -> bool:
        """Nothing is lost: there is nothing to save, it was saved now, or it may go."""
        if not self.dirty:
            return True
        answer = self.ask_unsaved("This programme")
        return self.save_project() if answer == "save" else answer == "discard"

    def _reset_view(self) -> None:
        """After the project object changed: every panel follows."""
        if self.playing:
            self.toggle_play()
        self._undo, self._redo = [], []
        self._processed_edits = self.project.edits.to_dict()
        self._deriv = None
        self.view3d.set_profile(self.project.extraction.profile)
        self._settings_to_widgets()
        self.chk_bass.blockSignals(True)
        self.in_bass_cut.blockSignals(True)
        self.chk_bass.setChecked(self.project.bass_wanted)
        self.in_bass_cut.setValue(self.project.bass_cutoff_hz)
        self.chk_bass.blockSignals(False)
        self.in_bass_cut.blockSignals(False)
        self.in_platforms.setText(", ".join(self.project.platform_ids))
        self.project.detect_scenes = self.chk_scenes.isChecked()      # the choice belongs to the window, not to one project
        self.table.setRowCount(0)
        self.val_summary.setText("Not checked yet.")
        self.txt_check.clear()
        self.table_fx.setRowCount(0)
        self.lbl_check.setText("Not checked yet.")
        self.lbl_check_notes.hide()
        self.chip_motion.set("not checked", OFF)
        self.chip_effects.set("not checked", OFF)
        self.last_export = ""
        self.timeline.set_held({})
        self._clear_plots()
        self._plot(self._motion())
        self._rebuild_lanes()
        self._push_reference()
        self._refresh_effects_panel()
        self._refresh_buttons()
        self._set_dirty(False)
        self._update_title()
        self.seek(0.0)

    def new_project(self) -> None:
        if not self._may_discard():
            return
        self._close_reader()
        self.project = StudioProject()
        self._own_platform()
        self.attached_video = None
        self.picture.clear(EMPTY_TEXT)
        self._reset_view()
        self.status_text.setText("Ready")
        self.go("start")

    def _close_reader(self) -> None:
        if self.reader:
            self.reader.close()
        self.reader = None

    def open_dialog(self) -> None:
        path = open_file(self, "Open a video, a project, a .motion file or a live session", "",
                                              OPEN_FILTER)
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> None:
        """Whatever the file is: a project, a finished .motion file, a recorded live session, or else a video."""
        suffix = Path(path).suffix.lower()
        if suffix == PROJECT_SUFFIX:
            self.open_project(path)
        elif suffix == ".motion":
            self.open_motion(path)
        elif suffix == SESSION_SUFFIX:
            self.open_session(path)
        else:
            self.open_video(path)

    # ================================================================ live sessions and the live show
    def session_choice(self, target: Path) -> str:
        """A programme of this session exists already: "open" it, "make" it again, or "cancel"."""
        text = (f"{target.name} was already made of this session.\n\nOpen it as it is (with the changes made to its effects since), or "
                "make it again from the recording? Making it again replaces the file.")
        return Box.choose(self, "There is a programme of this session", text,
                          (("", "Cancel", ""), ("make", "Make it again", "danger"), ("open", "Open it", "primary"))) or "cancel"

    def session_video(self) -> str | None:
        """The video the programme is for: a path, "" for none, None to cancel."""
        text = (
            "A programme for the theatre belongs to a video: the Control Server accepts a motion file only together "
            "with the video it was made for. If the session was recorded on video (a screen or 360° capture made at "
            "the same time), choose it - the programme is made for that video and gets its length; where the video "
            "begins in the session is found by comparing the picture with the recording.\n\n"
            "Without a video the programme can be looked at, edited and tried here, but not published.")
        answer = Box.choose(self, "Is there a video of this session?", text,
                            (("", "Cancel", ""), ("none", "No video", ""), ("choose", "Choose the video…", "primary")))
        if answer != "choose":
            return "" if answer == "none" else None
        return open_file(self, "Video of the session", "", MEDIA_FILTER) or None

    def open_session(self, path: str) -> None:
        """A recorded live session becomes a programme: motion with the offline cueing for the platform
        chosen in the Motion step, the session's effects as tracks, the shakers' sound as bass track -
        written next to the session as a .motion file, which is then opened like any other."""
        if not self._may_discard():
            return
        target = Path(path).with_suffix(".motion")
        if target.exists():
            choice = self.session_choice(target)
            if choice == "cancel":
                return
            if choice == "open":
                self.dirty = False
                self.open_motion(str(target))
                return
        try:
            self._apply_settings()
        except Exception as exc:  # noqa: BLE001 - user-facing error dialog
            Box.tell(self, "That did not work", str(exc))
            return
        video = self.session_video()
        if video is None:
            return
        profile = self.project.extraction.profile
        programme_id = self.project.extraction.settings.programme_id

        def work(progress: Callable[[float, str], None], _cancelled: Callable[[], bool]) -> Any:
            from fivedx_live.convert import ConvertOptions, convert_session, find_offset
            from fivedx_live.session import Session

            session = Session.load(path)
            options = ConvertOptions(profile=profile, programme_id=programme_id)
            note = "no video: it cannot be published like this"
            if video:
                progress(0.05, f"looking for where {Path(video).name} belongs in the session")
                offset, confidence = find_offset(session, video, progress=lambda f, m: progress(0.05 + 0.5 * f, m))
                if confidence >= 0.4:
                    note = f"for {Path(video).name}, which begins at second {offset:.2f} of the session"
                else:
                    offset = 0.0
                    note = (f"for {Path(video).name} — where it begins in the session could NOT be found, it was taken to "
                            "begin with the session ('5dx live convert --offset' sets it)")
                options.video, options.video_offset_s = video, offset
            return convert_session(session, target, options, lambda f, m: progress(0.55 + 0.45 * f, m)), note

        def done(outcome: Any) -> None:
            result, note = outcome
            self.dirty = False
            self.open_motion(str(target))
            if video:
                self.attach_media(video)
            self.status_text.setText(
                f"{target.name}: made of the live session for {profile.platform_id}, {note} — {result.duration_s:.1f} s, "
                + (", ".join(result.effects) if result.effects else "no effects")
                + (", bass track" if result.bass else "") + ". Change the effects on the timeline, then Check and Export.")

        self._run_async(work, done, f"Making a programme of {Path(path).name}")

    def live_show_command(self, config: str | None) -> list[str]:
        """The live show runs as a process of its own: its control loop must not wait for this window."""
        base = [*self_command(), "live", "run", "--window"]
        return [*base, "-c", config] if config else [*base, "--source", "demo"]

    def show_demonstration(self) -> None:
        """A made-up drive on a simulated platform, on the page Live."""
        self.go("live")
        page = self.frames["live"].widget
        assert isinstance(page, showing.LivePage)
        page.demonstrate()

    def start_live_show_dialog(self) -> None:
        path = open_file(self, "Configuration of the live show (live.toml)", "", LIVE_CONFIG_FILTER)
        if path:
            self.start_live_show(path)

    def start_live_show(self, config: str | None) -> None:
        import subprocess

        try:
            self.live_show = subprocess.Popen(self.live_show_command(config), creationflags=child_flags())
        except OSError as exc:
            Box.tell(self, "The live show did not start", str(exc))
            return
        self.status_text.setText("Live show started in a window of its own" + (f" ({Path(config).name})" if config else
                                 " (demonstration drive)") + ". Live ▸ Live show: all functions has what else it can do.")

    # ------------------------------------------------------------------ the video for devices on the network
    def streaming(self) -> bool:
        return self.stream_process is not None and self.stream_process.poll() is None

    def stream_source(self) -> str | None:
        """The video that is open here: a project's own, or the one attached to a .motion file for the preview."""
        if self.project.video is not None:
            return str(self.project.video.path)
        return self.attached_video if self.reader is not None else None

    def stream_command(self, video: str, port: int, key: str) -> list[str]:
        """The stream server runs as a process of its own: it goes on while this window analyses or exports."""
        return [*self_command(), "stream", "serve", video,
                "--projection", self.in_proj.currentText(), "--stereo", self.in_stereo.currentText(), "--port", str(port),
                "--key", key, "--quiet"]

    def toggle_stream(self) -> None:
        if self.streaming():
            self.stop_stream()
            self.status_text.setText("The stream has ended.")
            return
        video = self.stream_source()
        if video is None:
            Box.tell(self, "No video to stream", "Open a video first (or attach one to the programme: File ▸ Attach video for "
                                                 "preview…). That video is then offered to the devices on the network.", "info")
            return
        self.start_stream(video)
        if self.stream_process is not None:
            viewers, operator = self.stream_urls
            Box.tell(
                self, f"{Path(video).name} is offered on this network",
                f"Viewers open, in any browser:\n{viewers}\n\nThe operator's page - play, pause, jump, who is watching:\n{operator}\n\n"
                "Everybody who has the first page open sees the video at the same moment. '5dx stream check' says whether "
                "browsers play this file as it is, and how many viewers a network carries; docs/STREAMING.md has the rest.\n\n"
                "Live ▸ Stop streaming ends it; so does closing this window.", "good")

    def start_stream(self, video: str, port: int = 0) -> None:
        import secrets
        import socket
        import subprocess

        from fivedx_stream.server import local_addresses

        if not port:
            for candidate in (8080, 8081, 8082, 8088, 0):         # the usual one, or the next that is free
                with socket.socket() as probe:
                    try:
                        probe.bind(("0.0.0.0", candidate))
                    except OSError:
                        continue
                    port = int(probe.getsockname()[1])
                    break
        key = secrets.token_urlsafe(6)
        try:
            self.stream_process = subprocess.Popen(self.stream_command(video, port, key), creationflags=child_flags())
        except OSError as exc:
            Box.tell(self, "The stream did not start", str(exc))
            self.stream_process = None
            return
        base = f"http://{local_addresses()[0]}:{port}"
        self.stream_urls = (f"{base}/", f"{base}/control?key={key}")
        self.act_stream.setText(STREAM_STOP)
        self.status_text.setText(f"Streaming {Path(video).name}: viewers open {base}/ — operator: {base}/control?key={key}")
        self._refresh_badges(self._thread is not None)

    def stop_stream(self) -> None:
        proc, self.stream_process = self.stream_process, None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(3.0)
            except Exception:  # noqa: BLE001 - it is asked to end; if it does not, it is ended
                proc.kill()
        self.act_stream.setText(STREAM_START)
        self._refresh_badges(self._thread is not None)

    def open_video(self, path: str) -> None:
        if not self._may_discard():
            return

        def fn(progress: Callable[[float, str], None], _cancel: Callable[[], bool]) -> Any:
            progress(0.1, "reading metadata and computing SHA-256")
            self._apply_settings_safely()
            self.project.open_video(path)
            return self.project.extraction.video

        self._run_async(fn, self._video_opened, "Opening video")

    def _apply_settings_safely(self) -> None:
        s = self.project.extraction.settings
        s.projection = s.stereo = None           # a new video: guess its format again

    def _video_opened(self, info: Any) -> None:
        self.in_proj.setCurrentText(info.projection)
        self.in_stereo.setCurrentText(info.stereo)
        self._close_reader()
        self.reader = FrameReader(info.path, info.stereo)
        self._reset_view()
        self._remember(info.path)
        self.go("video")
        self.status_text.setText(
            f"{Path(info.path).name}: {info.width}×{info.height} @ {info.fps:.2f} fps, {info.duration_s:.2f} s — "
            f"format guessed as {info.projection}/{info.stereo} (check it), SHA-256 {info.sha256[:12]}…"
        )

    def open_motion(self, path: str) -> None:
        if not self._may_discard():
            return
        if self._guarded(lambda: self.project.open_motion(path)):
            self._close_reader()
            self.attached_video = None
            self.picture.clear(f"{Path(path).name}\nThe motion of the file. Attach its video to see the picture here.")
            self._reset_view()
            self._remember(path)
            self.go("effects")
            n = len(self.project.effects.tracks)
            self.status_text.setText(f"{Path(path).name}: {self._duration():.2f} s, " + (counted(n, "effect lane") if n else "motion only — add effects on the timeline"))

    def attach_media_dialog(self) -> None:
        if self.project.mode == "empty":
            return
        path = open_file(self, "Video for preview", "", MEDIA_FILTER)
        if path:
            self.attach_media(path)

    def attach_media(self, path: str) -> None:
        """Picture and waveform for a .motion project (the motion itself stays as it is)."""
        def work() -> None:
            self._close_reader()
            self.reader = FrameReader(path, "mono")
            self.attached_video = path
            self.project.read_soundtrack(path, rebuild_bass=False)

        if self._guarded(work):
            self._rebuild_lanes()
            self._push_reference()
            self._refresh_effects_panel()
            self._refresh_buttons()
            self.seek(self.current_t)

    def open_project(self, path: str) -> None:
        if not self._may_discard():
            return

        def fn(progress: Callable[[float, str], None], cancel: Callable[[], bool]) -> Any:
            progress(0.1, "opening the project and checking its video")
            project = StudioProject.load(path)
            progress(0.6, "rebuilding the motion")
            project.restore_motion()
            if project.mode == "video":
                progress(0.8, "reading the sound track")
                project.read_soundtrack(rebuild_bass=False, cancel=cancel)
            return project

        self._run_async(fn, self._project_opened, "Opening project")

    def _project_opened(self, project: StudioProject) -> None:
        self.project = project
        self._close_reader()
        info = project.extraction.video
        if info is not None:
            self.in_proj.setCurrentText(info.projection)
            self.in_stereo.setCurrentText(info.stereo)
            self.reader = FrameReader(info.path, info.stereo)
        else:
            self.picture.clear(f"{project.title()}\nAttach a video to see the picture here.")
        self.act_auto.setChecked(project.automatic_motion)
        if project.patch_path and Path(project.patch_path).is_file():
            try:
                self.patch = load_patch(project.patch_path)
            except (ValueError, OSError):
                self.patch = None
        self._reset_view()
        self._refresh_live_panel()
        if project.path is not None:
            self._remember(project.path)
        self.go("effects" if project.mode == "motion" else "motion" if project.extraction.raw is not None else "video")
        self.status_text.setText(f"Opened {project.title()}")

    def save_project(self) -> bool:
        if self.project.mode == "empty":
            return False
        if self.project.path is None:
            return self.save_project_as()
        return self._save_to(str(self.project.path))

    def save_project_as(self) -> bool:
        if self.project.mode == "empty":
            return False
        source = self.project.motion_path or (Path(self.project.extraction.video.path) if self.project.extraction.video else Path("programme"))
        path = save_file(self, "Save project", str(source.with_suffix(PROJECT_SUFFIX)), f"Editor project (*{PROJECT_SUFFIX})")
        return bool(path) and self._save_to(path)

    def _save_to(self, path: str) -> bool:
        def work() -> None:
            self._apply_settings()
            saved = self.project.save(path)
            self._remember(saved)
            self.status_text.setText(f"Saved {saved}")

        ok = self._guarded(work)
        if ok:
            self._set_dirty(False)
            self._update_title()
        return ok

    def import_effects_dialog(self) -> None:
        if self.project.mode == "empty":
            return
        path = open_file(self, "Import effects", "", "Effects (*.fx.json *.json *.motion);;All files (*)")
        if path:
            self._guarded(lambda: self.import_effects(path))

    def import_effects(self, path: str) -> None:
        doc = read_effects(path)
        if doc is None:
            raise ValueError(f"{Path(path).name} has no effects (motion only)")
        self._push_undo()
        doc.duration_s = self._duration()
        if doc.bass is None:
            doc.bass = self.project.effects.bass
        self.project.effects = doc
        self._rebuild_lanes()
        self._on_edited()
        self.status_text.setText(f"Imported {counted(len(doc.tracks), 'effect lane')} from {Path(path).name}")

    def export_effects_dialog(self) -> None:
        doc = self.project.effects_for_export()
        if doc is None:
            Box.tell(self, "Nothing to export", "This programme has no effects.", "info")
            return
        base = self.project.motion_path or Path(self.project.extraction.video.path if self.project.extraction.video else "programme")
        path = save_file(self, "Export effects", str(base.with_suffix(".fx.json")), "Effects (*.fx.json)")
        if path:
            self._guarded(lambda: write_effects(path, doc))

    # ================================================================ workflow stages
    def start_analysis(self, then: Callable[[], None] | None = None) -> None:
        try:
            self._apply_settings()
        except ValueError as exc:
            Box.tell(self, "That did not work", str(exc))
            return

        def done(_result: Any) -> None:
            self._analysed()
            if then is not None:
                then()

        self.project.detect_scenes = self.chk_scenes.isChecked()
        self._run_async(self._analysis, done, "Analysing video", stoppable=True)

    def _analysis(self, progress: Callable[[float, str], None], stopped: Callable[[], bool]) -> None:
        """The analysis; stopped half-way it leaves everything as it was."""
        p = self.project
        before = dict(vars(p)), dict(vars(p.extraction))
        p.analyse(progress, stopped)
        if stopped():
            vars(p).update(before[0])
            vars(p.extraction).update(before[1])

    def _analysed(self) -> None:
        a = self.project.extraction.analysis
        if a is not None:
            sound = "sound track read" if self.project.soundtrack is not None else (self.project.soundtrack_note or "no sound track")
            scenes = "scenes looked for" if self.project.scene is not None else (self.project.scene_note or "scenes not looked for")
            self.status_text.setText(
                f"Analysis: {len(a.times)} frames, {len(a.cuts)} scene cuts, mean confidence {a.confidence.mean():.2f}; {sound}; {scenes}"
            )
        self._rebuild_lanes(keep_selection=True)
        self._push_reference()
        self._refresh_effects_panel()
        self._refresh_buttons()

    def do_generate(self) -> None:
        self.project.generate(automatic=self.act_auto.isChecked())
        self._plot(self.project.extraction.raw)
        self._push_reference()
        ev = self.project.extraction.events
        if ev is not None:
            self.status_text.setText("Generated cues — classes: " + ", ".join(f"{k} {v * 100:.0f}%" for k, v in ev.class_fractions().items() if v))
        else:
            self.status_text.setText("No automatic motion: draw it on the lanes of the axes")

    def do_process(self) -> None:
        self.project.process()
        self._processed_edits = self.project.edits.to_dict()
        self._plot(self.project.extraction.motion)
        self._push_reference()
        cr = self.project.extraction.constraint_result
        if cr is not None:
            self.status_text.setText(
                f"Processed in {cr.iterations} passes" + ("" if cr.converged else
                " (the safety margins were not fully reached everywhere; Check shows the actual use of the limits)"))
        self.seek(self.current_t)

    def do_validate(self) -> None:
        if self.project.extraction.motion is None or self._motion_stale():
            self.do_process()
        rep = self.project.validate()
        rows = rep.rows()
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                item = QTableWidgetItem(text)
                if c == 3:
                    item.setForeground(pg.mkColor(theme.SUCCESS if text == "OK" else theme.DANGER))
                self.table.setItem(r, c, item)
        self.val_summary.setText(
            f"<b>{'PASSED' if rep.passed else 'FAILED'}</b> against “{rep.profile}”. "
            + (" ".join(rep.violations) if rep.violations else "All values inside the configured limits.")
        )
        self.chip_motion.set("inside the limits" if rep.passed else "outside the limits", GOOD if rep.passed else BAD)
        self._refresh_facts()
        self._refresh_badges()

    def export_dialog(self) -> None:
        p = self.project
        if p.mode == "empty" or (p.mode == "video" and p.extraction.raw is None):
            return
        source = p.motion_path or Path(p.extraction.video.path)  # type: ignore[union-attr]
        default = source.with_name(source.stem + "-fx.motion") if p.mode == "motion" else source.with_suffix(".motion")
        path = save_file(self, "Export .motion", str(default), "Motion (*.motion)")
        if path:
            self._guarded(lambda: self._export(path))

    def _export(self, path: str) -> None:
        p = self.project
        if p.mode == "video" and (p.extraction.report is None or p.extraction.motion is None or self._motion_stale()):
            self.do_validate()
        sha = p.export(path)
        self.last_export = str(path)
        self._remember(path)
        doc = p.effects_for_export()
        if doc is None:
            what = "motion only"
        else:
            what = counted(len(doc.tracks), "effect lane") + (" and the bass track" if doc.bass is not None else "")
        self.status_text.setText(f"Exported {path} — {what} — SHA-256 {sha[:16]}…")

    def load_profile_dialog(self) -> None:
        now = Path(self.project.extraction.profile.source or DEFAULT_PROFILE)
        path = open_file(self, "Platform profile", str(now.parent), "TOML (*.toml)")
        if path:                       # (one of the examples in the program is copied: an AppImage's place changes at every start)
            self._guarded(lambda: self._load_profile(str(own_copy(Path(path)))))

    def _load_profile(self, path: str) -> None:
        self.project.load_profile(path)
        self.view3d.set_profile(self.project.extraction.profile)
        self._refresh_facts()
        self._push_reference()
        self._motion_setting_changed()             # the motion was made for the platform before

    def load_analysis_settings(self, path: str) -> None:
        """Every setting of the analysis from a file ('5dx extract settings' writes one; this window's editor too)."""
        import json

        settings = ExtractionSettings.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
        ex = self.project.extraction
        analysed_with = ex.settings.analysis
        ex.settings = settings
        self._settings_to_widgets()
        if ex.video is not None:
            self.in_proj.setCurrentText(settings.projection or ex.video.projection)
            self.in_stereo.setCurrentText(settings.stereo or ex.video.stereo)
        self._set_dirty()
        if ex.raw is None:
            self.status_text.setText(f"Settings from {Path(path).name}")
        elif settings.analysis != analysed_with:
            self.status_text.setText(f"Settings from {Path(path).name} - analyse the video again: how it is looked at has changed")
        else:
            self._motion_setting_changed()
            self.status_text.setText(f"Settings from {Path(path).name}: the motion is worked out again")

    def show_analysis_settings(self) -> ConfigWindow:
        """All settings of the analysis, as they are now, in the text editor."""
        window = self.show_config("analysis")
        if not window.path and not window.dirty:
            window.new(window.present())
        return window

    def analyse_all(self) -> None:
        """Everything that can be worked out from the video, in one go - the motion (generated,
        brought inside the platform's limits and validated) and a draft of every effect lane that is still empty."""
        def after_analysis() -> None:
            if not (self._guarded(self.do_generate) and self._guarded(self.do_process)):
                return
            drafted = self._draft_effects()
            self._guarded(self.do_validate)
            rep = self.project.extraction.report
            motion = "motion not checked" if rep is None else ("motion inside the platform's limits" if rep.passed else "MOTION OUTSIDE THE PLATFORM'S LIMITS")
            self.go("motion" if rep is None or rep.passed else "check")
            self.status_text.setText(f"Analysed: {motion}; " + (f"drafted: {', '.join(drafted)}" if drafted else "no effects drafted")
                                     + ". Look at the lanes, then check and export")

        if self.project.mode == "video":
            self.start_analysis(then=after_analysis)

    def run_all(self) -> None:                     # the name this had before 3.0
        self.analyse_all()

    def _draft_effects(self) -> list[str]:
        """Suggestions go onto every suggestable lane that is still empty; what a person put on a lane stays."""
        p = self.project
        free = [name for name in SUGGESTABLE if (track := p.effects.track(name)) is None or track.is_empty()]
        if not free:
            return []
        self._push_undo()
        written = p.suggest(free)
        if not written:
            self._undo.pop()
            return []
        self._rebuild_lanes()
        self._on_edited()
        self.bottom_tabs.setCurrentIndex(0)
        return written

    def check_all(self) -> None:
        """The motion against the platform's limits, the effects against the venue's (or the default) limits."""
        p = self.project
        if p.mode == "empty":
            return
        motion = "motion: from the file, not changed here"
        if p.mode == "video":
            if p.extraction.raw is None or not self._guarded(self.do_validate):
                return
            rep = p.extraction.report
            motion = "motion inside the platform's limits" if rep is not None and rep.passed else "MOTION OUTSIDE THE PLATFORM'S LIMITS"
        effects, _limited = self.run_preflight()
        if p.mode == "motion":
            self.chip_motion.set("from the file", OFF)
            self.val_summary.setText("The motion of this file is taken over as it is. Against another platform: What next ▸ Another platform.")
        self.go("check")
        self.status_text.setText(f"Checked: {motion}; {effects}")

    def _auto_motion_toggled(self) -> None:
        self.chk_auto.setChecked(self.act_auto.isChecked())
        self._refresh_buttons()
        if self.project.mode == "video" and self.project.extraction.raw is not None:
            if self.act_auto.isChecked() and self.project.extraction.analysis is None:
                return
            if self._guarded(self.do_generate) and self._guarded(self.do_process):
                self._set_dirty()

    # ================================================================ background work
    def _run_async(self, fn: Callable[..., Any], done: Callable[[Any], None], title: str, stoppable: bool = False) -> None:
        if self._thread is not None:
            return
        self.status_text.setText(title + "…")
        self.progress.setValue(0)
        self.progress.show()
        self.btn_cancel.setVisible(stoppable)
        self._done = done
        self._thread = QThread(self)
        self.worker = Worker(fn)
        self.worker.moveToThread(self._thread)
        self._thread.started.connect(self.worker.run)
        # bound slots of this (GUI-thread) object => queued connections, handled on the GUI thread
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self._refresh_buttons(busy=True)
        self._thread.start()

    @Slot(float, str)
    def _on_progress(self, fraction: float, message: str) -> None:
        self.progress.setValue(int(fraction * 1000))
        self.status_text.setText(message)

    @Slot(object)
    def _on_finished(self, result: Any) -> None:
        stopped = self.worker is not None and self.worker.cancelled
        self._end_worker()
        if stopped:
            self.status_text.setText("Stopped. Everything is as it was.")
        else:
            self._done(result)

    @Slot(str)
    def _on_failed(self, message: str) -> None:
        self._end_worker()
        self.status_text.setText("Failed" if message else "Stopped. Everything is as it was.")
        if message:
            Box.tell(self, "That did not work", message)

    def cancel_work(self) -> None:
        if self.worker is not None:
            self.worker.cancelled = True
            self.btn_cancel.hide()
            self.status_text.setText("Stopping…")

    def _end_worker(self) -> None:
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._thread = None
        self.worker = None
        self.progress.setValue(0)
        self.progress.hide()
        self.btn_cancel.hide()
        self._refresh_buttons()

    # ================================================================ plots
    def _clear_plots(self) -> None:
        for group in self.curves.values():
            for c in group:
                c.setData([], [])
        for r in self.regions:
            self.p_trans.removeItem(r)
        self.regions = []

    def _plot(self, motion: np.ndarray | None) -> None:
        if motion is None:
            return
        fs = self.project.sample_rate_hz
        t = np.arange(len(motion)) / fs
        for k in range(3):
            self.curves["trans"][k].setData(t, motion[:, k] * 1000)
            self.curves["rot"][k].setData(t, np.degrees(motion[:, 3 + k]))
        v, a, j = derivatives(motion, fs)
        self._deriv = (v, a, j)
        lim = self.project.extraction.profile.limits
        for k, (d, lv) in enumerate(((v, lim.velocity), (a, lim.acceleration), (j, lim.jerk))):
            self.curves["util"][k].setData(t, np.max(np.abs(d) / lv, axis=1) * 100)
        for r in self.regions:
            self.p_trans.removeItem(r)
        self.regions = []
        ev = self.project.extraction.events
        if ev is not None:
            for t0, t1, cls in ev.segments():
                if cls not in CLASS_COLOURS:
                    continue
                region = pg.LinearRegionItem((t0, max(t1, t0 + 0.05)), movable=False, brush=pg.mkBrush(*CLASS_COLOURS[cls]))
                region.setZValue(-10)
                for line in region.lines:
                    line.setPen(pg.mkPen(None))
                self.p_trans.addItem(region)
                self.regions.append(region)

    # ================================================================ timeline content
    def _rebuild_lanes(self, keep_selection: bool = False) -> None:
        """Three groups: MOTION (what the platform does), VIBRATION AND SOUND (what is felt and heard), EFFECTS."""
        p = self.project
        lanes: list[Lane] = []
        if p.mode == "video":                      # the motion can be shaped: intensity, and one lane per axis
            lanes.append(Lane("motion:gain", "Intensity", theme.FG, "curve", GROUP_MOTION, theme.px(40), points=p.edits.lane("gain"),
                              lo=0.0, hi=2.0, default=1.0, eased=True, hint="× automatic motion"))
            for k, axis in enumerate(AXES):
                lanes.append(Lane(f"motion:{axis}", axis.capitalize(), theme.AXIS_COLOURS[k % 3], "curve", GROUP_MOTION, theme.px(40),
                                  points=p.edits.lane(axis), lo=-1.0, hi=1.0, default=0.0, eased=True, hint=AXIS_HINTS[axis], axis=k))
        elif p.mode == "motion":                   # a finished file: its motion is shown, not changed
            for k, axis in enumerate(AXES):
                lanes.append(Lane(f"view:{axis}", axis.capitalize(), theme.AXIS_COLOURS[k % 3], "view", GROUP_MOTION, theme.px(30),
                                  view="axis", axis=k))
        if p.mode != "empty":
            lanes.append(Lane("view:audio", "Sound · bass", theme.FG_MUTED, "view", GROUP_SOUND, theme.px(38), view="audio"))
        for group in (GROUP_SOUND, GROUP_FX):
            for track in p.effects.tracks:
                if (track.type == "vibration") != (group == GROUP_SOUND):
                    continue
                et = effect_type(track.type)
                hint = f"DMX {track.universe}/{track.channel}" if track.type == RAW_DMX else ""
                lanes.append(Lane(f"fx:{track.id}", track.label or et.label, et.colour, "fx", group, theme.px(48), track=track,
                                  add="point" if et.editing == "curve" else "cue", hint=hint))
        self.timeline.set_lanes(lanes, keep_selection)

    def _push_reference(self) -> None:
        p = self.project
        ex = p.extraction
        lim = ex.profile.limits
        limits = np.maximum(np.abs(lim.position_min), np.abs(lim.position_max))
        st = p.soundtrack
        wave = (st.peak_lo, st.peak_hi, st.bass, FEATURE_RATE) if st is not None and len(st.peak_hi) else None
        cuts = list(ex.analysis.cuts) if ex.analysis is not None else []
        impacts = [t for t, _m in ex.events.impacts] if ex.events is not None else []
        fps = ex.video.fps if ex.video is not None else 30.0
        self.timeline.set_duration(p.duration_s, 1.0 / max(fps, 1.0))
        self.timeline.set_reference(self._motion(), p.sample_rate_hz, limits, p.motion_is_final and not self._motion_stale(), wave, cuts, impacts)

    def _motion_stale(self) -> bool:
        return self.project.mode == "video" and self.project.edits.to_dict() != self._processed_edits

    def _view_changed(self) -> None:
        self.btn_snap.setChecked(self.timeline.snap)
        self.act_snap.setChecked(self.timeline.snap)

    def _toggle_snap(self) -> None:
        self.timeline.snap = not self.timeline.snap
        self.timeline.refresh()
        self._view_changed()

    def _timeline_key(self, what: str) -> None:
        tl = self.timeline
        if what == "delete":
            tl.delete_selection()
        elif what == "copy":
            tl.copy_selection()
        elif what == "cut":
            if tl.copy_selection():
                tl.delete_selection()
        elif what == "paste":
            tl.paste()
        elif what == "duplicate":
            if tl.copy_selection():
                ends = [c.end for _l, c in tl.selected_cues()] + [ln.pts()[i][0] + 0.02 for ln, i in tl.selected_points()]
                tl.paste(max(ends))
        elif what == "all":
            tl.select_all()

    # ================================================================ undo / change tracking
    def _push_undo(self, key: Any = None) -> None:
        """Remember the document before a change. Successive changes of one inspector field count as one step."""
        now = time.monotonic()
        if key is not None and self._undo_key[0] == key and now - self._undo_key[1] < 1.5:
            self._undo_key = (key, now)
            return
        self._undo_key = (key, now)
        self._undo.append((self.project.effects.copy(), self.project.edits.copy()))
        del self._undo[:-UNDO_LIMIT]
        self._redo = []

    def _restore(self, snapshot: tuple[EffectsDocument, MotionEdits]) -> None:
        snapshot[0].bass = self.project.effects.bass      # the bass track follows its own setting, not undo
        self.project.effects, self.project.edits = snapshot
        self._undo_key = (None, 0.0)
        self._rebuild_lanes()
        self._on_edited()

    def undo(self) -> None:
        if self._undo:
            self._redo.append((self.project.effects.copy(), self.project.edits.copy()))
            self._restore(self._undo.pop())

    def redo(self) -> None:
        if self._redo:
            self._undo.append((self.project.effects.copy(), self.project.edits.copy()))
            self._restore(self._redo.pop())

    def _on_edited(self) -> None:
        """Something in the effects or the manual motion changed."""
        self._set_dirty()
        self._refresh_effects_panel()
        self._refresh_buttons()
        self._load_inspector()
        if self._motion_stale():
            self._push_reference()
            n = len(self.project.extraction.raw) if self.project.extraction.raw is not None else 0
            if 0 < n <= AUTO_PROCESS_MAX_SAMPLES:
                self._reprocess.start()
            else:
                self.status_text.setText("Motion drawn: a long programme - Update the motion (Ctrl+R) to see the result")
        if self.live is not None or self.venue is not None:
            self._live_sync.start()
        if self._duration() <= 1800:
            self._check_timer.start()

    def _auto_process(self) -> None:
        if self.project.mode == "video" and self.project.extraction.raw is not None and self._motion_stale() and self._thread is None:
            try:
                self.do_process()
                self.status_text.setText("Motion updated with what was drawn, brought inside the platform's limits")
            except Exception as exc:  # noqa: BLE001 - shown in the status line, the edit itself stays
                self.status_text.setText(f"Could not work out the motion that was drawn: {exc}")

    # ================================================================ tracks and gestures
    def _show_group(self, group: str) -> None:
        """What was just added - from a menu or the search, on whatever page - is seen: its step, its lanes unfolded."""
        stage = "motion" if group == GROUP_MOTION else "effects"
        if self.page not in (stage, "check"):
            self.go(stage)
        if group in self.timeline.collapsed:
            self.timeline.toggle_group(group)

    def add_track(self, type_name: str) -> None:
        if self.project.mode == "empty":
            return
        self._push_undo()
        try:
            track = self.project.effects.new_track(type_name)
        except ValueError as exc:
            self._undo.pop()
            Box.tell(self, "No lane was added", str(exc))
            return
        self._rebuild_lanes()
        self._show_group(GROUP_FX)
        self.timeline.current_lane = f"fx:{track.id}"
        self.timeline.refresh()
        self._on_edited()
        self.bottom_tabs.setCurrentIndex(0)

    def add_custom_track(self) -> None:
        name = Box.text(self, "An effect of your own", "Its name, as in the venue patch (a-z, 0-9, - and _), for example: confetti", ok="Add")
        if name is None:
            return
        name = name.lower()
        if not ID_RE.match(name):
            Box.tell(self, "This name cannot be used", "Use lower-case letters, digits, '-' and '_' (at most 32 characters).")
            return
        self.add_track(name)

    def _current_lane(self) -> Lane | None:
        return self.timeline.lane(self.timeline.current_lane)

    def deselect(self) -> None:
        """Nothing is selected: the card beside the timeline goes away."""
        self.timeline.current_lane = ""
        self.timeline.clear_selection()
        self.timeline.refresh()
        self._load_inspector()

    def clear_current_lane(self) -> None:
        lane = self._current_lane()
        if lane is None or not lane.editable:
            return
        self._push_undo()
        if lane.track is not None:
            lane.track.cues = []
            lane.track.points = [(0.0, 0.0), (round(self._duration(), 4), 0.0)] if lane.add == "point" else []
        else:
            lane.set_pts([])
        self._rebuild_lanes()
        self._on_edited()

    def scale_lane_dialog(self) -> None:
        lane = self._current_lane()
        if lane is None or lane.track is None:
            return
        percent = Box.number(self, "Scale the lane", "Every cue and curve point on this lane, in percent of what it is now:",
                             100.0, 0.0, 400.0, " %", "Scale")
        if percent is not None:
            self.scale_current_lane(percent / 100.0)

    def scale_current_lane(self, factor: float) -> None:
        """Every level on the lane times `factor` (cues and curve points; nothing goes above 100 %)."""
        lane = self._current_lane()
        if lane is None or lane.track is None or factor < 0 or abs(factor - 1.0) < 1e-9:
            return
        self._push_undo()
        for cue in lane.track.cues:
            cue.level = round(min(1.0, max(0.02, cue.level * factor)), 3)
        lane.track.points = [(t, round(min(1.0, v * factor), 4)) for t, v in lane.track.points]
        self.timeline.refresh()
        self._on_edited()

    def delete_current_track(self) -> None:
        lane = self._current_lane()
        if lane is None or lane.track is None:
            return
        self._push_undo()
        self.project.effects.tracks = [t for t in self.project.effects.tracks if t is not lane.track]
        self._rebuild_lanes()
        self._on_edited()

    def clear_manual_motion(self) -> None:
        if self.project.edits.is_empty() and not self.project.edits.gain and not any(self.project.edits.offsets.values()):
            return
        self._push_undo()
        self.project.edits = MotionEdits()
        self._rebuild_lanes()
        self._on_edited()

    def insert_gesture(self, name: str, at: float | None = None) -> None:
        if self.project.mode != "video":
            self.status_text.setText("Gestures need a video project (the motion of a .motion file is fixed)")
            return
        g = GESTURES[name]
        t = self.current_t if at is None else at
        if t + g.shape[-1][0] > self._duration():
            self.status_text.setText("Not enough time left in the programme for this gesture")
            return
        self._push_undo()
        pts = self.project.edits.lane(g.axis)
        if not pts:
            pts.extend([(0.0, 0.0), (round(self._duration(), 3), 0.0)])
        pts[:] = insert_shape(pts, round(t, 3), g.shape, 0.0)
        self._rebuild_lanes()
        self._show_group(GROUP_MOTION)
        self.timeline.current_lane = f"motion:{g.axis}"
        self.timeline.refresh()
        self._on_edited()
        self.status_text.setText(f"{g.label} on {g.axis} at {_fmt(t)} — drag its points to shape it")

    def suggest_effects(self) -> None:
        p = self.project
        if p.mode == "empty":
            return
        if p.extraction.events is None and p.extraction.analysis is None and p.soundtrack is None:
            Box.tell(self, "Analyse the video first", "Suggestions come from the camera's motion, the picture and the sound track "
                                                      "(or attach a video with sound).", "info")
            return
        busy = [t.id for t in p.effects.tracks if t.id in SUGGESTABLE and not t.is_empty()]
        if busy and not self.ask("Suggest effects again", f"Replace what is on {', '.join(busy)} with new suggestions?", "Replace"):
            return
        self._push_undo()
        written = p.suggest()
        self._rebuild_lanes()
        self._show_group(GROUP_FX)
        self._on_edited()
        notes = "; ".join(f"{s.type}: {counted(len(s.cues), 'cue')}" if s.cues else f"{s.type}: curve, {s.note}" for s in p.suggestions)
        self.status_text.setText(f"Suggested {notes}" if written else
                                 "Nothing to suggest for this programme (no forward motion, shake, impacts, flashes or effect scenes found)")
        self.bottom_tabs.setCurrentIndex(0)

    def _scenes_toggled(self, on: bool) -> None:
        for w in (self.act_scenes, self.chk_scenes):
            w.blockSignals(True)
            w.setChecked(on)
            w.blockSignals(False)
        self.project.detect_scenes = on
        self._refresh_effects_panel()

    def _lane_menu(self, key: str, t: float, value: float, where: QPoint) -> None:
        lane = self.timeline.lane(key)
        if lane is None:
            return
        tl = self.timeline
        menu = QMenu(self)
        if lane.kind == "view":
            menu.addAction("Playhead here").triggered.connect(lambda: self.seek(t))
        else:
            snapped = tl.snap_time(t)
            if lane.track is not None:
                menu.addAction("Add cue here").triggered.connect(lambda: tl.add_cue(lane, snapped))
            menu.addAction("Add curve point here").triggered.connect(lambda: tl.add_point(lane, snapped, value))
            if lane.kind == "curve" and lane.key != "motion:gain":
                sub = menu.addMenu("Insert gesture here")
                axis = lane.key.split(":", 1)[1]
                for g in GESTURES.values():
                    if g.axis == axis:
                        sub.addAction(g.label).triggered.connect(lambda _=False, n=g.name: self.insert_gesture(n, snapped))
            menu.addSeparator()
            act = menu.addAction("Delete selected")
            act.setEnabled(tl.has_selection())
            act.triggered.connect(tl.delete_selection)
            menu.addAction("Paste here").triggered.connect(lambda: tl.paste(snapped))
            menu.addAction("Select everything on this lane").triggered.connect(tl.select_all)
            menu.addSeparator()
            if lane.track is not None:
                act = menu.addAction("Enabled")
                act.setCheckable(True)
                act.setChecked(lane.track.enabled)
                act.triggered.connect(lambda: self._toggle_track(lane))
                menu.addAction("Clear track").triggered.connect(self.clear_current_lane)
                menu.addAction("Delete track").triggered.connect(self.delete_current_track)
            else:
                menu.addAction("Clear lane").triggered.connect(self.clear_current_lane)
        menu.exec(where)

    def _toggle_track(self, lane: Lane) -> None:
        if lane.track is not None:
            self._push_undo()
            lane.track.enabled = not lane.track.enabled
            self.timeline.refresh()
            self._on_edited()

    # ================================================================ inspector
    def _load_inspector(self) -> None:
        tl = self.timeline
        cues, points, lane = tl.selected_cues(), tl.selected_points(), self._current_lane()
        self._loading_inspector = True
        try:
            self.box_cue.setVisible(bool(cues))
            self.box_point.setVisible(not cues and len(points) == 1)
            is_track = not cues and not points and lane is not None and lane.track is not None
            self.box_track.setVisible(bool(is_track))
            is_motion = not cues and len(points) != 1 and lane is not None and lane.kind == "curve"
            self.box_motion.setVisible(is_motion)
            is_sound = not cues and not points and lane is not None and lane.key == "view:audio"
            self.box_sound.setVisible(is_sound)
            about = self._about(cues[0][0] if cues else points[0][0] if len(points) == 1 else lane if not points else None)
            self.insp_about.setText(about)
            self.insp_about.setVisible(bool(about))
            self.insp_hint.setText("")
            self.insp_hint.setVisible(True)
            self.selection.setVisible(bool(cues or points or lane is not None))
            if cues:
                ln, cue = cues[0]
                assert ln.track is not None
                et = effect_type(ln.track.type)
                many = len(cues) > 1
                self.insp_title.setText(f"{len(cues)} cues" if many else f"{ln.label} · cue")
                self.insp_hint.setText("Level, fades and the parameter apply to all selected cues." if many else "")
                self.cue_start.setEnabled(not many)
                self.cue_start.setMaximum(max(0.0, self._duration()))
                self.cue_duration.setEnabled(not many)
                self.cue_label.setEnabled(not many)
                self.cue_start.setValue(cue.t)
                self.cue_duration.setValue(cue.duration)
                self.cue_level.setValue(cue.level * 100)
                self.cue_fade_in.setValue(cue.fade_in)
                self.cue_fade_out.setValue(cue.fade_out)
                self.cue_label.setText(cue.label)
                spec = et.params[0] if et.params else None
                self.row_cue_param.setVisible(spec is not None)
                if spec is not None:
                    self.cue_param_label.setText(spec.label)
                    self.cue_param.setRange(spec.minimum, spec.maximum)
                    self.cue_param.setSingleStep(spec.step)
                    self.cue_param.setDecimals(0 if float(spec.step).is_integer() else 1)
                    self.cue_param.setSuffix(f" {spec.unit}" if spec.unit else "")
                    self.cue_param.setValue(cue.params.get(spec.name, ln.track.params.get(spec.name, spec.default)))
                    self.row_cue_param.fit()
                    if spec.name == "rate_hz":
                        self.insp_hint.setText((self.insp_hint.text() + " " if many else "") +
                                               "The venue patch caps the flash rate (3 per second unless assessed otherwise).")
            elif len(points) == 1:
                ln, i = points[0]
                t, v = ln.pts()[i]
                self.insp_title.setText(f"{ln.label} · curve point")
                self.pt_time.setMaximum(max(0.0, self._duration()))
                self.pt_time.setValue(t)
                if ln.key == "motion:gain":
                    self.pt_value.setRange(0, 200)
                elif ln.kind == "curve":
                    self.pt_value.setRange(-100, 100)
                else:
                    self.pt_value.setRange(0, 100)
                self.pt_value.setValue(v * 100)
            elif points:
                self.insp_title.setText(f"{len(points)} curve points")
                self.insp_hint.setText("Drag to move them together; arrow keys nudge (Shift: coarse).")
            elif is_track and lane is not None and lane.track is not None:
                tr = lane.track
                et = effect_type(tr.type)
                self.insp_title.setText(f"{et.label} · track")
                self.insp_hint.setText(("Double-click the lane to add a curve point (Alt: a cue)." if lane.add == "point"
                                        else "Double-click the lane to add a cue (Alt: a curve point).")
                                       + ("" if tr.type in BUILTIN_TYPES else " Venue-defined type: it plays where the patch has a fixture with this effect name."))
                self.trk_label.setText(tr.label)
                self.trk_enabled.setChecked(tr.enabled)
                spec = et.params[0] if et.params else None
                self.row_trk_param.setVisible(spec is not None)
                if spec is not None:
                    self.trk_param_label.setText(f"{spec.label} (new cues)")
                    self.trk_param.setRange(spec.minimum, spec.maximum)
                    self.trk_param.setSingleStep(spec.step)
                    self.trk_param.setDecimals(0 if float(spec.step).is_integer() else 1)
                    self.trk_param.setSuffix(f" {spec.unit}" if spec.unit else "")
                    self.trk_param.setValue(tr.params.get(spec.name, spec.default))
                    self.row_trk_param.fit()
                dmx = tr.type == RAW_DMX
                self.row_trk_dmx.setVisible(dmx)
                if dmx:
                    self.trk_universe.setValue(max(1, tr.universe))
                    self.trk_channel.setValue(max(1, tr.channel))
            elif lane is not None and lane.kind == "curve":
                name = lane.key.split(":", 1)[1]
                self.insp_title.setText(f"{lane.label} · motion")
                self.insp_hint.setText("Double-click the lane to add a point: the curve scales the automatic motion over time." if name == "gain"
                                       else "The lane shows what the platform does on this axis. Double-click to add a point, or insert a "
                                            "ready-made gesture: what you draw is added (±100 % = the axis' travel).")
                self.btn_gesture.setVisible(name != "gain")
                self.axis_amount_label.setText("Automatic motion, all axes" if name == "gain" else "Automatic motion")
                self.axis_amount.setValue((self.in_gain if name == "gain" else self.in_axis[name]).value())
                self.axis_amount.setEnabled(self.act_auto.isChecked())
            elif is_sound:
                self.insp_title.setText("Sound · bass")
            elif lane is not None and lane.kind == "view" and lane.axis >= 0:
                self.insp_title.setText(f"{lane.label} · motion")
                self.insp_hint.setText("Open the video itself to make the motion anew and edit it.")
            else:
                self.insp_title.setText("Nothing selected")
                self.insp_hint.setText("Click a lane to see its options, or a cue or a curve point to edit it." if self.project.mode != "empty" else "")
            self.insp_hint.setVisible(bool(self.insp_hint.text()))
        finally:
            self._loading_inspector = False

    def _about(self, lane: Lane | None) -> str:
        """What the lane is, in a sentence, and the limit that applies to it."""
        if lane is None:
            return ""
        p = self.project
        if lane.track is not None:
            et = effect_type(lane.track.type)
            what = et.description[:1].upper() + et.description[1:] if et.description else "An effect type of this venue"
            return f"{what}.<br><span style='color:{theme.FG_MUTED}'>{self._limit_text(lane.track.type)}</span>"
        if lane.key == "view:audio":
            return ("The sound of the video (grey) and its bass (pink). The bass is what subwoofers and bass shakers play; "
                    "the seat-vibration lane adds a rumble of its own." if p.soundtrack is not None else
                    "No sound track is loaded. A bass track for subwoofers and bass shakers can be made from the video's sound or from another file.")
        if lane.key == "motion:gain":
            return ("How much of the automatic motion is used over time: 0 = the platform rests, 1 = as analysed, 2 = twice as much. "
                    "The platform's limits apply to the result.")
        if lane.axis >= 0:
            lim = p.extraction.profile.limits
            k = lane.axis
            travel = min(abs(float(lim.position_min[k])), abs(float(lim.position_max[k])))
            unit = (1000.0, "mm") if k < 3 else (180.0 / math.pi, "°")
            if not p.extraction.profile.geometry.dof_mask[k]:
                return (f"{AXIS_HINTS[AXES[k]].capitalize()}. This platform does not move on this axis (its profile's dof): "
                        "the motion here is left out on it, and played by platforms that have the axis.")
            text = (f"{AXIS_HINTS[AXES[k]].capitalize()}. This platform: travel ±{travel * unit[0]:.0f} {unit[1]}, "
                    f"speed ≤ {float(lim.velocity[k]) * unit[0]:.0f} {unit[1]}/s, acceleration ≤ {float(lim.acceleration[k]) * unit[0]:.0f} {unit[1]}/s².")
            return text + (" From the .motion file: it is not changed here." if lane.kind == "view" else "")
        return ""

    def _limit_text(self, type_name: str) -> str:
        if type_name == RAW_DMX:
            return "A plain DMX channel: no limit is applied to it. Use it for lighting, not for fog, water or heat."
        if type_name == "vibration":
            return "Played by bass shakers through the sound output; its level is set by the venue's gain."
        if self.patch is not None:
            fixtures = [f for f in self.patch.fixtures if f.effect == type_name]
            if not fixtures:
                return "This venue's patch has no device for this effect: it is left out there, everything else plays."
            limits = sorted({f.limits.describe() for f in fixtures})
            return "Limit at this venue: " + "; ".join(limits) + "."
        if type_name not in BUILTIN_TYPES:
            return "The limit comes from the venue's patch."
        return f"Default limit: {default_limits(type_name).describe()}. A venue's patch can set its own."

    def _apply_axis_amount(self) -> None:
        """The amount of automatic motion on the lane's axis (the same number as beside it, under Strength)."""
        if self._loading_inspector:
            return
        lane = self._current_lane()
        if lane is None or lane.kind != "curve":
            return
        name = lane.key.split(":", 1)[1]
        box = self.in_gain if name == "gain" else self.in_axis[name]
        if abs(box.value() - self.axis_amount.value()) > 1e-9:
            box.setValue(self.axis_amount.value())             # -> _motion_setting_changed: the motion follows

    def _apply_cue(self, name: str) -> None:
        if self._loading_inspector:
            return
        cues = self.timeline.selected_cues()
        if not cues:
            return
        self._push_undo(("cue", name, tuple(id(c) for _l, c in cues)))
        total = self._duration()
        for ln, cue in cues:
            assert ln.track is not None
            if name == "t" and len(cues) == 1:
                cue.t = round(min(self.cue_start.value(), max(0.0, total - cue.duration)), 4)
            elif name == "duration" and len(cues) == 1:
                cue.duration = round(max(0.04, min(self.cue_duration.value(), total - cue.t)), 4)
                cue.fade_in = min(cue.fade_in, cue.duration)
                cue.fade_out = min(cue.fade_out, cue.duration - cue.fade_in)
            elif name == "level":
                cue.level = round(self.cue_level.value() / 100.0, 3)
            elif name == "fade_in":
                cue.fade_in = round(min(self.cue_fade_in.value(), cue.duration - cue.fade_out), 3)
            elif name == "fade_out":
                cue.fade_out = round(min(self.cue_fade_out.value(), cue.duration - cue.fade_in), 3)
            elif name == "param":
                specs = effect_type(ln.track.type).params
                if specs:
                    cue.params[specs[0].name] = float(self.cue_param.value())
            elif name == "label" and len(cues) == 1:
                cue.label = self.cue_label.text().strip()[:60]
        self.timeline.refresh()
        self._on_edited()

    def _apply_point(self) -> None:
        if self._loading_inspector:
            return
        points = self.timeline.selected_points()
        if len(points) != 1:
            return
        ln, i = points[0]
        pts = list(ln.pts())
        self._push_undo(("point", ln.key, i))
        lo = pts[i - 1][0] + 0.01 if i > 0 else 0.0
        hi = pts[i + 1][0] - 0.01 if i + 1 < len(pts) else self._duration()
        t = round(min(max(self.pt_time.value(), lo), max(lo, hi)), 4)
        pts[i] = (t, round(min(ln.hi, max(ln.lo, self.pt_value.value() / 100.0)), 4))
        ln.set_pts(pts)
        self.timeline.refresh()
        self._on_edited()

    def _apply_track(self, name: str) -> None:
        if self._loading_inspector:
            return
        lane = self._current_lane()
        if lane is None or lane.track is None:
            return
        tr = lane.track
        self._push_undo(("track", name, tr.id))
        if name == "label":
            tr.label = self.trk_label.text().strip()[:40]
        elif name == "enabled":
            tr.enabled = self.trk_enabled.isChecked()
        elif name == "param":
            specs = effect_type(tr.type).params
            if specs:
                tr.params[specs[0].name] = float(self.trk_param.value())
        elif name == "dmx":
            tr.universe, tr.channel = self.trk_universe.value(), self.trk_channel.value()
        self._rebuild_lanes(keep_selection=True)
        self._on_edited()

    # ================================================================ effects panel / bass / preflight
    def _refresh_effects_panel(self) -> None:
        p = self.project
        doc = p.effects
        cues = sum(len(t.cues) for t in doc.tracks)
        curves = sum(1 for t in doc.tracks if any(v > 0 for _t, v in t.points))
        if p.mode == "empty":
            self.lbl_fx_summary.setText("Open a video or a .motion file to add effects.")
        elif not doc.tracks and doc.bass is None:
            self.lbl_fx_summary.setText("<b>Motion only.</b> No effects: the programme plays on any platform as it is.")
        else:
            parts = [f"<b>{counted(len(doc.tracks), 'effect lane')}</b>"] if doc.tracks else []
            parts += [counted(n, what) for n, what in ((cues, "cue"), (curves, "level curve")) if n]
            self.lbl_fx_summary.setText(" · ".join(parts + (["bass track"] if doc.bass is not None else [])))
        self.lbl_scene.setText(self._scene_text())
        if doc.bass is not None:
            b = doc.bass
            self.lbl_bass.setText(f"{b.duration_s:.1f} s, mono {b.sample_rate_hz} Hz, {len(b.samples) * 2 // 1024} KiB — {b.source}")
        elif p.soundtrack_note:
            self.lbl_bass.setText(p.soundtrack_note)
        elif p.soundtrack is None and p.mode == "video":
            self.lbl_bass.setText("Read when the video is analysed." if available_decoder() else
                                  "No audio decoder on this installation: install the 'av' package or ffmpeg to get a bass track.")
        else:
            self.lbl_bass.setText("No bass track.")
        self.btn_suggest.setEnabled(p.mode != "empty")

    def _scene_text(self) -> str:
        """What the picture and the sound of the video show, as far as the bundled models can tell."""
        p = self.project
        if p.mode == "empty":
            return "Open a video: rain, fog, fire, bubbles, snow and scent scenes are looked for when it is analysed."
        if p.mode == "motion":
            return "This is a finished .motion file. Scenes are looked for in a video: open the video itself."
        if p.scene is None:
            if p.extraction.analysis is not None:
                return _sentence(p.scene_note or "Scenes were not looked for")
            if not self.chk_scenes.isChecked():
                return "Not analysed yet. Scenes will not be looked for (switched off under Video)."
            ok, why = scene_mod.availability()
            return ("Not analysed yet. Scenes will be looked for in the picture and the sound, on this computer." if ok
                    else f"Not analysed yet. Scenes cannot be looked for here: {why}.")
        s = p.scene.summary()
        seen: dict[str, float] = s["seconds_seen"]      # type: ignore[assignment]
        heard: dict[str, float] = s["seconds_heard"]    # type: ignore[assignment]

        def listing(found: dict[str, float]) -> str:
            return ", ".join(f"{SCENE_WORDS.get(k, k)} {v:g} s" for k, v in sorted(found.items(), key=lambda kv: -kv[1]))

        parts = [f"<b>Seen:</b> {listing(seen)}." if seen else
                 f"Nothing of rain, fog, fire, bubbles, snow, forest, sea or flowers was seen in {s['pictures']} pictures (one a second)."]
        if heard:
            parts.append(f"<b>Heard:</b> {listing(heard)}.")
        elif s["sound"]:
            parts.append("Nothing of it was heard in the sound.")
        if p.scene.note:
            parts.append(_sentence(p.scene.note))
        return " ".join(parts)

    def _bass_changed(self) -> None:
        p = self.project
        wanted, cutoff = self.chk_bass.isChecked(), float(self.in_bass_cut.value())
        if (wanted, cutoff) == (p.bass_wanted, p.bass_cutoff_hz):
            return
        p.bass_wanted, p.bass_cutoff_hz = wanted, cutoff
        self._guarded(p.refresh_bass)
        self._on_edited()

    def bass_from_file_dialog(self) -> None:
        if self.project.mode == "empty":
            return
        path = open_file(self, "Audio for the bass track", "", "Media (*.wav *.flac *.mp3 *.m4a *.aac *.ogg *.mp4 *.mov *.mkv);;All files (*)")
        if path:
            self.bass_from_file(path)

    def bass_from_file(self, path: str) -> None:
        def work() -> None:
            self.project.bass_wanted = True
            self.project.read_soundtrack(path)
            if self.project.soundtrack is None:
                raise ValueError(self.project.soundtrack_note or "no sound in that file")

        if self._guarded(work):
            self.chk_bass.blockSignals(True)
            self.chk_bass.setChecked(True)
            self.chk_bass.blockSignals(False)
            self._rebuild_lanes(keep_selection=True)
            self._push_reference()
            self._on_edited()

    def run_preflight(self) -> tuple[str, int]:
        """Play the effects through the venue's patch on paper - or, while none is loaded, through the default
        limits - and mark on the timeline what the limits will shorten. Returns (summary, devices limited)."""
        p = self.project
        doc = p.effects_for_export() if p.mode != "empty" else None
        if doc is None:
            self.txt_check.setPlainText("No effects in this programme." if p.mode != "empty" else "")
            self.lbl_check.setText("No effects in this programme: motion only." if p.mode != "empty" else "Not checked yet.")
            self.table_fx.setRowCount(0)
            self.lbl_check_notes.hide()
            self.timeline.set_held({})
            self.chip_effects.set("no effects", OFF)
            self._refresh_badges()
            return "no effects", 0
        venue = self.patch
        try:
            report = preflight(doc, venue if venue is not None else default_patch(t.type for t in doc.tracks), self._platform_ids())
        except ValueError as exc:
            self.txt_check.setPlainText(f"The patch cannot be used: {exc}")
            self.lbl_check.setText(f"The patch cannot be used: {exc}")
            self.chip_effects.set("the patch cannot be used", BAD)
            return "the venue patch cannot be used", 0
        if venue is None:
            report.unpatched = []                   # no venue yet: no device is "missing"
        held: dict[str, list[tuple[float, float, str]]] = {}
        for f in report.fixtures:
            held.setdefault(f.effect, []).extend(f.intervals)
        self.timeline.set_held(held)
        where = "this venue's patch" if venue is not None else "the default limits (no venue patch is loaded)"
        head = f"Limited by {where} - red marks on the timeline:" if report.limited else f"Nothing is limited by {where}."
        self.txt_check.setPlainText(head + "\n\n" + "\n".join(report.lines()))
        self._show_effects_check(report, venue is not None)
        n = len(report.limited)
        self.chip_effects.set(f"{n} shortened by a limit" if n else "inside the limits", WARN if n else GOOD)
        self._refresh_badges()
        return (f"{counted(n, 'effect device')} limited (red marks on the timeline)" if n else "no effect is limited"), n

    def _show_effects_check(self, report: PreflightReport, at_venue: bool) -> None:
        """The same as a table: every device, how long it is on, and where a limit steps in."""
        self.lbl_check.setText(f"<b>{'Some cues are shortened' if report.limited else 'Everything plays as asked'}</b> "
                               + ("with the limits of this venue." if at_venue else "with the default limits: no venue patch is loaded."))
        rows: list[tuple[str, str, str, str, float | None]] = []
        for f in report.fixtures:
            if f.requested_s <= 0:
                continue
            why = ", ".join(f"{k} −{v:.1f} s" for k, v in sorted(f.reasons.items(), key=lambda kv: -kv[1]))
            rows.append((f.key, f"{f.output_s:.1f} of {f.requested_s:.1f} s", why if f.held_s > 0.02 else "as asked",
                         theme.ATTENTION if f.held_s > 0.02 else theme.SUCCESS, f.intervals[0][0] if f.intervals else None))
            rows += [("", _fmt(t0), f"until {_fmt(t1)}: {reason}", theme.FG_MUTED, t0) for t0, t1, reason in f.intervals]
        self.table_fx.setRowCount(len(rows))
        for r, (name, on, result, colour, at) in enumerate(rows):
            for c, text in enumerate((name, on, result)):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, at)
                item.setToolTip("Click: go there" if at is not None else text)
                if c == 2 or not name:
                    item.setForeground(pg.mkColor(colour))
                self.table_fx.setItem(r, c, item)
        idle = [f.key for f in report.fixtures if f.requested_s <= 0.0]
        notes = [f"No device here for {effect_type(n).label.lower()}: its cues are left out." for n in report.unpatched]
        notes += [f"{effect_type(n).label} is switched off in the patch." for n in report.disabled]
        notes += [n[:1].upper() + n[1:] + "." for n in report.notes] + ([f"Not used by this programme: {', '.join(idle)}."] if idle else [])
        self.lbl_check_notes.setText("\n".join(notes))
        self.lbl_check_notes.setVisible(bool(notes))

    def _limited_clicked(self, row: int, _column: int) -> None:
        item = self.table_fx.item(row, 0)
        at = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if at is not None:
            self.seek(float(at))

    # ================================================================ live output
    def load_patch_dialog(self) -> None:
        path = open_file(self, "Venue patch", "", "Patch (*.toml);;All files (*)")
        if path:
            self._guarded(lambda: self.load_patch(path))

    def load_patch(self, path: str) -> None:
        patch = load_patch(path)
        problems = patch.problems(self._platform_ids())
        if problems:
            raise ValueError("The patch has errors:\n" + "\n".join(problems))
        if self.live is not None:
            self.set_live(False)
        self.patch = patch
        self.project.patch_path = str(path)
        self._set_dirty()
        self._refresh_live_panel()
        self.run_preflight()

    def clear_patch(self) -> None:
        if self.live is not None:
            self.set_live(False)
        self.patch = None
        self.project.patch_path = ""
        self._refresh_live_panel()
        self.run_preflight()

    def _platforms_changed(self) -> None:
        ids = [x.strip() for x in self.in_platforms.text().split(",") if x.strip()] or ["PLATFORM-01"]
        if ids == self.project.platform_ids:
            return
        if self.patch is not None and self.patch.problems(ids):
            Box.tell(self, "The venue patch does not fit these platforms", "\n".join(self.patch.problems(ids)))
            self.in_platforms.setText(", ".join(self.project.platform_ids))
            return
        if self.live is not None:
            self.set_live(False)
        self.project.platform_ids = ids
        self._set_dirty()
        self._refresh_live_panel()
        self.run_preflight()

    def _hold_changed(self) -> None:
        if self.live is not None:
            self.live.hold = self.chk_hold.isChecked()
            self._sync_transport()

    def _refresh_live_panel(self) -> None:
        patch = self.patch
        if patch is None:
            self.lbl_patch.setText("<b>Sound-only preview.</b> No venue patch: LIVE plays the bass track and the seat vibration "
                                   "on this computer's sound output and sends no DMX.")
        else:
            out = patch.output
            where = {"sacn": "sACN (E1.31)", "artnet": "Art-Net", "enttec-pro": "USB DMX", "esp32": "through ESP32 boards",
                     "none": "no DMX output", "capture": "capture"}.get(out.protocol, out.protocol)
            sound = patch.audio.enabled or (out.esp32_audio is not None and out.esp32_audio.enabled)
            self.lbl_patch.setText(f"<b>{Path(patch.source or self.project.patch_path).name}</b> · {where} · "
                                   f"{counted(len(patch.fixtures), 'type')} of devices" + (" · bass output" if sound else ""))
        self._show_nodes(None)
        instances = patch.instances(self._platform_ids()) if patch is not None else []
        self.fixtures.setRowCount(len(instances))
        for r, inst in enumerate(instances):
            chans = inst.channels()
            where = f"U{inst.universe} · {min(chans)}" + (f"–{max(chans)}" if len(chans) > 1 else "")
            cells = [QTableWidgetItem(text) for text in (inst.key, where, "", "")]
            cells[0].setToolTip(f"{inst.fixture.effect}: {inst.fixture.limits.describe()}")
            for c, cell in enumerate(cells):
                self.fixtures.setItem(r, c, cell)
            fire = QTableWidgetItem("Fire")                   # a cell to click (handled in _fixture_clicked)
            fire.setToolTip("Click: switch this fixture on for a moment (only while LIVE; its limits still apply)")
            fire.setForeground(pg.mkColor(theme.ACCENT if self.live is not None else theme.FG_SUBTLE))
            fire.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.fixtures.setItem(r, 4, fire)
        on = self.live is not None
        self.btn_live.setChecked(on)
        self.act_live.setChecked(on)
        self.lbl_live.set("LIVE" if on else "", LIVE if on else OFF)
        self.lbl_live.setVisible(on)
        self._refresh_buttons(self._thread is not None)
        if not on:
            self.lbl_live_status.setText("Not live: nothing is sent.")
        if self.venue is not None:
            self.venue.editor_changed()

    def toggle_live(self) -> None:
        self.set_live(self.live is None)

    def set_live(self, on: bool) -> None:
        if on and self.live is None:
            patch = self.patch if self.patch is not None else preview_patch()
            output = self.live_output()
            real = patch.output.protocol in ("sacn", "artnet", "enttec-pro", "esp32") and output is None
            theatre = self.theatre_sends() if real else ""
            twice = (f"The theatre is running and sends to the devices of {theatre} already. Two senders to one device make it flicker: "
                     "switch the theatre off first, or choose “No effects” there.\n\n") if theatre else ""
            if real and not self.ask("Go live?", f"{twice}This sends DMX to the real devices of the venue patch. Fog, water, rain, heat, scent and "
                                                 "strobe units will operate while you play.", "Go live", True):
                self._refresh_live_panel()
                return
            try:
                live = LiveSession(patch, self._platform_ids(), output=output, audio_backend=self.audio_backend)
                live.hold = self.chk_hold.isChecked()
                live.set_document(self.project.effects)
                live.start()
            except (ValueError, OSError) as exc:
                Box.tell(self, "The devices cannot be reached", str(exc))
                self._refresh_live_panel()
                return
            self.live = live
            self._sync_transport()
            self._monitor.start()
        elif not on and self.live is not None:
            self._monitor.stop()
            self.live.stop()
            self.live = None
        self._refresh_live_panel()

    def blackout(self) -> None:
        if self.playing:
            self.toggle_play()
        if self.live is not None:
            self.chk_hold.setChecked(False)
            self.live.blackout()
        self.status_text.setText("Blackout: all effects off" if self.live is not None else "Not live — nothing is being sent")

    def fire(self, key: str) -> None:
        if self.live is not None:
            self.live.fire(key, self.in_fire_level.value() / 100.0, self.in_fire_s.value())

    def _fixture_clicked(self, row: int, column: int) -> None:
        name = self.fixtures.item(row, 0)
        if column != 4 or name is None:
            return
        if self.live is None:
            self.status_text.setText("Not live: switch Live on to fire a fixture")
            return
        self.fire(name.text())
        self.status_text.setText(f"Fired {name.text()} for {self.in_fire_s.value():g} s at {self.in_fire_level.value():.0f} %")

    def _push_live_document(self) -> None:
        if self.live is not None:
            self.live.set_document(self.project.effects)
        if self.venue is not None:
            self.venue.sync_document()

    def show_venue(self) -> VenueWindow:
        """The venue: the patch, its devices as stand-ins and its DMX, with the playhead."""
        self.go("venue")
        assert self.venue is not None
        return self.venue

    def show_venue_ready(self) -> None:
        self.show_venue().show_ready()

    def show_interaction(self) -> InteractionWindow:
        """The logic of an interactive show (5dx play) as boxes and wires."""
        self.go("blocks")
        assert self.interaction is not None
        return self.interaction

    def theatre_page(self) -> ServerWindow:
        """The page of the theatre, made if it is not there yet - without going to it."""
        self._frame("theatre")
        assert self.server is not None
        return self.server

    def theatre_sends(self) -> str:
        """The venue patch with which the theatre on this computer sends to its devices now ("": it does not)."""
        theatre = self.theatre_page().theatre
        return theatre.patch_path.name if theatre.effects_run() else ""

    def show_server(self) -> ServerWindow:
        """The theatre on this computer: the Control Server's videos by code, its devices, the show."""
        self.go("theatre")
        assert self.server is not None
        return self.server

    def send_to_server(self) -> None:
        """What was exported, into the theatre. It has to run for that: starting it is left to whoever stands beside the platform."""
        server = self.show_server()
        if server.theatre.client().up(0.5):
            server.add_video_dialog()
        else:
            name = Path(self.last_export).name if self.last_export else "the exported programme"
            server.say(f"Start the theatre first, then press “Add a video…” for {name}.")

    def open_manual(self) -> bool:
        """The manual, in the computer's own reader for PDF files."""
        path = manual()
        if path is None or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            Box.tell(self, "The manual", f"This computer has no program that opens {path}." if path else
                     "The manual is not beside this copy of the program. It is docs/5Dx-Editor-Manual.pdf in the project's repository.")
            return False
        return True

    def show_tools(self, visible: bool = True) -> ToolsWindow:
        """Every function of the command line, with a form, and what is running."""
        self._frame("functions")
        if visible:
            self.go("functions")
        assert self.tools is not None
        return self.tools

    def show_function(self, *name: str, **values: Any) -> Any:
        """A function with its form, where it is at home: on the page of its show, or among all functions."""
        place = shell.HOMES.get(name[0])
        if place is not None:
            self.go(place)
            page = self.frames[place].widget
            if isinstance(page, PartPage) and name in page.tasks:
                return page.choose(*name, **values)
        return self.show_tools().choose(*name, **values)

    def show_job(self, view: JobView) -> None:
        """A function that runs, wherever it was started."""
        assert self.tools is not None
        for place, frame in self.frames.items():
            page = frame.widget
            if isinstance(page, PartPage) and view in page.jobs.views():
                self.go(place)
                page.jobs.setCurrentWidget(view)
                return
        self.go("functions")
        self.tools.tabs.setCurrentWidget(view)

    def _show_job(self) -> None:
        """The button in the line below: what is running."""
        views = self.tools.running_views() if self.tools is not None else []
        if len(views) == 1:
            self.show_job(views[0])
        else:
            self.go("overview")

    def _show_running(self, count: int) -> None:
        self.btn_running.setText(f"{count} running")
        self.btn_running.setVisible(count > 0)
        self._refresh_badges(self._thread is not None)

    def show_platforms(self) -> PlatformWindow:
        """The example platforms and the user's own profiles, and a bench to test one."""
        self.go("platforms")
        assert self.platforms is not None
        return self.platforms

    def show_config(self, kind: str, path: str = "") -> ConfigWindow:
        """A settings file as text; without a path the one worked on last, or a complete example to begin with."""
        window = self.configs.get(kind)
        key = f"file:{kind}"
        if window is None:
            window = self.configs[kind] = ConfigWindow(kind, self)
            self._embed(Place(key, "", "file-cog", KINDS[kind].title), window)
        window.on_saved = None
        if path and path != window.path:
            window.open_path(path)
        elif not path:
            window.begin()
        self.go(key)
        return window

    def show_menu_bar(self) -> None:
        self.prefs.menu_bar = self.act_menu_bar.isChecked()
        self.menuBar().setVisible(self.prefs.menu_bar)
        self.prefs.save()

    def _sync_transport(self) -> None:
        if self.live is not None:
            if self.playing:
                self.live.transport(True, self._anchor[1], loop=True, stamp=self._anchor[0])
            else:
                self.live.transport(False, self.current_t)
        if self.venue is not None:
            self.venue.sync_transport()

    def _update_monitor(self) -> None:
        if self.live is None:
            return
        st = self.live.status()
        rows = {f["key"]: f for f in st["fixtures"]}
        for r in range(self.fixtures.rowCount()):
            name, level, state = (self.fixtures.item(r, c) for c in (0, 2, 3))
            row = rows.get(name.text()) if name is not None else None
            if row is None or level is None or state is None:
                continue
            level.setText(f"{row['level'] * 100:3.0f} %  {'/'.join(str(v) for v in row['dmx'])}")
            state.setText(row["limit"] or ("on" if row["level"] > 0.01 else ""))
            state.setForeground(pg.mkColor(theme.DANGER if row["limit"] else theme.SUCCESS))
        out = st["output"]
        self._show_nodes(out.get("nodes"))
        text = f"{out['output']}: {out['frames']} frames sent, {counted(out['errors'], 'error')}"
        if "nodes" in out:
            text += f" — {out['nodes_present']} of {counted(out['nodes_configured'], 'ESP32 board')} answer"
        if out["errors"] and out["last_error"]:
            text += f" — {out['last_error']}"
        audio = st.get("audio")
        if audio:
            text += f"\nsound: {'playing on ' + (audio['device'] or 'default output') if audio['running'] else audio['error'] or 'off'}"
        if st["errors"]:
            text += f"\nservice errors: {st['errors']} ({st['last_error']})"
        self.lbl_live_status.setText(text)

    def _show_nodes(self, nodes: list[dict[str, Any]] | None) -> None:
        """The ESP32 boards of an "esp32" patch: from the running output while live, else as configured."""
        patch = self.patch
        if patch is None or patch.output.protocol != "esp32":
            self.nodes.setVisible(False)
            return
        ids = self._platform_ids()
        if nodes is None:                           # not live: who would be addressed
            wired: dict[str, list[str]] = {}
            for universe, (host, _port) in sorted(patch.esp32_lines(ids, {}).items()):
                what = "theatre" if universe in ESP32_THEATRE_UNIVERSES else ids[universe - ESP32_PLATFORM_UNIVERSE - 1]
                if what not in wired.setdefault(host, []):
                    wired[host].append(what)
            nodes = [{"host": host, "present": None, "name": " + ".join(sorted(names, key=lambda n: n == "theatre"))}
                     for host, names in wired.items()]
        self.nodes.setVisible(True)
        self.nodes.setRowCount(len(nodes))
        self.nodes.setFixedHeight(theme.px(34 + 33 * min(max(len(nodes), 1), 5)))
        for r, node in enumerate(nodes):
            present = node.get("present")
            if present is None:
                has, state, colour = "", "not live", theme.FG_MUTED
            elif not present:
                has, state, colour = "—", "no answer: left out", theme.ATTENTION
            else:
                parts = [w for w in node.get("has", []) if w != "platform"]
                has = " + ".join({"dmx": f"DMX ×{node.get('dmx_ports', 1)}", "audio": "sound"}.get(w, w) for w in parts) or "nothing to drive"
                stopped = bool(node.get("inhibited"))
                state, colour = ("emergency stop: dark and silent", theme.DANGER) if stopped else ("answers", theme.SUCCESS)
            name = node.get("name")
            if name is None:
                theatre = any("theatre" in str(w) for w in node.get("lines", {}).values())
                name = " + ".join(n for n in (node.get("platform"), "theatre" if theatre or not node.get("platform") else None) if n)
            for c, text in enumerate((str(name), str(node.get("host", "")), f"{has} · {state}" if present else state)):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                if c == 2:
                    item.setForeground(pg.mkColor(colour))
                self.nodes.setItem(r, c, item)

    # ================================================================ transport / preview
    def toggle_play(self) -> None:
        if self.project.mode == "empty":
            return
        self.playing = not self.playing
        self.btn_play.setText("Pause" if self.playing else "Play")
        icons.put(self.btn_play, "pause" if self.playing else "play")
        if self.playing:
            if self.current_t >= self._duration() - 0.05:
                self.current_t = 0.0
            self._anchor = (time.monotonic(), self.current_t)
            self.timer.start()
        else:
            self.timer.stop()
        self._sync_transport()

    def _tick(self) -> None:
        now = time.monotonic()
        t = self._anchor[1] + (now - self._anchor[0])
        if t >= self._duration():                      # loop, like the theatre does
            self._anchor = (now, 0.0)
            t = 0.0
            self._sync_transport()
        self.seek(t, from_tick=True)

    def seek(self, t: float, from_plot: bool = False, from_tick: bool = False) -> None:
        self.current_t = max(0.0, min(t, self._duration()))
        if not from_tick:
            if self.playing:
                self._anchor = (time.monotonic(), self.current_t)
            self._sync_transport()
        if self.reader is not None:
            frame = self.reader.frame_at(self.current_t)
            if frame is not None:
                self.picture.set_frame(frame)
        motion = self._motion()
        fs = self.project.sample_rate_hz
        profile = self.project.extraction.profile
        if motion is not None and len(motion):
            i = min(len(motion) - 1, int(self.current_t * fs))
            lo, hi = max(0, i - int(2 * fs)), min(len(motion), i + int(2 * fs))
            geo = profile.geometry
            trail = np.array([geo.transform(motion[k])[0] + geo.transform(motion[k])[1] @ geo.rotation_centre for k in range(lo, hi, 5)])
            self.view3d.set_state(motion[i], trail)
            if self._deriv is None or len(self._deriv[0]) != len(motion):
                self._deriv = derivatives(motion, fs)
            v, a, j = (d[i] for d in self._deriv)
            lim = profile.limits
            reach = np.maximum(np.abs(lim.position_max), np.abs(lim.position_min))
            use = np.where(reach > 0, np.abs(motion[i]) / np.maximum(reach, 1e-12), 0.0)
            lengths = geo.leg_lengths(motion[i] + profile.calibration.zero_offsets)
            act = profile.actuators
            stroke_use = min(act.utilisation(lengths), 9.99)
            peaks = [float(np.max(np.abs(x) / m)) for x, m in ((v, lim.velocity), (a, lim.acceleration), (j, lim.jerk))]
            pose = "  ".join(f"{a_} {axis_text(k, motion[i][k], 1)}" for k, a_ in enumerate(AXES))
            self.readout.set([*peaks, float(np.max(use)), stroke_use], "Servos" if act.rotary else "Stroke", (
                f"How much of the platform's limits the motion uses at the playhead\npose {pose}\n"
                f"speed {peaks[0] * 100:.0f} %, acceleration {peaks[1] * 100:.0f} %, jerk {peaks[2] * 100:.0f} %, reach {np.max(use) * 100:.0f} %, "
                f"{'servos' if act.rotary else 'stroke'} {stroke_use * 100:.0f} %"))
        else:
            self.readout.set(None)
        if not from_plot:
            for line in self.playheads:
                line.blockSignals(True)
                line.setValue(self.current_t)
                line.blockSignals(False)
        self.timeline.set_playhead(self.current_t, follow=self.playing)
        total = self._duration()
        self.time_label.setText(f"{_fmt(self.current_t)} / {int(total // 60):02d}:{int(total % 60):02d}")

    # ================================================================ help / look / close
    def _help(self, part: str) -> None:
        self.go("help")
        page = self.frames["help"].widget
        assert isinstance(page, HelpPage)
        page.show_part(part)

    def show_guide(self) -> None:
        self._help("guide")

    def show_help(self) -> None:
        self._help("keys")

    def show_about(self) -> None:
        self._help("about")

    def set_look(self, scheme: str | None = None, accent: str | None = None, scale: float | None = None) -> None:
        """Other colours at once, another size from the next start on; kept in the preferences."""
        if scale is not None:
            self.prefs.scale = scale
        if scheme is not None:
            self.prefs.scheme = scheme
        if accent is not None:
            self.prefs.accent = accent
        self.prefs.save()
        if scheme is not None or accent is not None:
            app = QApplication.instance()
            theme.apply(app, self.prefs.scheme, self.prefs.accent or theme.DEFAULT_ACCENT, theme.SCALE)  # type: ignore[arg-type]
            self.setWindowIcon(mark_icon())
            editing.paint_plots(self)
            self._rebuild_lanes(keep_selection=True)
            self._plot(self._motion())
            for child in self.findChildren(QWidget):
                child.update()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._may_discard() or (self.venue is not None and not self.venue._may_discard()) or (
                self.interaction is not None and not self.interaction._may_discard()) or (
                not all(c._may_discard() for c in self.configs.values())):
            event.ignore()
            return
        running = self.tools.running() if self.tools is not None else 0
        if running and not self.ask("Quit?", f"{running} function{'s are' if running > 1 else ' is'} still running (Tools). "
                                             f"Quitting stops {'them' if running > 1 else 'it'}.", "Stop and quit", True):
            event.ignore()
            return
        self.closing = True
        self.prefs.geometry = b64encode(bytes(self.saveGeometry().data())).decode()
        self.prefs.save()
        for config in self.configs.values():
            config.saved = config.text()       # (asked above)
            config.close()
        if self.platforms is not None:
            self.platforms.close()
            if self.platforms.job.job is not None:
                self.platforms.job.job.wait()
        if self.tools is not None:             # platforms go to rest, files are closed: that may take some seconds
            self.tools.stop_all(wait=True)
            self.tools.close()
        others = (*self.configs.values(), self.platforms, self.tools)
        self.configs, self.platforms, self.tools = {}, None, None
        theme.dispose(*others)
        self.timer.stop()
        for t in (self._reprocess, self._live_sync, self._check_timer, self._monitor, self._watch):
            t.stop()
        if self.venue is not None:
            venue, self.venue = self.venue, None
            venue.dirty = False
            venue.close()
            theme.dispose(venue)
        if self.interaction is not None:
            interaction, self.interaction = self.interaction, None
            interaction.dirty = False
            interaction.close()
            theme.dispose(interaction)
        if self.server is not None:            # the window goes; the theatre it started keeps running
            server, self.server = self.server, None
            server.close()
            theme.dispose(server)
        if self.live is not None:
            self.live.stop()
            self.live = None
        self.stop_stream()
        if self.worker is not None:
            self.worker.cancelled = True
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(3000)
        self._close_reader()
        super().closeEvent(event)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    app = QApplication.instance() or QApplication(args)
    garbage.collect_here(app)
    app.setApplicationName(PRODUCT_NAME)
    QGuiApplication.setDesktopFileName("5dx-editor")       # the entry in the menu that this window belongs to
    prefs = Preferences.load()
    theme.apply(app, prefs.scheme, prefs.accent or theme.DEFAULT_ACCENT, prefs.scale)  # type: ignore[arg-type]
    app.setWindowIcon(mark_icon())  # type: ignore[attr-defined]
    win = StudioWindow()
    win.show()
    if len(args) > 1 and Path(args[1]).exists():
        win.open_path(args[1])
    code = int(app.exec())  # type: ignore[attr-defined]
    # here and in this order, not somewhere in the end of the program
    theme.dispose(*win.configs.values(), win.platforms, win.tools, win.venue, win.interaction, win.server, win)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
