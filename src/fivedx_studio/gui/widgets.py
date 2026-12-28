"""The building blocks of the Editor's pages: cards, the rail with the steps, switches, rows with a value and
its slider, chips, the search for everything.

They keep the interface of the Qt widgets they stand for (a Switch is a QCheckBox, a Segmented answers like a
QComboBox), so what happens behind a page does not depend on how it looks.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtCore import QEvent, QMarginsF, QPoint, QPointF, QRect, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QIcon, QKeyEvent, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme

GOOD, WARN, BAD, OFF, LIVE, BUSY = "good", "warn", "bad", "off", "live", "busy"


def counted(n: int, one: str, many: str = "") -> str:
    """"1 cue", "3 cues"."""
    return f"{n} {one if n == 1 else many or one + 's'}"


def signed(value: float, digits: int = 0) -> str:
    """+3, -12, 0: what is as good as nothing has no sign."""
    text = f"{value:+.{digits}f}"
    return text if float(text) else text[1:]


def axis_text(axis: int, value: float, digits: int = 0) -> str:
    """How far on one of the six axes, as people measure: millimetres, degrees."""
    return f"{signed(value * 1000, digits)} mm" if axis < 3 else f"{signed(math.degrees(value), max(digits, 1))}°"


class _Ring:
    """The ring around what has the focus is for the keyboard: not after a click, nor when a window opens."""

    ring = False

    def focusInEvent(self, event: Any) -> None:
        self.ring = event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)
        super().focusInEvent(event)  # type: ignore[misc]

    def focusOutEvent(self, event: Any) -> None:
        self.ring = False
        super().focusOutEvent(event)  # type: ignore[misc]


def state_colour(state: str) -> str:
    return {GOOD: theme.SUCCESS, WARN: theme.ATTENTION, BAD: theme.DANGER, LIVE: theme.DANGER, BUSY: theme.ACCENT}.get(state, theme.FG_SUBTLE)


# ------------------------------------------------------------------ small helpers
def label(text: str = "", role: str = "", wrap: bool = False, parent: QWidget | None = None) -> QLabel:
    out = QLabel(text, parent)
    if role:
        out.setObjectName(role)
    out.setWordWrap(wrap)
    return out


def button(text: str, slot: Callable[..., object] | None = None, icon: str = "", role: str = "", tip: str = "", checkable: bool = False) -> QPushButton:
    out = QPushButton(text)
    if role:
        out.setObjectName(role)
    if icon:
        icons.put(out, icon)
    out.setToolTip(tip)
    out.setCheckable(checkable)
    if slot is not None:
        out.clicked.connect(lambda _on=False: slot())
    return out


def icon_button(name: str, slot: Callable[..., object] | None = None, tip: str = "", checkable: bool = False, size: int = 18, role: str = "plain") -> QToolButton:
    out = QToolButton()
    out.setObjectName(role)
    icons.put(out, name, size=size)
    out.setToolTip(tip)
    out.setAccessibleName(tip.split("\n")[0].split("  [")[0])
    out.setCheckable(checkable)
    if slot is not None:
        out.clicked.connect(lambda _on=False: slot())
    return out


def hrow(*items: QWidget | QLayout | int | None, spacing: int = 8, margins: tuple[int, int, int, int] = (0, 0, 0, 0)) -> QHBoxLayout:
    """A row; ``None`` stretches, a number is a gap."""
    out = QHBoxLayout()
    out.setContentsMargins(*margins)
    out.setSpacing(theme.px(spacing))
    _fill(out, items)
    return out


def vbox(*items: QWidget | QLayout | int | None, spacing: int = 8, margins: tuple[int, int, int, int] = (0, 0, 0, 0)) -> QVBoxLayout:
    out = QVBoxLayout()
    out.setContentsMargins(*margins)
    out.setSpacing(theme.px(spacing))
    _fill(out, items)
    return out


def _fill(out: QHBoxLayout | QVBoxLayout, items: Iterable[QWidget | QLayout | int | None]) -> None:
    for item in items:
        if item is None:
            out.addStretch(1)
        elif isinstance(item, int):
            out.addSpacing(theme.px(item))
        elif isinstance(item, QLayout):
            out.addLayout(item)
        else:
            out.addWidget(item)


def ok_cancel(dialog: QDialog, ok: str = "") -> QDialogButtonBox:
    """The buttons at the end of a dialog, and the room around what is in it."""
    out = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    out.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
    if ok:
        out.button(QDialogButtonBox.StandardButton.Ok).setText(ok)
    out.accepted.connect(dialog.accept)
    out.rejected.connect(dialog.reject)
    give_room(dialog)
    return out


def give_room(dialog: QDialog) -> None:
    layout = dialog.layout()
    if layout is not None:
        m = theme.px(20)
        layout.setContentsMargins(m, m, m, m)
        layout.setSpacing(theme.px(12))


def line() -> QFrame:
    out = QFrame()
    out.setObjectName("line")
    return out


class Elided(QLabel):
    """One line that ends in "…" where there is no more room; the whole text is its tooltip."""

    def __init__(self, text: str = "", role: str = "") -> None:
        super().__init__(text)
        if role:
            self.setObjectName(role)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(10)

    def setText(self, text: str) -> None:
        super().setText(text)
        self.setToolTip(text if len(text) > 20 else "")

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        text = p.fontMetrics().elidedText(self.text().replace("\n", "  "), Qt.TextElideMode.ElideRight, self.width())
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignVCenter | self.alignment()), text)
        p.end()


# ------------------------------------------------------------------ surfaces
class Card(QFrame):
    """A surface with a heading, room for buttons beside it, and what belongs together below."""

    def __init__(self, title: str = "", hint: str = "", *actions: QWidget, spacing: int = 10, role: str = "card") -> None:
        super().__init__()
        self.setObjectName(role)
        outer = QVBoxLayout(self)
        m = theme.px(16)
        outer.setContentsMargins(m, theme.px(14), m, m)
        outer.setSpacing(theme.px(spacing))
        self.head = QHBoxLayout()
        self.head.setSpacing(theme.px(6))
        self.title = label(title, "heading")
        self.title.setVisible(bool(title))
        self.head.addWidget(self.title, 1)
        for a in actions:
            self.head.addWidget(a)
        if title or actions:
            outer.addLayout(self.head)
        self.hint = label(hint, "hint", wrap=True)
        self.hint.setVisible(bool(hint))
        outer.addWidget(self.hint)
        self.body = outer

    def add(self, *items: QWidget | QLayout | int | None) -> Card:
        _fill(self.body, items)
        return self


class Section(QWidget):
    """A part that can be folded away: rarely needed settings under one line."""

    toggled = Signal(bool)

    def __init__(self, title: str, open_: bool = False, spacing: int = 8) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(theme.px(6))
        self.button = QPushButton(title)
        self.button.setObjectName("plain")
        self.button.setCheckable(True)
        self.button.setStyleSheet("text-align: left; padding-left: 0; background: transparent;")
        outer.addWidget(self.button)
        self.content = QWidget()
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(0, 0, 0, theme.px(4))
        self.body.setSpacing(theme.px(spacing))
        outer.addWidget(self.content)
        self.button.toggled.connect(self._toggle)
        self.button.setChecked(open_)
        self._toggle(open_)

    def _toggle(self, on: bool) -> None:
        self.content.setVisible(on)
        icons.put(self.button, "chevron-down" if on else "chevron-right", "FG_MUTED", "FG_MUTED", 14)
        self.toggled.emit(on)

    def add(self, *items: QWidget | QLayout | int | None) -> Section:
        _fill(self.body, items)
        return self


class Header(QWidget):
    """The top of a page: what it is, how things stand, what to do next."""

    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(theme.px(20), theme.px(12), theme.px(20), theme.px(10))
        outer.setSpacing(theme.px(8))
        words = QVBoxLayout()
        words.setSpacing(theme.px(1))
        self.title = label(title, "title")
        self.subtitle = Elided(subtitle, "small")
        words.addWidget(self.title)
        words.addWidget(self.subtitle)
        outer.addLayout(words, 1)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(theme.px(8))
        outer.addLayout(self.buttons)

    def add(self, *widgets: QWidget) -> Header:
        for w in widgets:
            self.buttons.addWidget(w)
        return self

    def say(self, text: str) -> None:
        self.subtitle.setText(text)

    def before(self, widget: QWidget) -> None:
        """A button in front of the title: back to where one came from."""
        self.layout().insertWidget(0, widget)  # type: ignore[union-attr]


class Flow(QLayout):
    """A row that breaks when it is full: tiles, chips."""

    def __init__(self, spacing: int = 8) -> None:
        super().__init__()
        self._items: list[QLayoutItem] = []
        self._gap = theme.px(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # type: ignore[override]
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:  # type: ignore[override]
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._arrange(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._arrange(rect, True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _arrange(self, whole: QRect, place: bool) -> int:
        edge = self.contentsMargins()
        rect = whole.marginsRemoved(edge)
        x, y, row = rect.x(), rect.y(), 0
        for item in self._items:
            w = item.widget()
            if w is not None and w.isHidden():
                continue
            size = item.sizeHint()
            if x + size.width() > rect.right() + 1 and row:
                x, y, row = rect.x(), y + row + self._gap, 0
            if place:
                item.setGeometry(QRect(QPoint(x, y), size))
            x += size.width() + self._gap
            row = max(row, size.height())
        return y + row - rect.y() + edge.top() + edge.bottom()


class RowPainter(QStyledItemDelegate):
    """The rows of a tree without lines: headings, and below them names with a word on the right. The chosen one
    stands on a rounded ground over the whole width. (The tree: no indentation; a second column is painted, not shown.)"""

    def sizeHint(self, _option: QStyleOptionViewItem, index: Any) -> QSize:
        return QSize(100, theme.px(30 if index.parent().isValid() else 32))

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        tree: Any = option.widget  # type: ignore[attr-defined]
        rect = option.rect  # type: ignore[attr-defined]
        state = option.state  # type: ignore[attr-defined]
        row = QRectF(1, rect.y() + 1, tree.viewport().width() - 2, rect.height() - 2)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        text = str(index.data() or "")
        if not index.parent().isValid():                         # a heading; with an arrow if it can be folded
            left = row.x() + theme.px(8)
            if tree.itemsExpandable():
                size = theme.px(13)
                icons.paint(p, "chevron-down" if tree.isExpanded(index) else "chevron-right", QRectF(left, row.center().y() - size / 2, size, size), theme.FG_SUBTLE, 2.4)
                left += size + theme.px(7)
            p.setPen(QColor(theme.FG if tree.itemsExpandable() else theme.FG_SUBTLE))
            p.setFont(theme.font(9.5 if tree.itemsExpandable() else 8.5, medium=True))
            p.drawText(QRectF(left, row.y(), row.right() - left, row.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
            p.restore()
            return
        on = bool(state & state.State_Selected)
        if on or state & state.State_MouseOver:
            ground = QColor(theme.ACCENT if on else theme.RAISED)
            if on:
                ground.setAlphaF(0.16 if theme.SCHEME == "dark" else 0.13)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ground)
            p.drawRoundedRect(row, theme.px(7), theme.px(7))
        left, right = row.x() + theme.px(28 if tree.itemsExpandable() else 10), row.right() - theme.px(10)
        aside = str(index.siblingAtColumn(1).data() or "")
        if aside:
            p.setFont(theme.font(8.5))
            width = p.fontMetrics().horizontalAdvance(aside)
            p.setPen(QColor(theme.FG_SUBTLE))
            p.drawText(QRectF(right - width, row.y(), width + 1, row.height()), int(Qt.AlignmentFlag.AlignVCenter), aside)
            right -= width + theme.px(10)
        p.setFont(theme.font(9.75, medium=on))
        p.setPen(QColor(theme.FG))
        p.drawText(QRectF(left, row.y(), right - left, row.height()), int(Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(right - left)))
        p.restore()


class Table(QTableWidget):
    """A table without lines and frames, that says what will stand in it while it is empty."""

    def __init__(self, columns: Sequence[str], stretch: int = 0, choose: bool = False, empty: str = "") -> None:
        super().__init__(0, len(columns))
        self.empty = empty
        self.setHorizontalHeaderLabels(list(columns))
        head = self.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        head.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        head.setHighlightSections(False)
        head.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(theme.px(32))
        self.setShowGrid(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        if choose:
            self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        else:
            self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event: Any) -> None:
        super().paintEvent(event)
        if self.empty and self.rowCount() == 0:
            p = QPainter(self.viewport())
            p.setPen(QColor(theme.FG_SUBTLE))
            p.setFont(theme.font(9.25))
            m = theme.px(16)
            p.drawText(self.viewport().rect().adjusted(m, 0, -m, 0), int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), self.empty)
            p.end()


# ------------------------------------------------------------------ choosing and setting
class Switch(_Ring, QCheckBox):
    """A check box that looks like what it does: on or off, at once."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self._at = 0.0
        self._slide = QVariantAnimation(self)
        self._slide.setDuration(120)
        self._slide.valueChanged.connect(self._moved)
        self.toggled.connect(self._go)

    def _go(self, on: bool) -> None:
        if not self.isVisible():
            self._at = 1.0 if on else 0.0
            self.update()
            return
        self._slide.stop()
        self._slide.setStartValue(self._at)
        self._slide.setEndValue(1.0 if on else 0.0)
        self._slide.start()

    def _moved(self, value: float) -> None:
        self._at = float(value)
        self.update()

    def showEvent(self, event: Any) -> None:
        self._at = 1.0 if self.isChecked() else 0.0
        super().showEvent(event)

    def _lines(self, width: float) -> float:
        rect = QFontMetricsF(self.font()).boundingRect(QRectF(0, 0, max(width, 20), 10000), int(Qt.TextFlag.TextWordWrap), self.text())
        return rect.height()

    def sizeHint(self) -> QSize:
        text = QFontMetricsF(self.font()).horizontalAdvance(self.text())
        return QSize(round(theme.px(44) + text + 2) if self.text() else theme.px(36), theme.px(24))

    def minimumSizeHint(self) -> QSize:
        return QSize(min(self.sizeHint().width(), theme.px(120)), theme.px(24))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return max(theme.px(24), round(self._lines(width - theme.px(44))) + theme.px(6)) if self.text() else theme.px(24)

    def hitButton(self, _pos: QPoint) -> bool:
        return True

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = theme.px(34), theme.px(20)
        track = QRectF(0.5, (min(self.height(), theme.px(26)) - h) / 2, w, h)
        off, on = QColor(theme.BORDER), QColor(theme.ACCENT_EMPHASIS)
        k = self._at
        mix = QColor(round(off.red() + (on.red() - off.red()) * k), round(off.green() + (on.green() - off.green()) * k), round(off.blue() + (on.blue() - off.blue()) * k))
        if not self.isEnabled():
            mix.setAlpha(110)
        p.setPen(QPen(QColor(theme.ACCENT), 1.5) if self.ring else Qt.PenStyle.NoPen)
        p.setBrush(mix)
        p.drawRoundedRect(track, h / 2, h / 2)
        d = h - theme.px(6)
        x = track.x() + theme.px(3) + (w - d - theme.px(6)) * k
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff") if self.isEnabled() else QColor(theme.FG_SUBTLE))
        p.drawEllipse(QRectF(x, track.y() + theme.px(3), d, d))
        if self.text():
            p.setPen(QColor(theme.FG if self.isEnabled() else theme.FG_SUBTLE))
            left = theme.px(44)
            one = self.heightForWidth(self.width()) <= theme.px(28)
            p.drawText(QRectF(left, 0, self.width() - left, self.height()),
                       int((Qt.AlignmentFlag.AlignVCenter if one else Qt.AlignmentFlag.AlignTop) | Qt.AlignmentFlag.AlignLeft) | int(Qt.TextFlag.TextWordWrap), self.text())
        p.end()


