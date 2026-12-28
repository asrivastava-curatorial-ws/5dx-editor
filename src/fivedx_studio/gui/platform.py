"""The Platforms page: ready-made platform examples and your own profiles, and a bench to test one - in the
3D view, on a simulated board, or on the real one: move one actuator after the other, move the platform to a
pose, check the profile, dry-run a programme.

Every movement is a command of its own (``5dx controller nudge``, ``pose`` …) in a process of its own, with the
profile's limits; it goes back to where it was, and the board is free again afterwards.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fivedx_motion.kinematics import AXES
from fivedx_motion.platform_config import PlatformConfig, PlatformConfigError, load_platform_config
from fivedx_motion.transport import BOARDS, TransportError, list_serial_ports, serial_address, split_serial_address

from .. import commands, platforms
from ..platforms import Example
from . import theme
from .boxes import Box
from .files import open_file, save_file
from .jobs import JobView
from .views import PlatformView
from .widgets import (
    Card,
    Elided,
    Header,
    RowPainter,
    Segmented,
    Sign,
    axis_text,
    button,
    hrow,
    icon_button,
    label,
    vbox,
)

AXIS_WORDS = {"surge": "forward / back", "sway": "left / right", "heave": "up / down", "roll": "tilt left / right", "pitch": "nose up / down",
              "yaw": "turn left / right"}
STEPS = 500                                      # of a slider, to each side
SIMULATED, AS_PROFILE, USB, NETWORK = range(4)


class BoardChoice(QWidget):
    """Which board the test uses: none, the profile's, one on a USB port, one on the network."""

    def __init__(self) -> None:
        super().__init__()
        self.how = QComboBox(self)
        for text in ("Simulated: no board needed", "The board the profile names", "A board on a USB cable", "A board on the network"):
            self.how.addItem(text)
        self.how.setAccessibleName("Board")
        self.how.currentIndexChanged.connect(self._show)
        self.port = QComboBox(self)
        self.port.setEditable(True)
        self.port.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.port.setAccessibleName("USB port")
        self.kind = QComboBox(self)
        self.kind.setAccessibleName("Kind of board")
        for board in BOARDS.values():
            self.kind.addItem(board.title, board.name)
        self.again = icon_button("refresh-cw", self.look, "List the USB ports anew - after plugging the board in", size=16)
        self.address = QLineEdit(self)
        self.address.setPlaceholderText("udp://192.168.10.101:47000")
        self.said = Elided("", "small")
        usb = hrow(self.port, self.kind, self.again, spacing=6)
        usb.setStretch(0, 1)
        self.setLayout(vbox(self.how, usb, self.address, self.said, spacing=6))
        self.look()
        self._show()

    def look(self) -> None:
        typed = self.port.currentText()
        self.port.clear()
        try:
            found = list_serial_ports()
        except TransportError:
            found = []
        for p in found:
            self.port.addItem(p.label(), p.device)
        if found and found[0].board:
            self.kind.setCurrentIndex(max(0, self.kind.findData(found[0].board)))
        if not found:
            self.port.setEditText(typed)
        edit = self.port.lineEdit()
        if edit is not None:
            edit.setPlaceholderText("no port found: plug it in, or type it")

    def choose_port(self, device: str, board: str) -> None:
        index = self.port.findData(device)
        if index >= 0:
            self.port.setCurrentIndex(index)
        else:
            self.port.setCurrentIndex(-1)
            self.port.setEditText(device)
        self.kind.setCurrentIndex(max(0, self.kind.findData(board)))

    def _show(self) -> None:
        how = self.how.currentIndex()
        for w in (self.port, self.kind, self.again):
            w.setVisible(how == USB)
        self.address.setVisible(how == NETWORK)
        self.said.setVisible(how == AS_PROFILE)

    def of_profile(self, cfg: PlatformConfig) -> None:
        self.said.setText(cfg.address or "simulated")

    def profile_text(self, text: str) -> str:
        """The profile with this choice in it. Raises ``TransportError`` when something is missing."""
        how = self.how.currentIndex()
        if how == AS_PROFILE:
            return text
        return platforms.with_board(text, None if how == SIMULATED else self.chosen_address())

    def chosen_address(self) -> str:
        """The address of the chosen board; "" for none, or the profile's own."""
        how = self.how.currentIndex()
        if how == USB:
            chosen = self.port.currentText().strip()
            device = next((str(self.port.itemData(i)) for i in range(self.port.count()) if self.port.itemText(i) == chosen), chosen.split("  -  ")[0].strip())
            return serial_address(device, str(self.kind.currentData()))
        if how == NETWORK:
            address = self.address.text().strip()
            if not address:
                raise TransportError("the board's address is missing, e.g. udp://192.168.10.101:47000")
            return address
        return ""


