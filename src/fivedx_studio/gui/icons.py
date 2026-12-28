"""Line icons (Lucide, ISC licence: icons/LICENSE.txt), drawn in the colours of the theme.

``icon("play")`` for a button, ``pixmap("play", 16, theme.ACCENT)`` to paint one. The drawings are in
icons/lucide.json: a name and what stands inside its <svg>, 24 x 24.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton

from . import theme

FILE = Path(__file__).resolve().parent / "icons" / "lucide.json"
# what each effect looks like, for its tile, its lane and its devices
EFFECTS = {"wind": "wind", "water": "droplets", "rain": "cloud-rain", "air": "send", "fog": "cloud-fog", "heat": "flame", "bubbles": "bubbles",
           "snow": "snowflake", "strobe": "zap", "scent": "flower-2", "vibration": "vibrate", "dmx": "lightbulb", "motion": "move-3d", "bass": "speaker"}


@lru_cache(maxsize=1)
def _drawings() -> dict[str, str]:
    return dict(json.loads(FILE.read_text(encoding="utf-8")))


def names() -> list[str]:
    return sorted(_drawings())


@lru_cache(maxsize=2048)
def _renderer(name: str, colour: str, stroke: float) -> QSvgRenderer:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{colour}" stroke-width="{stroke:g}" '
           f'stroke-linecap="round" stroke-linejoin="round">{_drawings()[name]}</svg>')
    return QSvgRenderer(QByteArray(svg.encode()))


def paint(p: QPainter, name: str, where: QRectF, colour: str, stroke: float = 1.8) -> None:
    """Draw an icon into a rectangle of a painter."""
    _renderer(name, colour, stroke).render(p, where)


def pixmap(name: str, size: int, colour: str = "", ratio: float = 2.0, stroke: float = 1.8) -> QPixmap:
    out = QPixmap(round(size * ratio), round(size * ratio))
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint(p, name, QRectF(0, 0, size * ratio, size * ratio), colour or theme.FG, stroke)
    p.end()
    out.setDevicePixelRatio(ratio)
    return out


class _Engine(QIconEngine):
    """An icon that takes the colour of the moment: the theme's, or lighter when it is off."""

    def __init__(self, name: str, role: str = "", on_role: str = "ACCENT") -> None:
        super().__init__()
        self.name, self.role, self.on_role = name, role, on_role

    def paint(self, painter: QPainter, rect, mode, state) -> None:  # type: ignore[no-untyped-def]
        role = "FG_SUBTLE" if mode == QIcon.Mode.Disabled else self.on_role if state == QIcon.State.On else self.role or "FG"
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(rect.width(), rect.height())
        left = 0.0 if rect.width() > rect.height() else (rect.width() - side) / 2      # wider than high: with a gap to the text
        where = QRectF(rect.x() + left, rect.y() + (rect.height() - side) / 2, side, side)
        paint(painter, self.name, where, role if role.startswith("#") else theme.of(role))
        painter.restore()

    def pixmap(self, size: QSize, mode, state) -> QPixmap:  # type: ignore[no-untyped-def]
        out = QPixmap(size)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        self.paint(p, out.rect(), mode, state)
        p.end()
        return out

    def clone(self) -> QIconEngine:
        return _Engine(self.name, self.role, self.on_role)


def icon(name: str, role: str = "", on_role: str = "ACCENT") -> QIcon:
    """``role``: a colour of the theme by its name ("FG_MUTED") - then it follows the theme - or a colour itself."""
    if name not in _drawings():
        raise KeyError(f"no icon {name!r}")
    return QIcon(_Engine(name, role, on_role))


def put(button: QAbstractButton, name: str, role: str = "", on_role: str = "ACCENT", size: int = 16) -> QAbstractButton:
    """An icon on a button; "primary" and other filled buttons get the colour of their text."""
    if not role:
        role = {"primary": "ON_ACCENT", "danger": "DANGER", "quiet": "ACCENT", "plain": "FG_MUTED"}.get(button.objectName(), "FG")
    if button.objectName() == "live":
        on_role = "#ffffff"
    button.setIcon(icon(name, role, on_role))
    button.setIconSize(QSize(theme.px(size + (4 if button.text() else 0)), theme.px(size)))
    return button