class Segmented(_Ring, QWidget):
    """A few choices side by side. It answers like a QComboBox: currentText, setCurrentText, currentTextChanged."""

    currentTextChanged = Signal(str)
    currentIndexChanged = Signal(int)

    def __init__(self, choices: Sequence[tuple[str, str] | str] = (), parent: QWidget | None = None, icons_: Sequence[str] = ()) -> None:
        super().__init__(parent)
        self._keys: list[str] = []
        self._shown: list[str] = []
        self._icons = list(icons_)
        self._now = -1
        self._at = 0.0
        self._over = -1
        self._slide = QVariantAnimation(self)
        self._slide.setDuration(140)
        self._slide.valueChanged.connect(self._moved)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)
        for c in choices:
            self.addItem(*((c, c) if isinstance(c, str) else (c[1], c[0])))

    def addItem(self, shown: str, key: str = "") -> None:
        self._keys.append(key or shown)
        self._shown.append(shown)
        if self._now < 0:
            self._now, self._at = 0, 0.0
        self.updateGeometry()

    def addItems(self, texts: Iterable[str]) -> None:
        for t in texts:
            self.addItem(t)

    def count(self) -> int:
        return len(self._keys)

    def itemText(self, index: int) -> str:
        return self._keys[index]

    def currentIndex(self) -> int:
        return self._now

    def currentText(self) -> str:
        return self._keys[self._now] if 0 <= self._now < len(self._keys) else ""

    currentData = currentText

    def setCurrentText(self, key: str) -> None:
        if key in self._keys:
            self.setCurrentIndex(self._keys.index(key))

    def setCurrentIndex(self, index: int) -> None:
        if not 0 <= index < len(self._keys) or index == self._now:
            return
        old, self._now = self._now, index
        if self.isVisible():
            self._slide.stop()
            self._slide.setStartValue(float(self._at if self._slide.state() == QVariantAnimation.State.Running else old))
            self._slide.setEndValue(float(index))
            self._slide.start()
        else:
            self._at = float(index)
        self.update()
        self.currentIndexChanged.emit(index)
        self.currentTextChanged.emit(self._keys[index])

    def _moved(self, value: float) -> None:
        self._at = float(value)
        self.update()

    def sizeHint(self) -> QSize:
        m = QFontMetricsF(self.font())
        extra = theme.px(26) + (theme.px(22) if self._icons else 0)
        widest = max((m.horizontalAdvance(t) for t in self._shown), default=20) + extra
        return QSize(round(widest * max(1, len(self._shown))) + 4, theme.px(34))

    def minimumSizeHint(self) -> QSize:
        m = QFontMetricsF(self.font())
        extra = theme.px(12) + (theme.px(20) if self._icons else 0)
        return QSize(round(max((m.horizontalAdvance(t) for t in self._shown), default=20) + extra) * max(1, len(self._shown)), theme.px(34))

    def _cell(self, index: float) -> QRectF:
        n = max(1, len(self._keys))
        w = (self.width() - 4) / n
        return QRectF(2 + w * index, 2, w, self.height() - 4)

    def _index_at(self, x: float) -> int:
        n = max(1, len(self._keys))
        return min(n - 1, max(0, int((x - 2) / max(1.0, (self.width() - 4) / n))))

    def mousePressEvent(self, event: Any) -> None:
        if self.isEnabled():
            self.setCurrentIndex(self._index_at(event.position().x()))

    def mouseMoveEvent(self, event: Any) -> None:
        self._over = self._index_at(event.position().x())
        self.update()

    def leaveEvent(self, event: Any) -> None:
        self._over = -1
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(Qt.Key(event.key()))
        if step is None:
            super().keyPressEvent(event)
        else:
            self.setCurrentIndex(self._now + step)

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = theme.px(8)
        p.setPen(QPen(QColor(theme.ACCENT), 1) if self.ring else Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.INSET))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        if self._now >= 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.RAISED if theme.SCHEME == "dark" else "#ffffff"))
            p.drawRoundedRect(self._cell(self._at), r - 2, r - 2)
        m = QFontMetricsF(self.font())
        for i, text in enumerate(self._shown):
            cell = self._cell(i)
            role = theme.FG if i == self._now else theme.FG if i == self._over else theme.FG_MUTED
            if not self.isEnabled():
                role = theme.FG_SUBTLE
            p.setPen(QColor(role))
            if i < len(self._icons) and self._icons[i]:
                size, gap = theme.px(16), theme.px(6)
                width = size + gap + m.horizontalAdvance(text)
                x = cell.center().x() - width / 2
                icons.paint(p, self._icons[i], QRectF(x, cell.center().y() - size / 2, size, size), theme.ACCENT if i == self._now and self.isEnabled() else role)
                p.drawText(QRectF(x + size + gap, cell.y(), cell.width(), cell.height()), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
            else:
                p.drawText(cell, int(Qt.AlignmentFlag.AlignCenter), m.elidedText(text, Qt.TextElideMode.ElideRight, cell.width() - 6))
        p.end()


class ValueRow(QWidget):
    """A name, its value to type, and a slider: below, or between them (``inline``). The spin box is the
    value; the slider follows it."""

    def __init__(self, text: str, spin: QSpinBox | QDoubleSpinBox, tip: str = "", dot: str = "", slider: bool = True, inline: bool = False) -> None:
        super().__init__()
        self.spin = spin
        spin.setObjectName("value")
        spin.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        spin.setFixedWidth(theme.px(66 if inline else 88))
        spin.setAccessibleName(text)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        head = QHBoxLayout()
        head.setSpacing(theme.px(8))
        if dot:
            head.addWidget(Dot(dot))
        self.name = label(text)
        head.addWidget(self.name)
        self.slider: QSlider | None = None
        if slider:
            self.slider = QSlider(Qt.Orientation.Horizontal)
            self.slider.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.slider.setAccessibleName(text)
            self.fit()
            self.slider.valueChanged.connect(self._slid)
            self.slider.sliderReleased.connect(self.fit)
            spin.valueChanged.connect(self._typed)
        if inline and self.slider is not None:
            self.name.setMinimumWidth(theme.px(72))
            head.addWidget(self.slider, 1)
        else:
            head.addStretch(1)
        head.addWidget(spin)
        outer.addLayout(head)
        if self.slider is not None and not inline:
            outer.addWidget(self.slider)
        if tip:
            for w in (self.name, spin, self.slider):
                if w is not None:
                    w.setToolTip(tip)

    def fit(self) -> None:
        """The slider follows the box: its range (a cue's parameter changes it) and its value."""
        if self.slider is None:
            return
        lo, hi, step = float(self.spin.minimum()), float(self.spin.maximum()), float(self.spin.singleStep()) or 1.0
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(1, round((hi - lo) / step)))
        self.slider.setValue(round((float(self.spin.value()) - lo) / step))
        self.slider.blockSignals(False)

    def _slid(self, position: int) -> None:
        value = float(self.spin.minimum()) + position * (float(self.spin.singleStep()) or 1.0)
        self.spin.setValue(round(value) if isinstance(self.spin, QSpinBox) else round(value, 6))  # type: ignore[arg-type]

    def _typed(self, _value: float) -> None:
        if self.slider is not None and not self.slider.isSliderDown():
            self.fit()