class PlatformWindow(QWidget):
    def __init__(self, main: Any = None) -> None:
        super().__init__(None)
        self.main = main
        self.example: Example | None = None
        self.ask: Callable[..., bool] = lambda *what: Box.ask(self, *what)
        self._queue: list[tuple[int, float]] = []       # actuators still to move
        self.setObjectName("window")
        self.setWindowTitle("Platforms")
        self._build()
        theme.adopt(self)
        self.resize(1320, 880)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(1400)
        self._settle.timeout.connect(self._pose_changed)
        self.refresh_list()
        first = next((e for e in platforms.examples() if e.file.stem == "servo-6dof-micro-arduino"), None) or platforms.examples()[0]
        self.show_profile(first)

    # ------------------------------------------------------------------ building
    def _build(self) -> None:
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        self.head = Header("Platforms", "Ready-made ones and yours. Try one in the 3D view, on a simulated board, or on the real one.")
        self.btn_use = button("Use in the Editor", self.use, "check", "primary",
                              "Programmes are then made and checked for this platform, on the board chosen below.\n"
                              "An example is copied to your own folder (5Dx/platforms) first.")
        self.btn_copy = button("Save a copy…", self.copy_dialog, "save", tip="This profile, with the board chosen below, as a file of your own")
        self.btn_edit = button("Edit…", self.edit, "file-cog", tip="The profile's text: measurements, limits, address")
        self.btn_theatre = button("Add to the theatre…", self.add_to_theatre, "theater",
                                  tip="One more platform for the shows of this computer's Control Server, on the board chosen below")
        self.btn_theatre.setVisible(self.main is not None)
        self.head.add(self.btn_edit, self.btn_copy, self.btn_theatre, self.btn_use)
        whole.addWidget(self.head)
        split = QSplitter(Qt.Orientation.Horizontal, self)
        split.setContentsMargins(theme.px(14), 0, theme.px(14), theme.px(14))
        split.setChildrenCollapsible(False)

        left = Card(spacing=8)
        self.search = QLineEdit(left)
        self.search.setPlaceholderText("Search: servo, three, hydraulic, arduino …")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        left.add(hrow(self.search, icon_button("folder-open", self.open_dialog, "Open a profile file…", size=16), spacing=4))
        self.tree = QTreeWidget(left)
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setHeaderLabels(["Platform", "Board"])
        self.tree.setIndentation(0)
        self.tree.setItemsExpandable(False)
        self.tree.setItemDelegate(RowPainter(self.tree))
        self.tree.setMouseTracking(True)
        self.tree.setColumnHidden(1, True)                   # (painted beside the name)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left.setMinimumWidth(theme.px(330))
        self.tree.currentItemChanged.connect(self._chosen)
        left.body.addWidget(self.tree, 1)
        split.addWidget(left)

        right = QWidget(split)
        lay = QVBoxLayout(right)
        lay.setContentsMargins(theme.px(4), 0, 0, 0)
        lay.setSpacing(theme.px(8))
        self.title = label("", "title")
        self.what = Elided("", "small")
        lay.addLayout(vbox(self.title, self.what, spacing=1))
        upper, lower = QSplitter(Qt.Orientation.Horizontal), QSplitter(Qt.Orientation.Horizontal)
        for part in (upper, lower):
            part.setChildrenCollapsible(False)
        self.view = PlatformView(right)
        self.view.setMinimumHeight(theme.px(200))
        upper.addWidget(self.view)
        upper.addWidget(self._pose_card())
        upper.setSizes([theme.px(560), theme.px(400)])
        lower.addWidget(self._test_card())
        lower.addWidget(self._info_card())
        lower.setSizes([theme.px(480), theme.px(480)])
        parts = QSplitter(Qt.Orientation.Vertical)
        parts.setChildrenCollapsible(False)
        parts.addWidget(upper)
        parts.addWidget(lower)
        parts.setSizes([theme.px(360), theme.px(330)])
        lay.addWidget(parts, 1)
        split.addWidget(right)
        split.setSizes([theme.px(370), theme.px(960)])
        split.setStretchFactor(1, 1)
        whole.addWidget(split, 1)

    def _pose_card(self) -> QWidget:
        self.btn_neutral = button("Neutral", self.neutral, "rotate-ccw", "plain", "All sliders to the middle")
        card = Card("Pose", "", self.btn_neutral, spacing=6)
        self.pose_grid = QGridLayout()
        self.pose_grid.setHorizontalSpacing(theme.px(10))
        self.pose_grid.setVerticalSpacing(theme.px(7))
        self.sliders: dict[str, QSlider] = {}
        self.slider_rows: dict[str, tuple[QWidget, ...]] = {}
        self.values: dict[str, QLabel] = {}
        for n, axis in enumerate(AXES):
            name = label(axis.capitalize())
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setObjectName("centred")
            slider.setRange(-STEPS, STEPS)
            slider.setAccessibleName(axis)
            slider.valueChanged.connect(self._pose_changed)
            value = label("", "small")
            value.setMinimumWidth(theme.px(66))
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            for k, w in enumerate((name, slider, value)):
                w.setToolTip(AXIS_WORDS[axis])
                self.pose_grid.addWidget(w, n, k)
            self.sliders[axis], self.values[axis] = slider, value
            self.slider_rows[axis] = (name, slider, value)
        card.body.addLayout(self.pose_grid)
        card.body.addStretch(1)
        self.reach = label("", "ok", wrap=True)
        self.btn_pose = button("Move there and back", self.move_to_pose, "play", tip="The board chosen below: go to this pose gently, stay 3 s, go back to neutral")
        card.add(self.reach, hrow(self.btn_pose, None))
        card.setMinimumWidth(theme.px(280))
        return card

    def _test_card(self) -> QWidget:
        card = Card("Test it", spacing=9)
        self.board = BoardChoice()
        card.add(self.board)
        self.lbl_nudge = label("Move one actuator", "small")
        row = QHBoxLayout()
        row.setSpacing(theme.px(5))
        self.nudges: list[QPushButton] = []
        for i in range(1, 7):
            b = button(str(i), lambda n=i: self.nudge(n), role="tight")
            b.setFixedWidth(theme.px(34))
            row.addWidget(b)
            self.nudges.append(b)
        self.step = QDoubleSpinBox()
        self.step.setRange(-90, 90)
        self.step.setDecimals(0)
        self.step.setValue(10)
        self.step.setFixedWidth(theme.px(76))
        self.step.setAccessibleName("How far")
        self.step.setToolTip("How far; with a minus sign the other way")
        row.addWidget(self.step)
        row.addStretch(1)
        self.btn_all = button("All, one after the other", self.nudge_all, "list")
        card.add(self.lbl_nudge, row, hrow(self.btn_all, None))
        self.btn_check = button("Check the profile", self.check, "shield-check", "quiet")
        self.btn_dry = button("Dry-run a programme", self.dry_run, "play", "quiet",
                              "Plays the open .motion file through this platform's limits and simulated actuators, as fast as it goes")
        card.add(hrow(self.btn_check, self.btn_dry, None, spacing=4))
        card.body.addStretch(1)
        self.lbl_warn = QFrame()
        self.lbl_warn.setObjectName("warn")
        words = hrow(vbox(Sign("triangle-alert", "ATTENTION"), None),
                     label("With a real board the actuators move. No rods on the first time, nobody on the platform, a hand near the switch.", "small", wrap=True),
                     margins=(10, 8, 10, 8))
        words.setStretch(1, 1)
        self.lbl_warn.setLayout(words)
        card.add(self.lbl_warn)
        card.setMinimumWidth(theme.px(330))
        return card

    def _info_card(self) -> QWidget:
        """What this platform is; while and after a test, what the board said."""
        self.info = Segmented([("about", "About it"), ("output", "Output")])
        self.info.setFixedWidth(theme.px(190))
        card = Card("", "", self.info, spacing=8)
        self.about = label("", "small", wrap=True)
        self.about.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.about.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(self.about)
        self.job = JobView("Test")
        self.job.state_changed.connect(self._running)
        pages = QStackedWidget()
        pages.addWidget(area)
        pages.addWidget(self.job)
        self.info.currentIndexChanged.connect(pages.setCurrentIndex)
        self.board.how.currentIndexChanged.connect(self._running)
        card.body.addWidget(pages, 1)
        card.setMinimumWidth(theme.px(300))
        return card

    # ------------------------------------------------------------------ the list
    def refresh_list(self) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        tops: dict[str, QTreeWidgetItem] = {}
        for e in (*platforms.own_profiles(), *platforms.examples()):
            top = tops.get(e.group)
            if top is None:
                top = tops[e.group] = QTreeWidgetItem([e.group])
                top.setFlags(Qt.ItemFlag.ItemIsEnabled)
                self.tree.addTopLevelItem(top)
                top.setFirstColumnSpanned(True)
            item = QTreeWidgetItem([e.name, e.board])
            item.setToolTip(0, f"{e.name}\n{platforms.movement_of(e.config)}\n{e.file.name}")
            item.setData(0, Qt.ItemDataRole.UserRole, e)
            top.addChild(item)
        self.tree.expandAll()
        self.tree.blockSignals(False)
        self._filter(self.search.text())

    def _items(self) -> list[QTreeWidgetItem]:
        return [item for top in self._tops() for item in self._below(top)]

    def _below(self, top: QTreeWidgetItem) -> list[QTreeWidgetItem]:
        return [item for item in (top.child(k) for k in range(top.childCount())) if item is not None]

    def _tops(self) -> list[QTreeWidgetItem]:
        return [top for top in (self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())) if top is not None]

    def _filter(self, text: str) -> None:
        words = text.lower().split()
        for item in self._items():
            e: Example = item.data(0, Qt.ItemDataRole.UserRole)
            hay = f"{e.group} {e.name} {e.board} {e.file.stem} {platforms.movement_of(e.config)} {e.about}".lower()
            item.setHidden(not all(w in hay for w in words))
        for top in self._tops():
            top.setHidden(all(item.isHidden() for item in self._below(top)))

    def _chosen(self, item: QTreeWidgetItem | None, _old: QTreeWidgetItem | None = None) -> None:
        e = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if isinstance(e, Example) and e is not self.example:
            self.show_profile(e)

    def open_dialog(self) -> None:
        path = open_file(self, "Platform profile", str(platforms.own_folder()), "Platform profile (*.toml)")
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> bool:
        try:
            cfg = load_platform_config(path)
        except (PlatformConfigError, OSError) as exc:
            Box.tell(self, "This profile cannot be used", str(exc))
            return False
        self.show_profile(Example(Path(path), cfg, "", platforms.about(Path(path).read_text(encoding="utf-8"))))
        return True

    def test(self, path: str, address: str = "", simulated: bool = False) -> None:
        """A profile with the board it is used with: the theatre's platform on the bench."""
        if not self.open_path(path):
            return
        usb = split_serial_address(address) if address else None
        self.board.how.setCurrentIndex(SIMULATED if simulated else USB if usb else NETWORK if address else AS_PROFILE)
        if usb:
            self.board.choose_port(*usb)
        elif address:
            self.board.address.setText(address)

    # ------------------------------------------------------------------ the chosen profile
    def show_profile(self, e: Example) -> None:
        self.example = e
        cfg = e.config
        for item in self._items():
            other: Example = item.data(0, Qt.ItemDataRole.UserRole)
            if other.file == e.file:
                self.tree.blockSignals(True)
                self.tree.setCurrentItem(item)
                self.tree.blockSignals(False)
        self.title.setText(e.name)
        self.what.setText(f"{platforms.movement_of(cfg)}   ·   {e.board}   ·   {e.file.name}")
        self.about.setText(e.about)
        self.board.of_profile(cfg)
        self.view.set_profile(cfg)
        for i, axis in enumerate(AXES):
            for w in self.slider_rows[axis]:
                w.setVisible(bool(cfg.geometry.dof_mask[i]))
        unit = "°" if cfg.actuators.rotary else " mm"
        self.step.setSuffix(unit)
        for i, b in enumerate(self.nudges):
            b.setVisible(i < cfg.legs and cfg.control != "onoff")
            b.setToolTip(f"Move actuator {i + 1} this far, stay a second, go back")
        for w in (self.lbl_nudge, self.btn_all, self.step):
            w.setVisible(cfg.control != "onoff")
        self.neutral()
        self._running()

    def pose(self) -> np.ndarray:
        assert self.example is not None
        limits = self.example.config.limits
        out = np.zeros(6)
        for i, axis in enumerate(AXES):
            v = self.sliders[axis].value() / STEPS
            out[i] = v * (limits.position_max[i] if v >= 0 else -limits.position_min[i])
        return out

    def neutral(self) -> None:
        for s in self.sliders.values():
            s.blockSignals(True)
            s.setValue(0)
            s.blockSignals(False)
        self._pose_changed()

    def _pose_changed(self, _value: int = 0) -> None:
        if self.example is None:
            return
        cfg, pose = self.example.config, self.pose()
        self.view.set_state(pose)
        for i, axis in enumerate(AXES):
            self.values[axis].setText(axis_text(i, pose[i], 1))
        act = cfg.actuators
        lengths = cfg.geometry.leg_lengths(pose + cfg.calibration.zero_offsets)
        inside = bool(np.all(lengths >= act.usable_min()) and np.all(lengths <= act.usable_max()))
        self.reach.setText("Every actuator within its range" if inside else "Out of reach: an actuator would have to go too far")
        role = "ok" if inside else "danger"
        if self.reach.objectName() != role:
            self.reach.setObjectName(role)
            self.reach.style().polish(self.reach)
        self.inside = inside
        self._running()

    # ------------------------------------------------------------------ using it
    def text(self) -> str:
        assert self.example is not None
        return self.board.profile_text(self.example.file.read_text(encoding="utf-8"))

    def _say(self, text: str, kind: str = "bad") -> None:
        self.job.console.line(text, kind)
        self.info.setCurrentText("output")

    def use(self) -> str | None:
        """Copy an example to the user's own folder, with the chosen board, and make programmes for it."""
        e = self.example
        if e is None:
            return None
        try:
            text = self.text()
        except (TransportError, PlatformConfigError) as exc:
            self._say(str(exc))
            return None
        target = platforms.own_folder() / e.file.name
        same = e.file.resolve() == target.resolve()
        if same and text == e.file.read_text(encoding="utf-8"):
            path = target
        elif e.file.parent != platforms.FOLDER and not same and text == e.file.read_text(encoding="utf-8"):
            path = e.file                                    # a file of the user's own, unchanged: used where it is
        else:
            replace = True
            if target.exists() and target.read_text(encoding="utf-8") != text:
                replace = self.ask("Replace your platform?", f"{target.name} is in your platforms already, and it is different from this one.",
                                   "Replace it", True, "Use the one there")
            path = platforms.own_copy(e.file, text, replace)
        if self.main is not None:
            self.main._guarded(lambda: self.main._load_profile(str(path)))
        self._say(f"The Editor now uses {path}", "good")
        self.refresh_list()
        return str(path)

    def add_to_theatre(self) -> None:
        e = self.example
        if e is None:
            return
        try:
            address = self.board.chosen_address()
        except TransportError as exc:
            self._say(str(exc))
            return
        path = str(platforms.own_copy(e.file))
        self.refresh_list()
        self.main.show_server().add_platform(path, address, self.board.how.currentIndex() == SIMULATED)

    def copy_dialog(self) -> None:
        if self.example is None:
            return
        path = save_file(self, "Save a copy", str(platforms.own_folder() / self.example.file.name), "Platform profile (*.toml)")
        if path:
            self.copy_to(path)

    def copy_to(self, path: str) -> None:
        try:
            text = self.text()
        except (TransportError, PlatformConfigError) as exc:
            self._say(str(exc))
            return
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text, encoding="utf-8")
        self._say(f"Written: {path}", "good")
        self.refresh_list()

    def edit(self) -> None:
        """The text of the user's own copy: an example inside the program stays as it is."""
        if self.example is not None and self.main is not None:
            path = platforms.own_copy(self.example.file)
            editor = self.main.show_config("platform", str(path))
            editor.on_saved = self._edited
            self.refresh_list()
            self.open_path(str(path))

    def _edited(self, path: str) -> None:
        self.refresh_list()
        self.open_path(path)

    # ------------------------------------------------------------------ the test
    def _test_file(self) -> str | None:
        """The profile with the chosen board, as the commands read it."""
        assert self.example is not None
        try:
            text = self.text()
        except (TransportError, PlatformConfigError) as exc:
            self._say(str(exc))
            return None
        if self.board.how.currentIndex() == AS_PROFILE:
            return str(self.example.file)
        path = platforms.own_folder().parent / "platform-test.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def _run(self, *name: str, **values: Any) -> bool:
        if self.job.running:
            return False
        command = commands.find(*name)
        self.info.setCurrentText("output")
        self.job.run(command.argv(values), command.text(values))
        return True

    def nudge(self, actuator: int, by: float | None = None) -> None:
        self._queue = []
        self._nudge(actuator, self.step.value() if by is None else by)

    def _nudge(self, actuator: int, by: float) -> None:
        path = self._test_file()
        if path is None or by == 0:
            return
        self._show_nudge(actuator - 1, by)
        self.job.on_end = self._next
        self._run("controller", "nudge", platform=path, actuator=str(actuator), by=f"{by:g}", hold="1")

    def nudge_all(self) -> None:
        if self.example is not None and not self.job.running:
            self._queue = [(i, self.step.value()) for i in range(2, self.example.config.legs + 1)]
            self._nudge(1, self.step.value())

    def _next(self, code: int) -> None:
        if code != 0 or (self.job.job is not None and self.job.job.stopping):
            self._queue = []
        elif self._queue:
            actuator, by = self._queue.pop(0)
            QTimer.singleShot(0, lambda: self._nudge(actuator, by))

    def _show_nudge(self, i: int, by: float) -> None:
        """What the top plate does when one actuator moves, in the 3D view."""
        assert self.example is not None
        cfg = self.example.config
        geo = cfg.geometry
        lengths = geo.neutral_lengths().copy()
        lengths[i] += math.radians(by) * float(geo.arms.sign[i]) if geo.arms is not None else by / 1000
        try:
            self.view.set_state(geo.forward(lengths))
        except ValueError:                                  # more actuators than axes: one alone cannot move it
            return
        self._settle.start()

    def move_to_pose(self) -> None:
        path = self._test_file()
        if path is not None:
            self.job.on_end = None
            self._run("controller", "pose", platform=path, pose=",".join(f"{v:.6g}" for v in self.pose()), hold="3")

    def check(self) -> None:
        if self.example is not None:
            self.job.on_end = None
            self._run("controller", "check-platform", platform=str(self.example.file))

    def dry_run(self) -> None:
        known = self.main.show_tools(visible=False).known() if self.main is not None else {}
        motion = str(known.get("motion") or "")
        if not motion:
            motion = open_file(self, "Programme to try", "", commands.MOTION)
        if motion and self.example is not None:
            self.job.on_end = None
            self._run("controller", "play-local", file=motion, platform=str(self.example.file))

    def _running(self, _index: int = 0) -> None:
        busy = self.job.running if hasattr(self, "job") else False
        for w in (*self.nudges, self.btn_all, self.btn_check, self.btn_dry):
            w.setEnabled(not busy)
        self.btn_pose.setEnabled(not busy and getattr(self, "inside", True))
        self.lbl_warn.setVisible(self.board.how.currentIndex() != SIMULATED)

    def closeEvent(self, event: Any) -> None:
        self._queue = []
        self.job.stop()
        super().closeEvent(event)
