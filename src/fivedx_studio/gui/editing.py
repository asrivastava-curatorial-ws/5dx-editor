"""The Edit part of the window: from a video to one .motion file, step by step.

  Start    open something, or go where you want to be
  Video    what the file is, and what is to be worked out from it
  Motion   the platform, how strongly each axis moves, what is drawn by hand
  Effects  the lanes, what was found in the video, trying them on the devices
  Check    the platform's limits, the venue's limits, the export

The four steps share one workspace - the picture, the platform, the timeline - and change what is beside it.
The functions here put the widgets together and hang them on the window; what they do is in main_window.py.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from fivedx_extractor.cueing import AXES
from fivedx_extractor.manual import GESTURES
from fivedx_extractor.pipeline import DEFAULT_PROFILE
from fivedx_fx import BUILTIN_TYPES
from fivedx_fx.model import RAW_DMX

from . import icons, theme
from .timeline import TimelinePanel
from .views import LimitsView, PictureView, PlatformView
from .widgets import (
    Card,
    Chip,
    FieldRow,
    Header,
    Section,
    Segmented,
    Sign,
    Switch,
    Table,
    Tile,
    ValueRow,
    button,
    hrow,
    icon_button,
    label,
    line,
    pair,
    under,
    vbox,
)

if TYPE_CHECKING:
    from .main_window import StudioWindow

PANEL_WIDTH = 364
# what each axis is, in the words of a passenger (second line of the lane's heading)
AXIS_HINTS = {"surge": "forward / back", "sway": "left / right", "heave": "up / down",
              "roll": "tilt left / right", "pitch": "nose up / down", "yaw": "turn left / right"}
AXIS_ORDER = ("heave", "roll", "pitch", "surge", "sway", "yaw")


def dspin(lo: float, hi: float, val: float, step: float, suffix: str = "", decimals: int = 2) -> QDoubleSpinBox:
    sp = QDoubleSpinBox()
    sp.setRange(lo, hi)
    sp.setDecimals(decimals)
    sp.setSingleStep(step)
    sp.setValue(val)
    sp.setSuffix(suffix)
    sp.setKeyboardTracking(False)
    return sp


def scroll(inner: QWidget) -> QScrollArea:
    out = QScrollArea()
    out.setWidgetResizable(True)
    out.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    out.setWidget(inner)
    out.setFrameShape(QFrame.Shape.NoFrame)
    return out


# ================================================================ Start
def start_page(win: StudioWindow) -> QWidget:
    """Where nothing is open yet: drop a file, or go to what you want to do."""
    inner = QWidget()
    outer = QHBoxLayout(inner)
    outer.setContentsMargins(theme.px(28), theme.px(28), theme.px(28), theme.px(28))
    outer.addStretch(1)
    column = QWidget()
    column.setMaximumWidth(theme.px(1040))
    column.setMinimumWidth(theme.px(620))
    outer.addWidget(column, 100)
    outer.addStretch(1)
    box = QVBoxLayout(column)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(theme.px(18))
    box.addWidget(label("What do you want to make?", "display"))

    drop = Card(spacing=6, role="card")
    drop.body.setContentsMargins(theme.px(26), theme.px(24), theme.px(26), theme.px(24))
    words = vbox(label("A programme from a video", "title"),
                 label("Motion on six axes, vibration, bass and effects are worked out from the film, on this computer. "
                       "Drop a file anywhere on this window, or choose one.", "small", wrap=True), spacing=4)
    win.btn_start_open = button("Open a video…", win.open_dialog, "folder-open", "primary",
                                "A video to make a programme from, a saved project, a .motion file to change its effects,\n"
                                "or a recorded live session  [Ctrl+O]")
    row = hrow(Sign("clapperboard", "ACCENT", 40, 1.4), 14, words, 14, win.btn_start_open)
    row.setStretch(2, 1)
    drop.add(row, label("Video: mp4, m4v, mov, mkv, webm, ogv, avi — flat, 180° or 360°, mono or stereo.   Also: projects (.5dx), "
                        ".motion files and recorded live sessions (.5dlive).", "hint", wrap=True))
    box.addWidget(drop)

    grid = QGridLayout()
    grid.setSpacing(theme.px(10))
    tiles: list[tuple[str, str, str, str, Any]] = [
        ("theater", "Run the theatre", "Videos by code, headsets and platforms, one clock for all", "CYAN", lambda: win.go("theatre")),
        ("gamepad-2", "Live show from a game", "A game's telemetry moves the platform and the effects as you play", "DONE", lambda: win.go("live")),
        ("workflow", "Interactive show", "Blocks and wires; Godot games, buttons and seats join in", "PINK", lambda: win.go("interactive")),
        ("cast", "Stream a film", "Phones, headsets and browsers see it at the same moment", "AXIS_1", lambda: win.go("stream")),
        ("boxes", "Try a platform", "47 ready-made ones and yours: simulated, or on the bench", "SUCCESS", lambda: win.go("platforms")),
        ("lightbulb", "Set up the venue", "Fans, fog, light and shakers: patch, DMX, limits", "ATTENTION", lambda: win.go("venue")),
    ]
    for n, (icon, title, text, colour, slot) in enumerate(tiles):
        tile = Tile(icon, title, text, colour)
        tile.clicked.connect(lambda _on=False, s=slot: s())
        grid.addWidget(tile, n // 3, n % 3)
    box.addLayout(grid)

    win.recent_card = Card("Recent", "", button("Clear the list", win.clear_recent, role="quiet"), spacing=4)
    win.recent_box = QVBoxLayout()
    win.recent_box.setSpacing(0)
    win.recent_card.body.addLayout(win.recent_box)
    box.addWidget(win.recent_card)
    more = hrow(button("How to make a programme", win.show_guide, "book-open", "quiet"),
                button("See it move without a game or a video", win.show_demonstration, "play", "quiet",
                       "The demonstration drive of the live show, on a simulated platform"), None)
    box.addLayout(more)
    box.addStretch(1)
    return scroll(inner)


def recent_row(win: StudioWindow, path: Path) -> QWidget:
    """A file worked on before; a click opens it."""
    kind = {".5dx": ("layers", "project"), ".motion": ("move-3d", "motion file"), ".5dlive": ("gamepad-2", "live session")}.get(path.suffix.lower(), ("film", "video"))
    row = button(f"{path.name}", lambda: win.open_path(str(path)), kind[0], "row", str(path))
    where = str(path.parent).replace(str(Path.home()), "~")
    inside = hrow(None, label(f"{kind[1]} · {where}", "hint"), margins=(12, 0, 12, 0))
    row.setLayout(inside)
    return row


# ================================================================ the workspace of the four steps
def workspace(win: StudioWindow) -> QWidget:
    page = QWidget()
    page.setObjectName("page")
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    win.head = _heading(win)
    outer.addWidget(win.head)

    across = QSplitter(Qt.Orientation.Horizontal)
    across.setChildrenCollapsible(False)
    win.upright = QSplitter(Qt.Orientation.Vertical)
    win.upright.setChildrenCollapsible(False)
    win.views = QStackedWidget()
    win.views.addWidget(_views(win))
    win.views.addWidget(_results(win))
    win.upright.addWidget(win.views)
    win.upright.addWidget(_lower(win))
    win.upright.setStretchFactor(0, 1)
    win.upright.setStretchFactor(1, 1)
    left = QWidget()
    box = QVBoxLayout(left)
    box.setContentsMargins(theme.px(14), 0, 0, theme.px(10))
    box.addWidget(win.upright)
    left.setMinimumWidth(theme.px(560))
    across.addWidget(left)
    across.addWidget(_panel(win))
    across.setStretchFactor(0, 1)
    across.setStretchFactor(1, 0)
    across.setSizes([theme.px(1040), theme.px(PANEL_WIDTH)])
    win.across = across
    outer.addWidget(across, 1)
    return page


def _heading(win: StudioWindow) -> Header:
    head = Header("Video")
    win.lbl_next = head.subtitle
    win.btn_open = button("Open…", win.open_dialog, "folder-open", tip=(
        "A video to make a programme from, a saved project, a .motion file to change its effects,\nor a recorded live session  [Ctrl+O]"))
    win.btn_analyse = button("Analyse the video", win.analyse_all, "wand-sparkles", "primary", (
        "Works out everything from the video, on this computer: motion on six axes, vibration and bass,\n"
        "and effects (wind, rain, fog, heat, bubbles, snow, water, scent, air blasts, strobe).\n"
        "What you have already put on a lane is kept."))
    win.btn_update = button("Update the motion", win.update_motion, "refresh-cw", tip=(
        "Work the motion out again from the analysis, with these settings (it follows by itself as you change them)  [Ctrl+R]"))
    win.btn_to_motion = button("Next: motion", lambda: win.go("motion"), "arrow-right", "primary")
    win.btn_to_effects = button("Next: effects", lambda: win.go("effects"), "arrow-right", "primary")
    win.btn_to_check = button("Next: check", win.check_all, "shield-check", "primary",
                              "The motion against the platform's limits, the effects against the venue's limits")
    win.btn_check = button("Check again", win.check_all, "shield-check", tip="Motion against the platform's limits, effects against the venue's limits")
    win.btn_export = button("Export .motion…", win.export_dialog, "package-check", "primary",
                            "ONE file with motion, vibration, bass and effects for the theatre  [Ctrl+E]")
    head.add(win.btn_open, win.btn_analyse, win.btn_to_motion, win.btn_update, win.btn_to_effects, win.btn_to_check, win.btn_check, win.btn_export)
    return head


def _views(win: StudioWindow) -> QWidget:
    """The picture and the platform."""
    split = QSplitter(Qt.Orientation.Horizontal)
    split.setChildrenCollapsible(False)
    win.picture = PictureView()
    split.addWidget(win.picture)
    side = QWidget()
    box = QVBoxLayout(side)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(theme.px(4))
    win.view3d = PlatformView()
    win.view3d.set_profile(win.project.extraction.profile)
    box.addWidget(win.view3d, 1)
    win.readout = LimitsView()
    box.addWidget(win.readout)
    split.addWidget(side)
    split.setSizes([theme.px(620), theme.px(400)])
    split.setStretchFactor(0, 3)
    split.setStretchFactor(1, 2)
    win.abreast = split
    return split


def _results(win: StudioWindow) -> QWidget:
    """What the check found: the motion on the left, the effects on the right."""
    split = QSplitter(Qt.Orientation.Horizontal)
    split.setChildrenCollapsible(False)
    win.chip_motion = Chip("not checked")
    motion = Card("Motion", "", win.chip_motion, spacing=6)
    win.val_summary = label("Not checked yet.", wrap=True)
    motion.add(win.val_summary)
    win.table = Table(["Quantity", "Value", "Limit", "Status"])
    motion.body.addWidget(win.table, 1)
    motion.add(label("A pass says that the motion stays inside the limits set in the profile. It is not a certificate of passenger safety.", "hint", wrap=True))
    split.addWidget(motion)

    win.chip_effects = Chip("not checked")
    win.btn_as_text = icon_button("scroll-text", None, "The same as text, to copy", checkable=True, size=15)
    fx = Card("Effects", "", win.chip_effects, win.btn_as_text, spacing=6)
    win.fx_results = QStackedWidget()
    neat = QWidget()
    win.lbl_check = label("Not checked yet.", wrap=True)
    win.table_fx = Table(["Device", "On", "Result"], 2)
    win.table_fx.cellClicked.connect(win._limited_clicked)
    win.lbl_check_notes = label("", "small", wrap=True)
    win.lbl_check_notes.hide()
    neat.setLayout(vbox(win.lbl_check, win.table_fx, win.lbl_check_notes, spacing=6))
    win.fx_results.addWidget(neat)
    win.txt_check = QPlainTextEdit()
    win.txt_check.setReadOnly(True)
    win.txt_check.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    win.txt_check.setObjectName("code")
    win.fx_results.addWidget(win.txt_check)
    win.btn_as_text.toggled.connect(lambda on: win.fx_results.setCurrentIndex(1 if on else 0))
    fx.body.addWidget(win.fx_results, 1)
    fx.add(label("Limits are applied at playback whatever the file asks for. DMX is not a safety function.", "hint", wrap=True))
    split.addWidget(fx)
    split.setSizes([theme.px(560), theme.px(460)])
    return split


def _lower(win: StudioWindow) -> QWidget:
    """Play, zoom, add; below, the timeline or the curves of the motion."""
    out = QWidget()
    box = QVBoxLayout(out)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(theme.px(6))
    bar = QHBoxLayout()
    bar.setSpacing(theme.px(4))
    win.btn_first = icon_button("skip-back", lambda: win.seek(0.0), "To the beginning  [Home]")
    win.btn_play = button("Play", win.toggle_play, "play", tip="Play / pause  [Space]")
    win.btn_play.setMinimumWidth(theme.px(92))
    win.time_label = label("00:00.00 / 00:00", "time")
    win.time_label.setMinimumWidth(theme.px(146))
    bar.addWidget(win.btn_first)
    bar.addWidget(win.btn_play)
    bar.addSpacing(theme.px(8))
    bar.addWidget(win.time_label)
    win.btn_add_track = QToolButton()
    win.btn_add_track.setText("Effect")
    icons.put(win.btn_add_track, "plus", "ACCENT")
    win.btn_add_track.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    win.btn_add_track.setToolTip("A new lane on the timeline: wind, water, rain, fog, heat, bubbles, snow, air blast, strobe, scent,\n"
                                 "seat vibration, a plain DMX channel, or a type of your own")
    win.btn_add_track.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    win.btn_add_track.setMenu(win.menu_add)
    bar.addWidget(win.btn_add_track)
    bar.addSpacing(theme.px(4))
    win.btn_undo = icon_button("undo-2", win.undo, "Undo  [Ctrl+Z]")
    win.btn_redo = icon_button("redo-2", win.redo, "Redo  [Ctrl+Shift+Z]")
    win.btn_snap = icon_button("magnet", win._toggle_snap, "Snap to the playhead, cue edges, scene cuts and impacts (hold Alt to move freely)  [S]", checkable=True)
    win.btn_snap.setChecked(True)
    for b in (win.btn_undo, win.btn_redo, win.btn_snap,
              icon_button("zoom-out", lambda: win.timeline.zoom(1 / 1.4), "Zoom out  [Ctrl+-]"),
              icon_button("scan", lambda: win.timeline.zoom_fit(), "The whole programme  [Ctrl+0]"),
              icon_button("zoom-in", lambda: win.timeline.zoom(1.4), "Zoom in  [Ctrl++]")):
        bar.addWidget(b)
    bar.addStretch(1)
    win.btn_curves = button("Curves", None, "chart-spline", "plain", (
        "The motion in millimetres and degrees, and how much of the limits it uses - in place of the timeline  [C]"), checkable=True)
    win.btn_curves.toggled.connect(lambda on: win.bottom_tabs.setCurrentIndex(1 if on else 0))
    bar.addWidget(win.btn_curves)
    win.btn_live = button("Live", None, "radio-tower", "live", (
        "Send the effects to the venue's DMX devices (and the bass to the sound card) while playing  [Ctrl+L]"), checkable=True)
    win.btn_live.clicked.connect(win.toggle_live)
    win.btn_blackout = button("Blackout", win.blackout, "lightbulb-off", "danger", "All effects off now  [Ctrl+B]")
    bar.addWidget(win.btn_live)
    bar.addWidget(win.btn_blackout)
    box.addLayout(bar)

    win.bottom_tabs = QStackedWidget()
    win.timeline_panel = TimelinePanel()
    win.timeline = win.timeline_panel.canvas
    win.bottom_tabs.addWidget(win.timeline_panel)
    win.bottom_tabs.addWidget(plots_panel(win))
    win.bottom_tabs.currentChanged.connect(lambda index: win.btn_curves.setChecked(index == 1))
    win.bottom_tabs.setMinimumHeight(theme.px(150))
    box.addWidget(win.bottom_tabs, 1)
    tl = win.timeline
    tl.seekRequested.connect(win.seek)
    tl.editStarted.connect(win._push_undo)
    tl.edited.connect(win._on_edited)
    tl.selectionChanged.connect(win._load_inspector)
    tl.menuRequested.connect(win._lane_menu)
    tl.playToggled.connect(win.toggle_play)
    tl.viewChanged.connect(win._view_changed)
    return out


def plots_panel(win: StudioWindow) -> QWidget:
    pg.setConfigOptions(antialias=True)
    win.plots = pg.GraphicsLayoutWidget()
    win.p_trans = win.plots.addPlot(row=0, col=0)
    win.p_rot = win.plots.addPlot(row=1, col=0)
    win.p_util = win.plots.addPlot(row=2, col=0)
    for p in (win.p_rot, win.p_util):
        p.setXLink(win.p_trans)
    win.curves = {name: [p.plot() for _ in range(3)] for name, p in (("trans", win.p_trans), ("rot", win.p_rot), ("util", win.p_util))}
    win.playheads = []
    win.regions = []
    for p in (win.p_trans, win.p_rot, win.p_util):
        head = pg.InfiniteLine(angle=90, movable=True)
        head.sigPositionChanged.connect(lambda ln: win.seek(float(ln.value()), from_plot=True))
        p.addItem(head)
        win.playheads.append(head)
        p.showGrid(x=True, y=True, alpha=0.12)
    paint_plots(win)
    return win.plots


def paint_plots(win: StudioWindow) -> None:
    """The curves in the colours of the theme (again when it changes)."""
    win.plots.setBackground(theme.SUBTLE)
    words = {"color": theme.FG_MUTED, "size": "9pt"}
    names = [f'<span style="color:{c}">{n}</span>' for c, n in zip(theme.AXIS_COLOURS * 3, (
        "surge", "sway", "heave", "roll", "pitch", "yaw", "speed", "acceleration", "jerk"), strict=True)]
    win.p_trans.setTitle("Translation in mm: " + " · ".join(names[:3]), **words)
    win.p_rot.setTitle("Rotation in °: " + " · ".join(names[3:6]), **words)
    win.p_util.setTitle("Peak use of the limits in %: " + " · ".join(names[6:]), **words)
    for group in win.curves.values():
        for curve, colour in zip(group, theme.AXIS_COLOURS, strict=True):
            curve.setPen(pg.mkPen(colour, width=1.6))
    for p in (win.p_trans, win.p_rot, win.p_util):
        for side in ("left", "bottom"):
            axis = p.getAxis(side)
            axis.setPen(pg.mkPen(theme.BORDER))
            axis.setTextPen(pg.mkPen(theme.FG_SUBTLE))
            axis.setTickFont(theme.font(8))
            axis.setTickDensity(0.35 if side == "left" else 1.0)
    for head in win.playheads:
        head.setPen(pg.mkPen(theme.ACCENT, width=1.5))


# ================================================================ what is beside the timeline
def _panel(win: StudioWindow) -> QWidget:
    inner = QWidget()
    box = QVBoxLayout(inner)
    box.setContentsMargins(theme.px(4), 0, theme.px(10), theme.px(10))
    box.setSpacing(theme.px(10))
    win.selection = selection_card(win)
    box.addWidget(win.selection)
    win.panels = {"video": video_panel(win), "motion": motion_panel(win), "effects": effects_panel(win), "check": check_panel(win)}
    for panel in win.panels.values():
        box.addWidget(panel)
    box.addStretch(1)
    win.panel_scroll = scroll(inner)
    win.panel_scroll.setMinimumWidth(theme.px(PANEL_WIDTH - 10))
    win.panel_scroll.setMaximumWidth(theme.px(520))
    return win.panel_scroll


def _stack(*cards: QWidget) -> QWidget:
    out = QWidget()
    box = QVBoxLayout(out)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(theme.px(10))
    for c in cards:
        box.addWidget(c)
    return out


def video_panel(win: StudioWindow) -> QWidget:
    s = win.project.extraction.settings
    win.lbl_video = label("No video", "heading", wrap=True)
    win.lbl_video_facts = label("", "small", wrap=True)
    win.btn_attach = button("Attach a video for the preview…", win.attach_media_dialog, "film",
                            tip="Picture and sound beside the motion of a .motion file; the motion stays as it is")
    film = Card(spacing=6)
    film.add(win.lbl_video, win.lbl_video_facts, win.btn_attach)

    win.in_proj = Segmented([("flat", "Flat"), ("180", "180°"), ("360", "360°")])
    win.in_stereo = Segmented([("mono", "Mono"), ("sbs", "Side by side"), ("ou", "Top/bottom")])
    win.in_hfov = dspin(20, 170, s.hfov_deg, 1, " °", 0)
    win.row_hfov = ValueRow("Width of view of a flat film", win.in_hfov, "How many degrees the camera saw from left to right (a phone: about 65°, an action camera: 90 to 120°)")
    form = Card("Format", "Guessed from the file: look whether it is right before you analyse.")
    form.add(under("Projection", win.in_proj), under("Stereo", win.in_stereo), win.row_hfov)
    win.in_proj.currentTextChanged.connect(lambda t: win.row_hfov.setVisible(t == "flat"))

    win.chk_auto = Switch("Motion from the camera's movement")
    win.chk_auto.setChecked(True)
    win.chk_auto.setToolTip("Off: the platform moves only where you draw on the timeline")
    win.chk_auto.clicked.connect(lambda on: win.act_auto.trigger() if win.act_auto.isChecked() != on else None)
    win.chk_scenes = Switch("Scenes for effects: rain, fog, fire, bubbles, snow, scent")
    win.chk_scenes.setToolTip("Rain, fog or smoke, fire, bubbles, snow and scent scenes (forest, sea, flowers) are looked for in the\n"
                              "picture and the sound while the video is analysed. It takes a little longer and happens on this\n"
                              "computer: nothing is sent anywhere.")
    win.chk_scenes.setChecked(win.project.detect_scenes)
    win.chk_scenes.toggled.connect(win._scenes_toggled)
    find = Card("What to work out")
    find.add(win.chk_auto, win.chk_scenes, label("Vibration and bass come from the sound. Wind, air blasts and strobe come from the movement and the flashes.", "hint", wrap=True))

    win.in_pid = QSpinBox()
    win.in_pid.setRange(1, 9999)
    win.in_pid.setValue(s.programme_id)
    win.in_rate = QComboBox()
    win.in_rate.addItems(["50", "60", "100", "120", "200"])
    win.in_rate.setCurrentText("100")
    win.in_width = QSpinBox()
    win.in_width.setRange(160, 1920)
    win.in_width.setSingleStep(80)
    win.in_width.setSuffix(" px")
    win.in_width.setValue(s.analysis.max_width)
    details = Card("Details")
    details.add(FieldRow("Programme number", win.in_pid, "Written into the .motion file; the player and the server can tell programmes apart by it"),
                FieldRow("Motion samples per second", win.in_rate, "How finely the motion is stored"),
                FieldRow("Width for the analysis", win.in_width, "The picture is looked at in this width: more is slower and finds slower movements better"),
                button("All settings of the analysis…", win.show_analysis_settings, "sliders-horizontal", "quiet", "Every setting of the analysis, the motion and its limits, as text"))
    return _stack(film, form, find, details)


def motion_panel(win: StudioWindow) -> QWidget:
    c = win.project.extraction.settings.cueing
    win.lbl_profile = label(Path(DEFAULT_PROFILE).name, "heading", wrap=True)
    win.lbl_platform = label("", "small", wrap=True)
    platform = Card("Platform", spacing=6)
    platform.add(win.lbl_profile, win.lbl_platform,
                 pair(button("Choose a file…", win.load_profile_dialog, "folder-open", tip="A platform profile (.toml)"),
                      button("Examples", win.show_platforms, "boxes", tip=(
                          "Ready-made platforms - servo models, seats, hexapods, hydraulic, pneumatic - in a 3D view, and a\n"
                          "bench to move one, simulated or real  [Ctrl+Shift+P]"))))

    win.in_gain = dspin(0, 3, c.global_gain, 0.05)
    win.in_axis = {a: dspin(0, 3, c.axis_gains[a], 0.05) for a in AXES}
    win.in_rot = dspin(0, 2, c.rotation_gain, 0.05)
    strength = Card("Strength", "1 is as analysed. The platform's limits apply whatever is set here.", spacing=8)
    strength.add(ValueRow("Everything", win.in_gain, "How strongly the automatic motion moves the platform"), line())
    for k, a in enumerate(AXES):
        strength.add(ValueRow(a.capitalize(), win.in_axis[a], AXIS_HINTS[a].capitalize(), f"AXIS_{k % 3 + 1}", inline=True))
    strength.add(ValueRow("All turning", win.in_rot, "Roll, pitch and yaw together", inline=True))

    win.in_tilt = Switch("Lean into long accelerations")
    win.in_tilt.setToolTip("Tilt coordination: a slow tilt lets the passenger feel an acceleration that lasts longer than the travel allows")
    win.in_tilt.setChecked(c.tilt_coordination)
    win.in_maxtilt = dspin(0, 15, c.max_tilt_deg, 0.5, " °")
    win.in_force = dspin(0.1, 6, c.peak_specific_force, 0.1, " m/s²")
    win.in_hp = dspin(0.05, 3, c.translation_hp_hz, 0.05, " Hz")
    win.in_vib = dspin(0, 3, c.vibration_gain, 0.1)
    win.in_imp = dspin(0, 3, c.impact_gain, 0.1)
    win.in_fade = dspin(0, 10, c.fade_s, 0.25, " s")
    character = Card("Character", spacing=6)
    character.add(win.in_tilt,
                  FieldRow("Largest lean", win.in_maxtilt, "The most the platform tilts for it"),
                  FieldRow("Strongest push", win.in_force, "Peak specific force: the acceleration a full movement stands for"),
                  FieldRow("Return to the middle", win.in_hp, "Washout high-pass: higher brings the platform back sooner, lower keeps longer movements"),
                  FieldRow("Shaking", win.in_vib, "Vibration gain"), FieldRow("Knocks", win.in_imp, "Impact gain"),
                  FieldRow("Fade in and out", win.in_fade))

    hand = Card("Draw by hand", "Puts a ready-made movement at the playhead; drag its points on the lane to shape it.", spacing=8)
    grid = QGridLayout()
    grid.setHorizontalSpacing(theme.px(6))
    grid.setVerticalSpacing(theme.px(6))
    n = 0
    win.gesture_buttons = []
    for axis in AXIS_ORDER:
        for g in GESTURES.values():
            if g.axis == axis:
                b = button(g.label.split(" (")[0], lambda name=g.name: win.insert_gesture(name), role="tile", tip=f"{g.label}  ({g.axis})")
                grid.addWidget(b, n // 2, n % 2)
                win.gesture_buttons.append(b)
                n += 1
    hand.body.addLayout(grid)
    hand.add(button("Remove everything drawn by hand", win.clear_manual_motion, "trash-2", "quiet"))

    more = Section("More")
    more.add(button("Analyse the video again, leave the effects as they are", lambda: win.start_analysis(), "scan-eye", "quiet"),
             button("All settings of the analysis…", win.show_analysis_settings, "sliders-horizontal", "quiet"),
             button("Check a motion file against a platform…", lambda: win.show_function("extract", "validate"), "shield-check", "quiet"),
             button("Dry run on a simulated platform…", lambda: win.show_function("controller", "play-local"), "play", "quiet"))

    for sp in (win.in_gain, *win.in_axis.values(), win.in_rot, win.in_force, win.in_maxtilt, win.in_hp, win.in_vib, win.in_imp, win.in_fade):
        sp.valueChanged.connect(lambda _v: win._motion_setting_changed())
    win.in_tilt.toggled.connect(lambda _on: win._motion_setting_changed())
    win.in_rate.currentTextChanged.connect(lambda _t: win._motion_setting_changed())
    return _stack(platform, strength, character, hand, more)


def effects_panel(win: StudioWindow) -> QWidget:
    add = Card("Add an effect", "", spacing=8)
    win.lbl_fx_summary = label("", "small", wrap=True)
    add.add(win.lbl_fx_summary)
    grid = QGridLayout()
    grid.setSpacing(theme.px(7))
    win.effect_tiles = {}
    for n, et in enumerate([*BUILTIN_TYPES.values(), None]):
        name = et.name if et is not None else ""
        tile = Tile(icons.EFFECTS.get(name, "puzzle"), "Your own…" if et is None else "DMX channel" if name == RAW_DMX else et.label.split(" / ")[0].split(" (")[0],
                    colour=et.colour if et is not None else "FG_MUTED", compact=True)
        tile.setToolTip("An effect type of your venue, by its name in the patch" if et is None else f"{et.label}: {et.description}")
        tile.clicked.connect(lambda _on=False, t=name: win.add_track(t) if t else win.add_custom_track())
        grid.addWidget(tile, n // 3, n % 3)
        win.effect_tiles[name] = tile
    add.body.addLayout(grid)

    found = Card("Found in the video", spacing=8)
    win.lbl_scene = label("", "small", wrap=True)
    win.btn_suggest = button("Suggest effects again", win.suggest_effects, "sparkles", tip=(
        "Drafts the effect lanes again from the analysis: wind, seat vibration, air blasts and strobe from the\n"
        "camera motion and the sound; rain, fog, heat, bubbles, snow, water and scent from the scenes.\n"
        "It asks before it replaces anything you have on those lanes."))
    found.add(win.lbl_scene, hrow(win.btn_suggest, None))

    bass = Card("Bass for shakers and subwoofers", spacing=6)
    win.lbl_bass = label("", "small", wrap=True)
    bass.add(win.lbl_bass, hrow(button("Its settings", lambda: win.timeline.choose_lane("view:audio"), "speaker", "quiet", "The sound lane's options"),
                                button("From another file…", win.bass_from_file_dialog, role="quiet"), None))

    trying = Card("Try them on the devices", spacing=8)
    win.lbl_patch = label("", "small", wrap=True)
    trying.add(win.lbl_patch,
               pair(button("Load a patch…", win.load_patch_dialog, "folder-open", tip="The venue's patch: its devices, their addresses and limits"),
                    button("Venue…", win.show_venue, "lightbulb", tip=(
                        "Make or change the venue patch, see its devices and its DMX with the film - simulated, or LIVE  [Ctrl+Shift+D]"))),
               button("Sound only, no patch", win.clear_patch, "volume-2", "quiet"))
    win.in_platforms = QLineEdit(", ".join(win.project.platform_ids))
    win.in_platforms.editingFinished.connect(win._platforms_changed)
    trying.add(under("Platforms", win.in_platforms, "Platform ids that have per-platform fixtures (wind, water, air), in the order of the patch"))
    win.chk_hold = Switch("Hold the levels while paused")
    win.chk_hold.setToolTip("While paused, keep the levels under the playhead on the devices - to set a fan speed or a\n"
                            "light level by eye. The limits still apply.")
    win.chk_hold.toggled.connect(win._hold_changed)
    win.in_fire_s = dspin(0.1, 10.0, 0.5, 0.1, " s", 1)
    win.in_fire_level = dspin(5, 100, 100, 5, " %", 0)
    trying.add(win.chk_hold, pair(under("Fire a device for", win.in_fire_s), under("at", win.in_fire_level)))
    win.fixtures = Table(["Fixture", "DMX", "Level", "State", ""], empty="The devices of the venue's patch")
    win.fixtures.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    win.fixtures.cellClicked.connect(win._fixture_clicked)
    win.fixtures.setMinimumHeight(theme.px(150))
    trying.add(win.fixtures)
    win.nodes = Table(["ESP32 board of", "Address", "Has · state"], 2)
    win.nodes.setFixedHeight(theme.px(84))
    win.nodes.setToolTip("The ESP32 boards of the patch. One that does not answer, or has no DMX line or no sound output,\n"
                         "is left out without an error; everything else keeps running.")
    win.nodes.setVisible(False)
    trying.add(win.nodes)
    win.lbl_live_status = label("", "small", wrap=True)
    trying.add(win.lbl_live_status)
    warn = QFrame()
    warn.setObjectName("warn")
    row = hrow(vbox(Sign("triangle-alert", "ATTENTION"), None), label("Live drives the real devices of the patch: fog, water, rain, heat, scent and strobe units will operate. "
                           "Clear the room of people who do not expect them.", "small", wrap=True), margins=(10, 9, 10, 9))
    row.setStretch(1, 1)
    warn.setLayout(row)
    trying.add(warn)

    more = Section("Effects in files")
    more.add(button("Import effects (.fx.json or .motion)…", win.import_effects_dialog, "file-input", "quiet"),
             button("Export the effects (.fx.json)…", win.export_effects_dialog, "file-output", "quiet"))
    for text, icon, what in (("Check a file's effects against a venue…", "shield-check", "check"), ("Play a file's effects on the devices…", "play", "play"),
                             ("Put effects into a motion file…", "file-plus", "embed"), ("Copy the effects out of a motion file…", "copy", "extract"),
                             ("Remove the effects from a motion file…", "scissors", "strip")):
        more.add(button(text, lambda w=what: win.show_function("fx", w), icon, "quiet"))
    note = label("Suggested effects are a draft: look at every lane before the programme goes to an audience. Each venue limits how long and how "
                 "often its devices run; the limits are applied at playback whatever the file asks for.", "hint", wrap=True)
    return _stack(add, found, bass, trying, more, note)


def check_panel(win: StudioWindow) -> QWidget:
    what = Card("In the file", spacing=8)
    win.export_rows = {}
    for key, icon, text in (("motion", "move-3d", "Motion"), ("sound", "audio-lines", "Vibration and bass"), ("effects", "sparkles", "Effects")):
        sign = vbox(Sign(icon), None)
        about = label("", "small", wrap=True)
        win.export_rows[key] = about
        row = hrow(sign, 2, vbox(label(text), about, spacing=0))
        row.setStretch(2, 1)
        what.body.addLayout(row)
    what.add(hrow(button("Effects only (.fx.json)…", win.export_effects_dialog, "file-output", "quiet"), None))

    done = Card("What next", spacing=8)
    win.lbl_exported = label("Export it first: one .motion file with everything.", "small", wrap=True)
    done.add(win.lbl_exported)
    win.btn_server = Tile("theater", "Add it to the theatre", "Under a code, together with its video", "CYAN", raised=True)
    win.btn_server.setToolTip("The theatre on this computer: start the Control Server, add videos under their codes,\n"
                              "see the headsets and platforms, play a code  [Ctrl+Shift+K]")
    win.btn_server.clicked.connect(lambda _on=False: win.send_to_server())
    dry = Tile("play", "Dry run", "Plays the file on a simulated platform", "SUCCESS", raised=True)
    dry.clicked.connect(lambda _on=False: win.show_function("controller", "play-local", **({"motion": win.last_export} if win.last_export else {})))
    other = Tile("shield-check", "Another platform", "Does this file suit it?", "ATTENTION", raised=True)
    other.clicked.connect(lambda _on=False: win.show_function("extract", "validate", **({"motion": win.last_export} if win.last_export else {})))
    done.add(win.btn_server, dry, other)
    win.next_tiles = [win.btn_server, dry, other]
    return _stack(what, done)


# ================================================================ what is selected on the timeline
def selection_card(win: StudioWindow) -> Card:
    card = Card(spacing=8)
    win.insp_title = card.title
    win.insp_title.setVisible(True)
    card.head.addWidget(icon_button("x", win.deselect, "Nothing selected", size=14))
    card.body.insertLayout(0, card.head)
    win.insp_about = label("", "small", wrap=True)                 # what this lane is and the limit that applies to it
    win.insp_hint = label("", "hint", wrap=True)
    card.add(win.insp_about, win.insp_hint)

    # --- a cue (or several)
    win.box_cue = QWidget()
    win.cue_start = dspin(0, 86400, 0, 0.1, " s", 3)
    win.cue_duration = dspin(0.04, 86400, 1, 0.1, " s", 3)
    win.cue_level = dspin(2, 100, 100, 5, " %", 0)
    win.cue_fade_in = dspin(0, 3600, 0, 0.1, " s", 3)
    win.cue_fade_out = dspin(0, 3600, 0, 0.1, " s", 3)
    win.cue_param = dspin(0, 100, 0, 1, "", 1)
    win.row_cue_param = ValueRow("", win.cue_param)
    win.cue_param_label = win.row_cue_param.name
    win.cue_label = QLineEdit()
    win.cue_label.setPlaceholderText("a note, shown on the cue")
    win.box_cue.setLayout(vbox(
        ValueRow("Level", win.cue_level), win.row_cue_param,
        pair(under("Start", win.cue_start), under("Duration", win.cue_duration)),
        pair(under("Fade in", win.cue_fade_in), under("Fade out", win.cue_fade_out)), win.cue_label, spacing=10))
    for name, sp in (("t", win.cue_start), ("duration", win.cue_duration), ("level", win.cue_level),
                     ("fade_in", win.cue_fade_in), ("fade_out", win.cue_fade_out), ("param", win.cue_param)):
        sp.valueChanged.connect(lambda _v, n=name: win._apply_cue(n))
    win.cue_label.editingFinished.connect(lambda: win._apply_cue("label"))
    card.add(win.box_cue)

    # --- a curve point
    win.box_point = QWidget()
    win.pt_time = dspin(0, 86400, 0, 0.1, " s", 3)
    win.pt_value = dspin(-100, 200, 0, 5, " %", 0)
    win.box_point.setLayout(pair(under("Time", win.pt_time), under("Value", win.pt_value)))
    win.pt_time.valueChanged.connect(lambda _v: win._apply_point())
    win.pt_value.valueChanged.connect(lambda _v: win._apply_point())
    card.add(win.box_point)

    # --- the track of the current lane
    win.box_track = QWidget()
    win.trk_label = QLineEdit()
    win.trk_enabled = Switch("Plays")
    win.trk_enabled.setToolTip("Off: the lane stays in the file and is left out of the show")
    win.trk_param = dspin(0, 100, 1, 1, "", 1)
    win.row_trk_param = ValueRow("", win.trk_param)
    win.trk_param_label = win.row_trk_param.name
    win.trk_universe = QSpinBox()
    win.trk_universe.setRange(1, 63999)
    win.trk_channel = QSpinBox()
    win.trk_channel.setRange(1, 512)
    win.row_trk_dmx = QWidget()
    dmx = pair(under("DMX universe", win.trk_universe), under("DMX channel", win.trk_channel))
    dmx.setContentsMargins(0, 0, 0, 0)
    win.row_trk_dmx.setLayout(dmx)
    win.btn_trk_scale = button("Scale…", win.scale_lane_dialog, tip="Make everything on this lane stronger or weaker by a percentage")
    win.btn_trk_clear = button("Clear", win.clear_current_lane, tip="Remove what is on this lane")
    win.btn_trk_delete = button("Delete", win.delete_current_track, role="danger", tip="Remove this lane and what is on it")
    win.box_track.setLayout(vbox(win.trk_enabled, under("Name", win.trk_label), win.row_trk_param, win.row_trk_dmx,
                                 hrow(win.btn_trk_scale, win.btn_trk_clear, None, win.btn_trk_delete), spacing=10))
    win.trk_label.editingFinished.connect(lambda: win._apply_track("label"))
    win.trk_enabled.clicked.connect(lambda: win._apply_track("enabled"))
    win.trk_param.valueChanged.connect(lambda _v: win._apply_track("param"))
    win.trk_universe.valueChanged.connect(lambda _v: win._apply_track("dmx"))
    win.trk_channel.valueChanged.connect(lambda _v: win._apply_track("dmx"))
    card.add(win.box_track)

    # --- a motion lane (the intensity, or one of the six axes)
    win.box_motion = QWidget()
    win.axis_amount = dspin(0, 3, 1, 0.05, " ×", 2)
    win.row_axis_amount = ValueRow("Automatic motion", win.axis_amount, (
        "How strongly the automatic motion from the video moves this axis (0 switches it off).\n"
        "The platform's limits apply whatever is set here."))
    win.axis_amount_label = win.row_axis_amount.name
    win.axis_amount.valueChanged.connect(lambda _v: win._apply_axis_amount())
    win.btn_gesture = QToolButton()
    win.btn_gesture.setText("Insert a gesture")
    win.btn_gesture.setToolTip("A ready-made movement at the playhead")
    win.btn_gesture.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    win.btn_gesture.setMenu(win.menu_gesture)
    win.box_motion.setLayout(vbox(win.row_axis_amount, hrow(win.btn_gesture, button("Clear the drawing", win.clear_current_lane, tip="Remove what was drawn on this lane"), None),
                                  spacing=10))
    card.add(win.box_motion)

    # --- the sound lane: the bass track for subwoofers / bass shakers
    win.box_sound = QWidget()
    win.chk_bass = Switch("Bass track in the file")
    win.chk_bass.setToolTip("The low part of the sound track, played by subwoofers or bass shakers in step with the show")
    win.chk_bass.setChecked(win.project.bass_wanted)
    win.chk_bass.toggled.connect(win._bass_changed)
    win.in_bass_cut = dspin(40, 200, win.project.bass_cutoff_hz, 10, " Hz", 0)
    win.in_bass_cut.valueChanged.connect(win._bass_changed)
    win.box_sound.setLayout(vbox(win.chk_bass, ValueRow("Up to", win.in_bass_cut, "Low-pass: what is above stays out of the bass track"),
                                 hrow(button("Bass from another file…", win.bass_from_file_dialog, "file-input"), None), spacing=10))
    card.add(win.box_sound)
    return card
