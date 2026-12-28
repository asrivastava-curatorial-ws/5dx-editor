"""What is seen beside the timeline: the film's picture, the platform in motion, the use of its limits."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFontMetricsF,
    QImage,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from fivedx_motion.platform_config import PlatformConfig

from . import icons, theme
from .widgets import axis_text, signed


def stroke_colour(u: float) -> QColor:
    """Green, amber, red as an actuator comes near either end of its stroke (u = 0..1)."""
    u = max(0.0, min(1.0, u))
    return QColor(theme.SUCCESS if u < 0.6 else theme.ATTENTION if u < 0.85 else theme.DANGER)


class PictureView(QWidget):
    """The picture under the playhead, as large as there is room; without one, what to do."""

    def __init__(self, text: str = "", icon: str = "clapperboard") -> None:
        super().__init__()
        self._image: QImage | None = None
        self._scaled: QPixmap | None = None
        self._text, self._icon = text, icon
        self.setMinimumSize(theme.px(280), theme.px(150))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def text(self) -> str:
        return self._text

    def has_picture(self) -> bool:
        return self._image is not None

    def clear(self, text: str = "") -> None:
        self._image = self._scaled = None
        self._text = text
        self.update()

    def set_frame(self, frame: np.ndarray) -> None:
        """An RGB picture (height x width x 3)."""
        h, w = frame.shape[:2]
        self._image = QImage(frame.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self._scaled = None
        self.update()

    def resizeEvent(self, event: object) -> None:
        self._scaled = None
        super().resizeEvent(event)  # type: ignore[arg-type]

    def paintEvent(self, _event: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), theme.px(12), theme.px(12))
        p.fillPath(shape, QColor(theme.PICTURE))
        if self._image is not None:
            ratio = self.devicePixelRatioF()
            if self._scaled is None:
                self._scaled = QPixmap.fromImage(self._image).scaled(QSize(round(self.width() * ratio), round(self.height() * ratio)),
                                                                     Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self._scaled.setDevicePixelRatio(ratio)
            size = self._scaled.deviceIndependentSize()
            p.setClipPath(shape)
            p.drawPixmap(QPointF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2), self._scaled)
        else:
            size_i = theme.px(34)
            lines = self._text.count("\n") + 1 if self._text else 0
            block = size_i + (theme.px(14) + lines * theme.px(20) if lines else 0)
            top = (self.height() - block) / 2
            icons.paint(p, self._icon, QRectF((self.width() - size_i) / 2, top, size_i, size_i), "#4b5463", 1.5)
            if lines:
                p.setPen(QColor("#8b94a3"))
                p.setFont(theme.font(9.75))
                p.drawText(QRectF(theme.px(16), top + size_i + theme.px(12), self.width() - theme.px(32), self.height()),
                           int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), self._text)
        p.end()


class PlatformView(QWidget):
    """The platform of the profile in three dimensions, drawn with QPainter (no OpenGL driver needed)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(theme.px(230), theme.px(150))
        self.profile: PlatformConfig | None = None
        self.pose = np.zeros(6)
        self.lengths: np.ndarray | None = None
        self.trail: np.ndarray | None = None
        self.numbers = True                     # the pose and the actuators as figures
        self._home()
        self.magnify = 1.0          # a small platform (a model on servos) is drawn larger: metres -> the view's units
        self._shift = 0.0           # up or down, so that the platform stands in the middle of the room it has
        self._drag: QPointF | None = None
        self.setMouseTracking(False)
        self.setToolTip("Drag to look from another side, wheel to come nearer, double click for the first view")

    def _home(self) -> None:
        self.yaw, self.elev, self.zoom = math.radians(-35.0), math.radians(22.0), 1.0

    def set_profile(self, profile: PlatformConfig) -> None:
        self.profile = profile
        self.lengths = profile.geometry.leg_lengths(np.zeros(6))
        geo = profile.geometry
        extent = max(float(np.max(np.linalg.norm(geo.base_joints[:, :2], axis=1))), float(geo.neutral_position[2]))
        self.magnify = 1.0 if extent >= 0.4 else 0.7 / max(extent, 1e-3)
        self.update()

    def set_state(self, pose: np.ndarray, trail: np.ndarray | None = None) -> None:
        self.pose = np.asarray(pose, dtype=np.float64)
        if self.profile is not None:
            self.lengths = self.profile.geometry.leg_lengths(self.pose + self.profile.calibration.zero_offsets)
        self.trail = trail
        self.update()

    # ------------------------------------------------------------ camera
    def _project(self, pts: np.ndarray, world: bool = True) -> list[QPointF]:
        """World (X fwd, Y left, Z up) -> screen, with an orbiting perspective camera.

        ``world``: the points are metres on the platform (magnified for a small one); otherwise the view's own units."""
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        ce, se = math.cos(self.elev), math.sin(self.elev)
        out = []
        w, h = self.width(), self.height() - (theme.px(24) if self.numbers else 0)      # (below: the actuators' figures)
        scale = 0.64 * min(w * 0.9, h) * self.zoom
        middle = w * (0.5 if not self.numbers else 0.66 if self._aside() else 0.57 if self._one_column() else 0.5)      # beside the figures
        centre = np.array([0.0, 0.0, 0.45])
        k = self.magnify if world else 1.0
        for p in np.atleast_2d(pts):
            x, y, z = p * k - centre
            xr = cy * x - sy * y                 # about Z (yaw), then the camera's own tilt
            yr = sy * x + cy * y
            depth = xr * ce + z * se
            up = -xr * se + z * ce
            persp = 6.0 / (6.0 + depth)
            out.append(QPointF(middle - yr * scale * persp, h * 0.55 - up * scale * persp + self._shift))
        return out

    def _centre(self) -> None:
        """Put the platform at rest into the middle between the figures above and those below it."""
        if self.profile is None:
            return
        self._shift = 0.0
        geo = self.profile.geometry
        seen = QPolygonF(self._project(np.vstack([geo.base_joints, geo.joint_positions(self.profile.calibration.zero_offsets)]))).boundingRect()
        above = theme.px(12 + 3 * 17) if self.numbers and not self._one_column() else 0
        below = theme.px(24) if self.numbers else 0
        self._shift = above + (self.height() - below - above) / 2 - seen.center().y()

    def _aside(self) -> bool:
        """Wide and low: the figures stand beside the platform."""
        return self.width() > 1.55 * (self.height() - theme.px(24))

    def _one_column(self) -> bool:
        return self._aside() or self.width() < 2 * self._column() + theme.px(120)

    def _column(self) -> float:
        """The width of a column of the pose's figures."""
        return (QFontMetricsF(theme.font(8)).horizontalAdvance("Heave ")
                + QFontMetricsF(theme.font(8.5, medium=True)).horizontalAdvance("-1888 mm ") + theme.px(10))

    # ------------------------------------------------------------- input
    def mousePressEvent(self, e: QMouseEvent) -> None:
        self._drag = e.position()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if self._drag is not None:
            d = e.position() - self._drag
            self._drag = e.position()
            self.yaw -= d.x() * 0.01
            self.elev = max(-0.2, min(1.4, self.elev + d.y() * 0.01))
            self.update()

    def mouseReleaseEvent(self, _e: QMouseEvent) -> None:
        self._drag = None

    def mouseDoubleClickEvent(self, _e: QMouseEvent) -> None:
        self._home()
        self.update()

    def wheelEvent(self, e: QWheelEvent) -> None:
        self.zoom = max(0.4, min(3.0, self.zoom * (1.1 if e.angleDelta().y() > 0 else 1 / 1.1)))
        self.update()

    # ------------------------------------------------------------ drawing
    def _floor(self, p: QPainter) -> None:
        circle = np.linspace(0.0, 2 * math.pi, 73)
        for k, radius in enumerate((1.25, 0.9, 0.55)):
            ring = QPolygonF(self._project(np.column_stack([radius * np.cos(circle), radius * np.sin(circle), np.zeros_like(circle)]), world=False))
            p.setPen(QPen(QColor(theme.BORDER_MUTED), 1))
            p.setBrush(theme.colour(theme.INSET, 90) if k == 0 else Qt.BrushStyle.NoBrush)
            p.drawPolygon(ring)
        p.setPen(QPen(QColor(theme.BORDER_MUTED), 1))
        for a, b in (((-1.25, 0.0, 0.0), (1.25, 0.0, 0.0)), ((0.0, -1.25, 0.0), (0.0, 1.25, 0.0))):
            p.drawLine(*self._project(np.array([a, b]), world=False))

    def paintEvent(self, _event: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), theme.px(12), theme.px(12))
        p.fillPath(shape, QColor(theme.SUBTLE))
        p.setClipPath(shape)
        if self.profile is None:
            p.setPen(QColor(theme.FG_SUBTLE))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No platform")
            p.end()
            return
        round_pen = (Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        geo = self.profile.geometry
        steel, dark = QColor(theme.FG_SUBTLE), QColor(theme.BORDER)
        self._centre()
        self._floor(p)
        pose = self.pose + self.profile.calibration.zero_offsets
        origin, rot = geo.transform(pose)
        base = geo.base_joints
        pivot_base = pivot_top = None
        if geo.legs < 6:                    # a seat: a central column up to its pivot
            pivot_top = origin + rot @ geo.rotation_centre
            pivot_base = np.array([pivot_top[0], pivot_top[1], float(base[:, 2].min())])
        # base plate (two actuators: a triangle with the column's foot)
        plate = base if geo.legs > 2 or pivot_base is None else np.vstack([base, pivot_base])
        order = np.argsort(np.arctan2(plate[:, 1], plate[:, 0]))
        p.setPen(QPen(dark, 1.5, *round_pen))
        p.setBrush(QColor(theme.RAISED))
        p.drawPolygon(QPolygonF(self._project(plate[order])))
        # actuators
        joints = geo.joint_positions(pose)
        act = self.profile.actuators
        mid = (act.lower + act.upper) / 2
        half = (act.upper - act.lower) / 2
        lengths = self.lengths if self.lengths is not None else geo.neutral_lengths()
        tips = geo.horn_tips(pose) if geo.arms is not None else None
        unit = max(1.0, min(self.width(), self.height()) / 300) * min(self.zoom, 1.6)
        if pivot_base is not None and pivot_top is not None:
            p.setPen(QPen(dark, 9 * unit, *round_pen))
            p.drawLine(*self._project(np.array([pivot_base, pivot_top])))
        for i in range(geo.legs):
            util = min(abs(lengths[i] - mid[i]) / half[i], 2.0)
            if tips is not None:               # a servo arm: the horn (coloured by how much of its range is used), then the rod
                a, b, c = self._project(np.array([base[i], tips[i], joints[i]]))
                p.setPen(QPen(steel, 2.2 * unit, *round_pen))
                p.drawLine(b, c)
                p.setPen(QPen(stroke_colour(util), 5.5 * unit, *round_pen))
                p.drawLine(a, b)
                continue
            knee = base[i] + (joints[i] - base[i]) * 0.52
            a, b, c = self._project(np.array([base[i], knee, joints[i]]))
            p.setPen(QPen(stroke_colour(util), 3.2 * unit, *round_pen))
            p.drawLine(b, c)
            p.setPen(QPen(steel, 6.5 * unit, *round_pen))
            p.drawLine(a, b)
        # trail of the rotation centre
        if self.trail is not None and len(self.trail) > 1:
            path = QPolygonF(self._project(self.trail))
            if max(path.boundingRect().width(), path.boundingRect().height()) > theme.px(14):      # (less is only a speck)
                p.setPen(QPen(theme.colour(theme.ACCENT, 170), 1.6, *round_pen))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolyline(path)
        # moving platform
        top = joints
        if geo.legs == 2 and pivot_top is not None:       # two actuators: the seat is held at its pivot too
            top = np.vstack([joints, pivot_top])
        local = np.vstack([geo.platform_joints, geo.rotation_centre])[: len(top)]
        porder = np.argsort(np.arctan2(local[:, 1] - local[:, 1].mean(), local[:, 0] - local[:, 0].mean()))
        p.setPen(QPen(QColor(theme.ACCENT), 1.8, *round_pen))
        p.setBrush(theme.colour(theme.ACCENT_EMPHASIS, 105))
        p.drawPolygon(QPolygonF(self._project(top[porder])))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.ACCENT))
        for q in self._project(joints):
            p.drawEllipse(q, 2.6 * unit, 2.6 * unit)
        # which way is forward
        reach = 0.46 / self.magnify
        ends = [origin, origin + rot @ np.array([reach, 0.0, 0.0])]
        wing = [origin + rot @ np.array([reach * 0.8, s * reach * 0.12, 0.0]) for s in (1, -1)]
        a, b, c, d = self._project(np.array([*ends, *wing]))
        p.setPen(QPen(QColor(theme.FG), 1.8, *round_pen))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(a, b)
        p.drawPolyline(QPolygonF([c, b, d]))
        if self.numbers:
            self._figures(p, lengths)
        p.end()

    def _figures(self, p: QPainter, lengths: np.ndarray) -> None:
        assert self.profile is not None
        geo, act, s = self.profile.geometry, self.profile.actuators, self.pose
        small, value = theme.font(8), theme.font(8.5, medium=True)
        x, y, row = theme.px(12), theme.px(12), theme.px(17)
        rows = [(name, axis_text(k, s[k])) for k, name in
                enumerate(("Surge", "Sway", "Heave", "Roll", "Pitch", "Yaw"))]
        column, one = self._column(), self._one_column()
        name_w = QFontMetricsF(small).horizontalAdvance("Heave") + theme.px(8)
        row = min(row, int((self.height() - theme.px(40)) / 6)) if one else row
        for k, (name, text) in enumerate(rows):
            cx = x + (0 if one or k < 3 else column)
            cy = y + (k if one else k % 3) * row
            p.setFont(small)
            p.setPen(QColor(theme.FG_SUBTLE))
            p.drawText(QRectF(cx, cy, name_w, row), int(Qt.AlignmentFlag.AlignVCenter), name)
            p.setFont(value)
            p.setPen(QColor(theme.FG_MUTED))
            p.drawText(QRectF(cx + name_w, cy, column, row), int(Qt.AlignmentFlag.AlignVCenter), text)
        if geo.arms is not None:
            text = "Horns  " + "  ".join(f"{signed(h)}°" for h in np.degrees(geo.horn_angles(s + self.profile.calibration.zero_offsets)))
        else:
            text = "Legs  " + "  ".join(f"{(ln - mn) * 1000:.0f}" for ln, mn in zip(lengths, act.min_length, strict=True)) + "  mm"
        p.setFont(small)
        p.setPen(QColor(theme.FG_SUBTLE))
        p.drawText(QRectF(x, self.height() - theme.px(26), self.width() - 2 * x, theme.px(18)), int(Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, self.width() - 2 * x))