class FieldRow(QWidget):
    """A name on the left, what is chosen on the right."""

    def __init__(self, text: str, control: QWidget, tip: str = "", width: int = 120) -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.px(10))
        self.name = label(text)
        row.addWidget(self.name, 1)
        if width:
            control.setFixedWidth(theme.px(width))
        if not control.accessibleName():
            control.setAccessibleName(text)
        row.addWidget(control)
        if tip:
            self.name.setToolTip(tip)
            control.setToolTip(tip)


def under(text: str, control: QWidget, tip: str = "") -> QWidget:
    """A small name above its field."""
    out = QWidget()
    box = QVBoxLayout(out)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(theme.px(4))
    name = label(text, "small")
    box.addWidget(name)
    box.addWidget(control)
    if not control.accessibleName():
        control.setAccessibleName(text)
    if tip:
        name.setToolTip(tip)
        control.setToolTip(tip)
    return out


def pair(left: QWidget, right: QWidget, spacing: int = 10) -> QHBoxLayout:
    """Two of the same width beside each other."""
    row = QHBoxLayout()
    row.setSpacing(theme.px(spacing))
    row.addWidget(left, 1)
    row.addWidget(right, 1)
    return row


class Sign(QWidget):
    """An icon beside words, in a colour of the theme."""

    def __init__(self, name: str, role: str = "FG_MUTED", size: int = 18, stroke: float = 1.8) -> None:
        super().__init__()
        self.name, self.role, self._stroke = name, role, stroke
        self.setFixedSize(theme.px(size), theme.px(size))

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        icons.paint(p, self.name, QRectF(self.rect()), theme.of(self.role), self._stroke)
        p.end()


