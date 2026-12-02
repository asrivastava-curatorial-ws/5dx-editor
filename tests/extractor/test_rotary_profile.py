"""The Editor with a platform on servo arms: fitting a motion to it, the validation table, the 3D view."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from fivedx_extractor.constraints import apply_constraints
from fivedx_extractor.platform_config import load_platform_config
from fivedx_extractor.signals import fade_envelope
from fivedx_extractor.validation import validate

ROTARY = Path(__file__).resolve().parents[2] / "config" / "platforms" / "example-rotary-6dof.toml"
FS = 100.0


def _wild(n: int) -> np.ndarray:
    rng = np.random.default_rng(11)
    t = np.arange(n) / FS
    raw = np.column_stack([a * np.sin(2 * np.pi * f * t + p) for a, f, p in zip(        # 1.5 times what the model can do
        [0.018, 0.018, 0.015, 0.21, 0.21, 0.3], rng.uniform(0.2, 1.2, 6), rng.uniform(0, 6, 6), strict=True)])
    return raw * fade_envelope(n, FS, 1.0)[:, None]


def test_constraints_fit_a_motion_to_the_servos() -> None:
    profile = load_platform_config(ROTARY)
    raw = _wild(int(15 * FS))
    before = validate(raw, FS, profile)
    assert not before.passed and any("horn angles" in v for v in before.violations)
    result = apply_constraints(raw, FS, profile)
    report = validate(result.motion, FS, profile)
    assert result.converged and report.passed, report.violations
    assert report.actuators["kind"] == "rotary" and report.actuators["stroke_ok"]
    assert 0.2 < report.actuators["stroke_utilisation"] <= 1.0
    reach = np.max(np.abs(result.motion), axis=0) / profile.limits.position_max
    assert float(reach.max()) > 0.5 and float(reach.min()) > 0.15         # it still moves on every axis: not flattened
    rows = {name: (value, limit, status) for name, value, limit, status in report.rows()}
    assert rows["servo speed"][0].endswith("deg/s") and rows["servo speed"][1] == "300 deg/s"
    assert rows["horn range used"][2] == "OK" and "actuator velocity" not in rows


def test_linear_profiles_keep_their_table() -> None:
    from fivedx_extractor.pipeline import DEFAULT_PROFILE

    profile = load_platform_config(DEFAULT_PROFILE)
    report = validate(np.zeros((200, 6)), FS, profile)
    names = [r[0] for r in report.rows()]
    assert "actuator velocity" in names and "stroke utilisation" in names and "servo speed" not in names
    assert report.actuators["kind"] == "linear"


def test_the_3d_view_draws_horns_and_rods() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtGui import QImage

    from fivedx_extractor.gui.preview3d import PlatformView
    from fivedx_extractor.pipeline import DEFAULT_PROFILE

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    view = PlatformView()
    view.resize(420, 320)
    view.set_profile(load_platform_config(DEFAULT_PROFILE))
    assert view.magnify == 1.0                                            # a full-size platform is drawn as before
    big = QImage(view.size(), QImage.Format.Format_ARGB32)
    view.render(big)
    view.set_profile(load_platform_config(ROTARY))
    assert 4.0 < view.magnify < 8.0                                       # a 15 cm model fills the view too
    view.set_state(np.array([0.0, 0.0, 0.006, 0.05, -0.04, 0.0]))
    small = QImage(view.size(), QImage.Format.Format_ARGB32)
    view.render(small)
    colours = {small.pixelColor(x, y).name() for x in range(0, 420, 3) for y in range(60, 320, 3)}
    assert len(colours) > 6 and small != big                             # plates, horns, rods, grid: not an empty picture
    view.deleteLater()
    app.processEvents()
