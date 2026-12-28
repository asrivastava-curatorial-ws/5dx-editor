"""The preferences: the look, your folder, your platform. What is changed applies at once and is kept."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from .. import preferences
from ..theatre import ENV_FOLDER, default_folder
from . import theme
from .files import choose_folder, open_file
from .widgets import Card, Header, Segmented, Switch, _Ring, button, hrow, label, vbox


class Swatch(_Ring, QAbstractButton):
    """A colour to choose."""

    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(name)
        self.setAccessibleName(name)
        self.setFixedSize(theme.px(38), theme.px(38))

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill = theme.ACCENTS[self.name][1 if theme.SCHEME == "dark" else 3]
        whole = QRectF(self.rect())
        if self.isChecked() or self.ring:
            p.setPen(QPen(QColor(theme.FG if self.isChecked() else theme.ACCENT), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(whole.adjusted(2, 2, -2, -2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fill))
        m = theme.px(7)
        p.drawEllipse(whole.adjusted(m, m, -m, -m))
        p.end()


class PreferencesPage(QWidget):
    def __init__(self, main: Any) -> None:
        super().__init__()
        self.main = main
        self.setObjectName("window")
        self.setWindowTitle("Preferences")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.head = Header("Preferences", "What is changed here applies at once and is kept for the next start.")
        outer.addWidget(self.head)
        inner = QWidget()
        across = QHBoxLayout(inner)
        across.setContentsMargins(theme.px(14), 0, theme.px(14), theme.px(14))
        column = QWidget()
        column.setMaximumWidth(theme.px(820))
        box = QVBoxLayout(column)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(theme.px(10))
        for card in (self._look(), self._folder(), self._platform(), self._rest()):
            box.addWidget(card)
        box.addStretch(1)
        across.addWidget(column, 10)
        across.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(inner)
        outer.addWidget(area, 1)
        self.refresh()

    # ------------------------------------------------------------------ the cards
    @staticmethod
    def _row(title: str, text: str, *controls: QWidget) -> QWidget:
        """What it is on the left, the choice on the right."""
        out = QWidget()
        words = vbox(label(title), label(text, "hint", wrap=True), spacing=1)
        row = hrow(words, 12, *controls)
        row.setStretch(0, 1)
        out.setLayout(row)
        return out

    def _look(self) -> QWidget:
        prefs = self.main.prefs
        card = Card("Look", spacing=14)
        self.scheme = Segmented([("dark", "Dark"), ("light", "Light")], icons_=("moon", "sun"))
        self.scheme.setFixedWidth(theme.px(210))
        self.scheme.setCurrentText(prefs.scheme)
        self.scheme.currentTextChanged.connect(lambda name: self.main.set_look(scheme=name))
        swatches = QWidget()
        row = hrow(spacing=2)
        self.accents: dict[str, Swatch] = {}
        for name in theme.ACCENTS:
            s = Swatch(name)
            s.setChecked(name == (prefs.accent or theme.DEFAULT_ACCENT))
            s.clicked.connect(lambda _on=False, n=name: self.main.set_look(accent=n))
            row.addWidget(s)
            self.accents[name] = s
        swatches.setLayout(row)
        self.size_ = Segmented([(f"{s:g}", f"{s * 100:.0f} %") for s in theme.SCALES])
        self.size_.setFixedWidth(theme.px(330))
        self.size_.setCurrentText(f"{prefs.scale:g}")
        self.size_.currentTextChanged.connect(self._size)
        self.lbl_size = label("", "note", wrap=True)
        self.lbl_size.hide()
        self.menu_bar = Switch()
        self.menu_bar.setAccessibleName("Menu bar")
        self.menu_bar.setChecked(prefs.menu_bar)
        self.menu_bar.clicked.connect(lambda _on=False: self.main.act_menu_bar.trigger())
        self.main.act_menu_bar.toggled.connect(self.menu_bar.setChecked)
        card.add(self._row("Brightness", "Dark is easier on the eyes in a dim room, light on a sunny desk.", self.scheme),
                 self._row("Colour", "Of what is chosen and of what to press next.", swatches),
                 self._row("Size", "Of letters, buttons and everything else.", self.size_), self.lbl_size,
                 self._row("Menu bar", "The classic menus above the window. They are always behind the button with the three lines, at the top right.  [Ctrl+M]", self.menu_bar))
        return card

    def _folder(self) -> QWidget:
        card = Card("Your folder", spacing=10)
        self.lbl_folder = label("", "code")
        self.lbl_folder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_folder_note = label("", "hint", wrap=True)
        self.btn_folder = button("Another folder…", self.choose_folder, "folder")
        self.btn_folder_usual = button("The usual one", lambda: self.set_folder(""), "rotate-ccw", "plain", "5Dx in your home folder")
        card.add(self.lbl_folder, self.lbl_folder_note, hrow(self.btn_folder, button("Open it", self.open_folder, "external-link", "plain"), self.btn_folder_usual, None))
        return card

    def _platform(self) -> QWidget:
        card = Card("Your platform", "Every new programme starts with it. A project keeps the platform it was made for.", spacing=10)
        self.lbl_profile = label("", wrap=True)
        self.btn_profile = button("The one the Editor uses now", self.take_profile, "check")
        self.btn_profile_none = button("The program's own example", lambda: self.set_profile(""), "rotate-ccw", "plain")
        card.add(self.lbl_profile, hrow(self.btn_profile, button("Choose a file…", self.choose_profile, "folder-open", "plain"),
                                        button("Platforms…", lambda: self.main.go("platforms"), "boxes", "plain"), self.btn_profile_none, None))
        return card

    def _rest(self) -> QWidget:
        card = Card("Kept on this computer", spacing=8)
        where = label(f"These preferences: {preferences.default_path()}", "small", wrap=True)
        where.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card.add(where, label("Nothing is sent anywhere.", "small"), hrow(button("Clear the list of recent files", self.main.clear_recent, "history", "quiet"), None))
        return card

    # ------------------------------------------------------------------ what they do
    def _size(self, text: str) -> None:
        self.main.set_look(scale=float(text))
        self.lbl_size.setText("The new size is there when the Editor is started again.")
        self.lbl_size.setVisible(abs(float(text) - theme.SCALE) > 1e-6)

    def choose_folder(self) -> None:
        path = choose_folder(self, "Your folder", str(default_folder().parent))
        if path:
            self.set_folder(path)

    def set_folder(self, path: str) -> None:
        """Where the theatre, your platforms and the settings of functions go. What is in the old folder stays there."""
        self.main.prefs.folder = path
        self.main.prefs.save()
        server = self.main.server
        if server is not None and not server.up() and not server.busy:
            server.set_folder(default_folder())
        self.refresh()

    def open_folder(self) -> None:
        folder = default_folder().parent
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def take_profile(self) -> None:
        source = self.main.project.extraction.profile.source
        self.set_profile(str(source) if source else "")

    def choose_profile(self) -> None:
        path = open_file(self, "Platform profile", "", "Platform profile (*.toml)")
        if path:
            self.set_profile(path)

    def set_profile(self, path: str) -> None:
        self.main.prefs.profile = path
        self.main.prefs.save()
        self.refresh()

    def refresh(self) -> None:
        folder = default_folder()
        fixed = bool(os.environ.get(ENV_FOLDER))
        self.lbl_folder.setText(str(folder if fixed else folder.parent))
        self.lbl_folder_note.setText(f"Set by {ENV_FOLDER} for this start: it goes before what is chosen here." if fixed else
                                     "The theatre with its videos, your platforms and the settings of functions go here. What is in another folder stays there.")
        self.btn_folder_usual.setVisible(bool(self.main.prefs.folder))
        profile = self.main.prefs.profile
        self.lbl_profile.setText(f"{Path(profile).name}   ({profile})" if profile else "The program's own example: an electric hexapod")
        self.btn_profile_none.setVisible(bool(profile))

    def showEvent(self, event: Any) -> None:
        super().showEvent(event)
        self.refresh()