class Dot(QWidget):
    """A small mark in a colour: a lane's, an axis's, a state's."""

    def __init__(self, colour: str = "", size: int = 8) -> None:
        super().__init__()
        self.colour = colour
        self._size = size
        self.setFixedSize(theme.px(size), theme.px(size))

    def set(self, colour: str) -> None:
        self.colour = colour
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.of(self.colour) if self.colour.startswith(("#", "AXIS_")) else state_colour(self.colour)))
        p.drawEllipse(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
        p.end()


class Chip(QWidget):
    """How something stands, in a word or two with its colour."""

    clicked = Signal()

    def __init__(self, text: str = "", state: str = OFF, tip: str = "") -> None:
        super().__init__()
        self._text, self.state = text, state
        self.setToolTip(tip)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set(self, text: str, state: str = OFF, tip: str | None = None) -> None:
        self._text, self.state = text, state
        if tip is not None:
            self.setToolTip(tip)
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._text

    def sizeHint(self) -> QSize:
        return QSize(round(QFontMetricsF(theme.font(9)).horizontalAdvance(self._text)) + theme.px(32), theme.px(24))

    def mouseReleaseEvent(self, _event: Any) -> None:
        self.clicked.emit()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        colour = QColor(state_colour(self.state))
        fill = QColor(colour)
        fill.setAlphaF(0.15 if self.state != OFF else 0.13)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        r = self.height() / 2
        p.drawRoundedRect(QRectF(self.rect()), r, r)
        p.setBrush(colour)
        d = theme.px(7)
        p.drawEllipse(QRectF(theme.px(10), (self.height() - d) / 2, d, d))
        p.setPen(QColor(theme.FG if self.state != OFF else theme.FG_MUTED))
        p.setFont(theme.font(9, medium=True))
        p.drawText(QRectF(theme.px(22), 0, self.width() - theme.px(22), self.height()), int(Qt.AlignmentFlag.AlignVCenter), self._text)
        p.end()


class Meter(QWidget):
    """A value as a bar, from the left or from the middle. ``colour``: its name in the theme ("AXIS_1"), or #rrggbb."""

    def __init__(self, colour: str = "", centred: bool = False, height: int = 6) -> None:
        super().__init__()
        self.colour, self.centred, self.value = colour, centred, 0.0
        self._h = height
        self.setFixedHeight(theme.px(height))
        self.setMinimumWidth(theme.px(60))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set(self, value: float, colour: str | None = None) -> None:
        value = max(-1.0, min(1.0, float(value)))
        if colour is not None:
            self.colour = colour
        if abs(value - self.value) > 0.002 or colour is not None:
            self.value = value
            self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        r = self.height() / 2
        p.setBrush(QColor(theme.BORDER_MUTED))
        p.drawRoundedRect(QRectF(self.rect()), r, r)
        p.setBrush(QColor(self.colour if self.colour.startswith("#") else theme.of(self.colour or "ACCENT")))
        w = self.width()
        if self.centred:
            half = w / 2
            x0, x1 = sorted((half, half + self.value * half))
            p.drawRoundedRect(QRectF(x0, 0, max(x1 - x0, 2), self.height()), min(r, (x1 - x0) / 2), r)
        elif self.value > 0:
            p.drawRoundedRect(QRectF(0, 0, max(self.value * w, self.height()), self.height()), r, r)
        p.end()


# ------------------------------------------------------------------ the rail
class NavButton(_Ring, QAbstractButton):
    """One place of the rail: icon, name, and how it stands."""

    def __init__(self, key: str, icon: str, text: str, tip: str = "") -> None:
        super().__init__()
        self.key, self.icon_name, self.badge = key, icon, ""
        self.setText(text)
        self.setToolTip(tip)
        self.setAccessibleName(text)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedSize(theme.px(84), theme.px(64))

    def set_badge(self, state: str) -> None:
        if state != self.badge:
            self.badge = state
            self.update()

    def enterEvent(self, event: Any) -> None:
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, over = self.isChecked(), self.underMouse()
        box = QRectF(self.rect()).adjusted(theme.px(6), theme.px(2), -theme.px(6), -theme.px(2))
        if on or over or self.ring:
            fill = QColor(theme.ACCENT if on else theme.RAISED)
            if on:
                fill.setAlphaF(0.15)
            p.setPen(QPen(QColor(theme.ACCENT), 1) if self.ring else Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(box, theme.px(10), theme.px(10))
        size = theme.px(22)
        x, y = box.center().x() - size / 2, box.y() + theme.px(10)
        icons.paint(p, self.icon_name, QRectF(x, y, size, size), theme.ACCENT if on else theme.FG if over else theme.FG_MUTED, 1.7)
        p.setPen(QColor(theme.FG if on or over else theme.FG_MUTED))
        p.setFont(theme.font(8.25, medium=True))
        p.drawText(QRectF(self.rect()).adjusted(0, 0, 0, -theme.px(9)), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom), self.text())
        if self.badge:
            d = theme.px(14)
            spot = QRectF(x + size - theme.px(4), y - theme.px(5), d, d)
            p.setPen(QPen(QColor(theme.CANVAS), theme.px(2)))
            p.setBrush(QColor(state_colour(self.badge)))
            if self.badge == GOOD:
                p.drawEllipse(spot)
                icons.paint(p, "check", spot.marginsRemoved(QMarginsF(3, 3, 3, 3)), theme.CANVAS, 3.4)
            else:
                p.drawEllipse(spot.marginsRemoved(QMarginsF(2, 2, 2, 2)))
        p.end()


class Rail(QFrame):
    """The places of a part, from top to bottom; below them those that belong to every part."""

    chosen = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("rail")
        self.setFixedWidth(theme.px(84) + 1)
        self.places = QVBoxLayout(self)
        self.places.setContentsMargins(0, theme.px(8), 0, theme.px(8))
        self.places.setSpacing(theme.px(2))
        self.buttons: dict[str, NavButton] = {}
        self.groups: dict[str, list[str]] = {}

    def add(self, group: str, key: str, icon: str, text: str, tip: str = "") -> NavButton:
        b = NavButton(key, icon, text, tip)
        b.clicked.connect(lambda _on=False, k=key: self.chosen.emit(k))
        self.places.addWidget(b)
        self.buttons[key] = b
        self.groups.setdefault(group, []).append(key)
        return b

    def add_stretch(self) -> None:
        self.places.addStretch(1)

    def show_group(self, *groups: str) -> None:
        for name, keys in self.groups.items():
            for k in keys:
                self.buttons[k].setVisible(name in groups)

    def choose(self, key: str) -> None:
        """This place is where one is; ""  or one that is not on the rail: none of them."""
        if key in self.buttons:
            self.buttons[key].setChecked(True)
            return
        for b in self.buttons.values():
            if b.isChecked():
                b.setAutoExclusive(False)
                b.setChecked(False)
                b.setAutoExclusive(True)


class Tile(_Ring, QAbstractButton):
    """Something to begin with: an icon, what it is, and a line about it. ``raised``: it stands on a card, not on the page."""

    def __init__(self, icon: str, title: str, text: str = "", colour: str = "", compact: bool = False, raised: bool = False) -> None:
        super().__init__()
        self.icon_name, self.colour, self.about, self.compact = icon, colour, text, compact
        self.raised = raised or compact
        self.setText(title)
        self.setAccessibleName(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(theme.px(88 if compact else 200))

    def sizeHint(self) -> QSize:
        return QSize(theme.px(96), theme.px(66)) if self.compact else QSize(theme.px(250), theme.px(78))

    def enterEvent(self, event: Any) -> None:
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        over = self.underMouse() and self.isEnabled()
        p.setPen(QPen(QColor(theme.ACCENT), 1) if self.ring else Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.HOVER if over else theme.RAISED if self.raised or theme.SCHEME == "dark" else theme.SUBTLE))
        r = theme.px(10)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        colour = theme.of(self.colour or "ACCENT")
        if not self.isEnabled():
            colour = theme.FG_SUBTLE
        ink = theme.FG if self.isEnabled() else theme.FG_SUBTLE
        if self.compact:
            size = theme.px(20)
            icons.paint(p, self.icon_name, QRectF((self.width() - size) / 2, theme.px(11), size, size), colour, 1.8)
            p.setPen(QColor(ink))
            p.setFont(theme.font(8.5, medium=True))
            m = QFontMetricsF(p.font())
            p.drawText(QRectF(2, theme.px(34), self.width() - 4, theme.px(26)), int(Qt.AlignmentFlag.AlignCenter),
                       m.elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width() - 8))
        else:
            size, x = theme.px(22), theme.px(16)
            back = QColor(colour)
            back.setAlphaF(0.14)
            box = QRectF(x, (self.height() - theme.px(42)) / 2, theme.px(42), theme.px(42))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(back)
            p.drawRoundedRect(box, theme.px(10), theme.px(10))
            icons.paint(p, self.icon_name, QRectF(box.center().x() - size / 2, box.center().y() - size / 2, size, size), colour, 1.7)
            left = box.right() + theme.px(14)
            width = self.width() - left - theme.px(12)
            p.setPen(QColor(ink))
            p.setFont(theme.font(10, bold=True))
            p.drawText(QRectF(left, theme.px(14), width, theme.px(22)), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text())
            p.setPen(QColor(theme.FG_MUTED))
            p.setFont(theme.font(9))
            p.drawText(QRectF(left, theme.px(36), width, theme.px(36)), int(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self.about)
        p.end()


# ------------------------------------------------------------------ the search for everything
@dataclass
class Entry:
    """Something the search finds: a page, a function, a menu entry, a file."""

    title: str
    where: str
    run: Callable[[], object]
    icon: str = ""
    keys: str = ""                 # its shortcut
    words: str = ""                # more words that find it
    rank: int = 0                  # shown first when nothing is typed
    _hay: str = field(default="", repr=False)

    def score(self, words: list[str]) -> int:
        """0: not meant. The higher, the nearer."""
        if not self._hay:
            self._hay = f"{self.title} {self.where} {self.words}".lower()
        if not all(w in self._hay for w in words):
            return 0
        title = self.title.lower()
        out = 10
        for w in words:
            out += 60 if title.startswith(w) else 40 if f" {w}" in title else 20 if w in title else 3
        return out - min(len(title) // 12, 8) + self.rank


class _EntryPainter(QStyledItemDelegate):
    def sizeHint(self, _option: QStyleOptionViewItem, _index: Any) -> QSize:
        return QSize(200, theme.px(42))

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        e: Entry = index.data(Qt.ItemDataRole.UserRole)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(option.rect).adjusted(theme.px(6), 1, -theme.px(6), -1)  # type: ignore[attr-defined]
        on = bool(option.state & option.state.State_Selected)  # type: ignore[attr-defined]
        if on:
            fill = QColor(theme.ACCENT)
            fill.setAlphaF(0.16)
            path = QPainterPath()
            path.addRoundedRect(rect, theme.px(8), theme.px(8))
            p.fillPath(path, fill)
        size = theme.px(17)
        icons.paint(p, e.icon or "arrow-right", QRectF(rect.x() + theme.px(12), rect.center().y() - size / 2, size, size), theme.ACCENT if on else theme.FG_MUTED)
        x = rect.x() + theme.px(42)
        right = rect.right() - theme.px(12)
        if e.keys:
            p.setFont(theme.font(8.5, medium=True))
            m = QFontMetricsF(p.font())
            w = m.horizontalAdvance(e.keys) + theme.px(12)
            box = QRectF(right - w, rect.center().y() - theme.px(10), w, theme.px(20))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.RAISED))
            p.drawRoundedRect(box, theme.px(5), theme.px(5))
            p.setPen(QColor(theme.FG_MUTED))
            p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), e.keys)
            right -= w + theme.px(10)
        p.setFont(theme.font(9))
        m = QFontMetricsF(p.font())
        where = m.elidedText(e.where, Qt.TextElideMode.ElideRight, rect.width() * 0.36)
        w = m.horizontalAdvance(where)
        p.setPen(QColor(theme.FG_SUBTLE))
        p.drawText(QRectF(right - w, rect.y(), w + 2, rect.height()), int(Qt.AlignmentFlag.AlignVCenter), where)
        p.setFont(theme.font(10, medium=on))
        p.setPen(QColor(theme.FG))
        m = QFontMetricsF(p.font())
        p.drawText(QRectF(x, rect.y(), right - w - x - theme.px(10), rect.height()), int(Qt.AlignmentFlag.AlignVCenter),
                   m.elidedText(e.title, Qt.TextElideMode.ElideRight, right - w - x - theme.px(10)))
        p.restore()