class LimitsView(QWidget):
    """How much of each limit the motion uses at the playhead: five small bars."""

    NAMES = ("Speed", "Accel.", "Jerk", "Reach", "Stroke")

    def __init__(self) -> None:
        super().__init__()
        self.values: list[float] | None = None
        self.names = list(self.NAMES)
        self._text = ""
        self.setFixedHeight(theme.px(40))
        self.setMinimumWidth(theme.px(230))
        self.setToolTip("How much of the platform's limits the motion uses at the playhead")

    def set(self, values: list[float] | None, stroke_name: str = "Stroke", text: str = "") -> None:
        self.values, self._text = values, text
        self.names[-1] = stroke_name
        self.setToolTip(text or "How much of the platform's limits the motion uses at the playhead")
        self.update()

    def text(self) -> str:
        return self._text

    def paintEvent(self, _event: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gap = theme.px(12)
        w = (self.width() - gap * 4) / 5
        for k, name in enumerate(self.names):
            v = self.values[k] if self.values is not None else 0.0
            x = k * (w + gap)
            p.setFont(theme.font(7.75))
            p.setPen(QColor(theme.FG_SUBTLE))
            m = QFontMetricsF(p.font())
            shown = f"{v * 100:.0f} %" if self.values is not None else ""
            right = m.horizontalAdvance("100 %") if w > m.horizontalAdvance("Speed 100 % ") else 0.0      # little room: the bar says it
            p.drawText(QRectF(x, theme.px(4), w - right, theme.px(16)), int(Qt.AlignmentFlag.AlignVCenter), m.elidedText(name, Qt.TextElideMode.ElideRight, w - right + 1))
            colour = stroke_colour(v)
            p.setPen(QColor(theme.FG_MUTED) if v < 0.85 else colour)
            if right:
                p.drawText(QRectF(x + w - right - 2, theme.px(4), right + 2, theme.px(16)), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight), shown)
            bar = QRectF(x, theme.px(25), w, theme.px(4))
            r = bar.height() / 2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.BORDER_MUTED))
            p.drawRoundedRect(bar, r, r)
            if v > 0.004:
                bar.setWidth(max(bar.height(), w * min(v, 1.0)))
                p.setBrush(colour)
                p.drawRoundedRect(bar, r, r)
        p.end()