class Finder(QFrame):
    """Type a few letters, press Enter: pages, menu entries, functions, files."""

    def __init__(self, parent: QWidget, entries: Callable[[], list[Entry]]) -> None:
        super().__init__(parent)
        self.setObjectName("popup")
        self._make = entries
        self.entries: list[Entry] = []
        self.found: list[Entry] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, theme.px(8), 0, theme.px(8))
        outer.setSpacing(theme.px(4))
        head = QHBoxLayout()
        head.setContentsMargins(theme.px(18), theme.px(4), theme.px(18), theme.px(6))
        head.addWidget(Sign("search"))
        self.line = QLineEdit()
        self.line.setPlaceholderText("What do you want to do?")
        self.line.setStyleSheet(f"background: transparent; border: none; font-size: {theme.px(16)}px;")
        self.line.textChanged.connect(self._search)
        self.line.installEventFilter(self)
        head.addWidget(self.line, 1)
        head.addWidget(label("Esc", "badge"))
        outer.addLayout(head)
        outer.addWidget(line())
        self.list = QListWidget()
        self.list.setItemDelegate(_EntryPainter(self.list))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.itemClicked.connect(lambda _item: self.run())
        self.list.setMouseTracking(True)
        self.list.itemEntered.connect(self.list.setCurrentItem)
        outer.addWidget(self.list, 1)
        self.none = label("Nothing here is called that. Try another word: “fog”, “backup”, “servo”, “headset” …", "subtle", wrap=True)
        self.none.setContentsMargins(theme.px(18), theme.px(8), theme.px(18), theme.px(10))
        outer.addWidget(self.none)
        self.hide()

    def _fit(self) -> None:
        """As high as what was found."""
        parent = self.parentWidget()
        assert parent is not None
        w = min(theme.px(720), parent.width() - theme.px(40))
        self.list.setVisible(bool(self.found))
        self.none.setVisible(not self.found)
        self.list.setFixedHeight(min(theme.px(42) * min(len(self.found), 10) + 4, max(theme.px(42), parent.height() - theme.px(190))))
        lay = self.layout()
        assert lay is not None
        lay.activate()
        self.setGeometry((parent.width() - w) // 2, theme.px(60), w, max(self.sizeHint().height(), lay.totalHeightForWidth(w)))

    def open(self, text: str = "") -> None:
        self.entries = self._make()
        self.line.setText(text)
        self._search(text)
        self.show()
        self.raise_()
        self.line.setFocus()
        self.line.selectAll()

    def _search(self, text: str) -> None:
        words = text.lower().split()
        if words:
            scored = [(e.score(words), n, e) for n, e in enumerate(self.entries)]
            self.found = [e for s, _n, e in sorted((x for x in scored if x[0] > 0), key=lambda x: (-x[0], x[1]))][:60]
        else:
            self.found = sorted((e for e in self.entries if e.rank > 0), key=lambda e: -e.rank)
        self.list.clear()
        for e in self.found:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, e)
            self.list.addItem(item)
        if self.found:
            self.list.setCurrentRow(0)
        self._fit()

    def run(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.found):
            entry = self.found[row]
            self.hide()
            entry.run()

    def eventFilter(self, watched: Any, event: QEvent) -> bool:
        if watched is self.line:
            if event.type() == QEvent.Type.KeyPress:
                key = event.key()  # type: ignore[attr-defined]
                if key == Qt.Key.Key_Escape:
                    self.hide()
                    return True
                if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self.run()
                    return True
                if key in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                    step = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1, Qt.Key.Key_PageDown: 8, Qt.Key.Key_PageUp: -8}[key]
                    self.list.setCurrentRow(max(0, min(self.list.count() - 1, self.list.currentRow() + step)))
                    return True
            elif event.type() == QEvent.Type.FocusOut:
                self.hide()
        return super().eventFilter(watched, event)


class DropHint(QWidget):
    """Shown over the window while a file is held above it."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def cover(self) -> None:
        """Over the whole window."""
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), theme.colour(theme.CANVAS, 205))
        box = QRectF(self.rect()).adjusted(28, 28, -28, -28)
        p.setPen(QPen(QColor(theme.ACCENT), 2, Qt.PenStyle.DashLine))
        p.setBrush(theme.colour(theme.ACCENT, 18))
        p.drawRoundedRect(box, 18, 18)
        size = theme.px(48)
        c = box.center()
        icons.paint(p, "import", QRectF(c.x() - size / 2, c.y() - size, size, size), theme.ACCENT, 1.5)
        p.setPen(QColor(theme.FG))
        p.setFont(theme.font(15, bold=True))
        p.drawText(QRectF(box.x(), c.y() + theme.px(8), box.width(), theme.px(34)), int(Qt.AlignmentFlag.AlignCenter), "Drop it to open it")
        p.end()


def paint_mark(p: QPainter, size: float) -> None:
    """The program's mark: a motion platform, tilted. (The same drawing: packaging/appimage/5dx-editor.svg.)"""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 32, size / 32)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(theme.ACCENT_EMPHASIS))
    p.drawRoundedRect(QRectF(0, 0, 32, 32), 8, 8)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for width, points in ((3.3, ((6.8, 12.8), (25.2, 7.2))),                                             # the platform
                          (2.3, ((8.4, 24.6), (11.8, 11.6), (16.0, 24.6), (20.2, 9.0), (23.6, 24.6)))):       # its legs
        p.setPen(QPen(QColor(theme.ON_ACCENT), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline([QPointF(x, y) for x, y in points])
    p.restore()


def mark_icon() -> QIcon:
    """The mark for the window and the task bar, in the accent of the moment."""
    out = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        picture = QPixmap(size, size)
        picture.fill(Qt.GlobalColor.transparent)
        p = QPainter(picture)
        paint_mark(p, size)
        p.end()
        out.addPixmap(picture)
    return out


class Mark(QWidget):
    def __init__(self, size: int = 26) -> None:
        super().__init__()
        self.setFixedSize(theme.px(size), theme.px(size))

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        paint_mark(p, self.width())
        p.end()
