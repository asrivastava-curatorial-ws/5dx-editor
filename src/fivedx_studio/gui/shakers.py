"""Shakers and subwoofers: which sound output plays the bass of a film and its seat vibration.

The venue's patch has two places for them: ``[audio]``, a sound output of this computer, and
``[output.esp32.audio]``, the outputs of the ESP32 boards. Each has a card in this window.
"""

from __future__ import annotations

import copy
import re
import time
from collections.abc import Callable
from typing import Any

import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from fivedx_fx.audio import AudioOutput, AudioState, BassRenderer, list_output_devices
from fivedx_fx.patch import AudioConfig

from . import icons, theme
from .widgets import Card, Switch, button, hrow, label, ok_cancel

USUAL = "The usual sound output"
SIDES = (("Left and right", [1, 2]), ("Left", [1]), ("Right", [2]))
MOST_CHANNELS = 32
TRY_S = 3.0          # the tone grows for this long, from nothing to the strongest a show can make
FALL_S = 0.15        # and then ends, not at once: that would be a thump


def shaker_words(data: dict[str, Any]) -> str:
    """Where a patch plays the bass, in a few words."""
    audio, out = data.get("audio") or {}, data.get("output") or {}
    where = []
    if audio.get("enabled"):
        where.append(str(audio.get("device") or USUAL[0].lower() + USUAL[1:]))
    if out.get("protocol") == "esp32" and ((out.get("esp32") or {}).get("audio") or {}).get("enabled", True):
        where.append("the ESP32 boards")
    return "On: " + ", ".join(where) if where else "Off"


def channels_of(text: str) -> list[int]:
    """The outputs a text names: "Left", or "3, 4" on an interface with more than two."""
    known = dict(SIDES).get(text.strip())
    return list(known) if known else sorted({int(n) for n in re.findall(r"\d+", text)})


class ShakerCard(Card):
    """One place that plays the bass. ``had`` is its part of the patch; `values` gives the new one."""

    def __init__(self, text: str, hint: str, had: dict[str, Any], on: bool, outputs: list[str] | None = None) -> None:
        super().__init__(spacing=10)
        self.had = dict(had)
        self.default_on = on
        self.on = Switch(text)
        self.on.setChecked(bool(had.get("enabled", on)))
        self.add(self.on, label(hint, "hint", wrap=True))
        self.fields = QWidget()
        grid = QGridLayout(self.fields)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(theme.px(10))
        grid.setVerticalSpacing(theme.px(9))
        grid.setColumnStretch(1, 1)
        self.device: QComboBox | None = None
        if outputs is not None:
            self.device = self._devices(str(had.get("device", "")), outputs)
            self._row(grid, "Sound output", self.device, tip="What the amplifier of the shakers hangs on")
        count = int(had.get("channels", 2)) if outputs is not None else 2
        every = list(range(1, count + 1))
        self.bass_to = self._sides(had.get("bass_channels", every), outputs is not None)
        self.bass = self._number(float(had.get("bass_gain_db", 0.0)), -60.0, 24.0, " dB")
        self._row(grid, "Bass of the film", self.bass_to, self.bass, "The low part of the film's sound, as the programme has it")
        self.vibration_to = self._sides(had.get("vibration_channels", every), outputs is not None)
        self.vibration = self._number(float(had.get("vibration_gain_db", -6.0)), -60.0, 24.0, " dB")
        self._row(grid, "Seat vibration", self.vibration_to, self.vibration, "The lane Seat vibration, as a deep tone")
        self.tone = self._number(float(had.get("vibration_frequency_hz", 45.0)), 10.0, 200.0, " Hz")
        self._row(grid, "Its tone", None, self.tone, "The tone at which the shaker is strongest; its data sheet has it")
        self.earlier = QSpinBox()
        self.earlier.setRange(-1000, 1000)
        self.earlier.setSingleStep(5)
        self.earlier.setSuffix(" ms")
        self.earlier.setValue(round(float(had.get("latency_offset_s", 0.0)) * 1000))
        self._row(grid, "Play earlier by", None, self.earlier, "If the shakers come late against the picture: by how much. Minus is later")
        self.add(self.fields)
        self.on.toggled.connect(self.fields.setEnabled)
        self.fields.setEnabled(self.on.isChecked())
        self._shown = {box: box.value() for box in (self.bass, self.vibration, self.tone, self.earlier)}

    # ------------------------------------------------------------------ building
    @staticmethod
    def _row(grid: QGridLayout, text: str, first: QWidget | None, second: QWidget | None = None, tip: str = "") -> None:
        row = grid.rowCount()
        name = label(text)
        name.setToolTip(tip)
        grid.addWidget(name, row, 0)
        for column, widget in ((1, first), (2, second)):
            if widget is None:
                continue
            widget.setToolTip(tip)
            widget.setAccessibleName(f"{text}: {'where' if column == 1 else 'level'}" if first and second else text)
            if column == 2:
                widget.setFixedWidth(theme.px(120))
            grid.addWidget(widget, row, column, 1, 1 if second is not None or column == 2 else 2)

    @staticmethod
    def _devices(wanted: str, names: list[str]) -> QComboBox:
        out = QComboBox()
        out.addItem(USUAL, "")
        match = next((n for n in names if wanted and wanted.lower() in n.lower()), "")
        if wanted and not match:
            out.addItem(f"{wanted}  (not connected now)", wanted)
        for name in names:
            out.addItem(name, wanted if name == match else name)       # the patch may name only a part of it: that stays
        out.setCurrentIndex(max(0, out.findData(wanted)))
        return out

    @staticmethod
    def _sides(channels: Any, any_number: bool) -> QComboBox:
        out = QComboBox()
        out.setEditable(any_number)
        for text, _numbers in SIDES:
            out.addItem(text)
        numbers = [int(c) for c in channels]
        text = next((name for name, known in SIDES if known == numbers), ", ".join(str(n) for n in numbers))
        if out.findText(text) < 0:
            out.addItem(text)
        out.setCurrentText(text)
        return out

    @staticmethod
    def _number(value: float, least: float, most: float, unit: str) -> QDoubleSpinBox:
        out = QDoubleSpinBox()
        out.setRange(least, most)
        out.setDecimals(1)
        out.setSuffix(unit)
        out.setValue(value)
        return out

    # ------------------------------------------------------------------ what was chosen
    def problem(self) -> str:
        """What is wrong with the choice, in a sentence; empty if nothing is."""
        for name, box in (("bass", self.bass_to), ("seat vibration", self.vibration_to)):
            numbers = channels_of(box.currentText())
            if self.on.isChecked() and (not numbers or not all(1 <= n <= MOST_CHANNELS for n in numbers)):
                return f"Which outputs play the {name}? Left, Right, or numbers such as 3, 4."
        return ""

    def values(self) -> dict[str, Any]:
        """This part of the patch. What has its usual value and was not written there stays unwritten."""
        out = dict(self.had)

        def put(key: str, value: Any, usual: Any) -> None:
            if value != usual or key in out:
                out[key] = value

        def number(key: str, box: QDoubleSpinBox | QSpinBox, usual: float, unit: float = 1.0) -> None:
            if box.value() != self._shown[box] or key not in out:       # one that was not touched keeps every digit of the file
                put(key, box.value() * unit, usual)

        put("enabled", self.on.isChecked(), self.default_on)
        bass, vibration = channels_of(self.bass_to.currentText()), channels_of(self.vibration_to.currentText())
        every = [1, 2]
        if self.device is not None:
            put("device", self.device.currentData(), "")
            count = max(int(out.get("channels", 2)), *bass, *vibration, 1)
            put("channels", count, 2)
            every = list(range(1, count + 1))
        put("bass_channels", bass or every, every)
        put("vibration_channels", vibration or every, every)
        number("vibration_frequency_hz", self.tone, 45.0)
        number("bass_gain_db", self.bass, 0.0)
        number("vibration_gain_db", self.vibration, -6.0)
        number("latency_offset_s", self.earlier, 0.0, 0.001)
        return out


class LoudestBass:
    """In place of a film: a bass as loud as a film's can be, on the tone of the seat vibration."""

    def __init__(self, hz: float, level: Callable[[float], float]) -> None:
        self.hz, self.level = hz, level
        self._phase = 0.0

    def read(self, _reader: int, frames: int, rate: int, now: float) -> np.ndarray:
        phase = self._phase + 2.0 * np.pi * self.hz / rate * np.arange(1, frames + 1)
        self._phase = float(phase[-1] % (2.0 * np.pi))
        return np.asarray(np.sin(phase) * np.linspace(self.level(now), self.level(now + frames / rate), frames), dtype=np.float32)


class ShakersDialog(QDialog):
    """Where the bass and the seat vibration of every film are played, how strongly, how early."""

    def __init__(self, parent: QWidget | None, data: dict[str, Any], outputs: list[str] | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Shakers")
        self.data = data
        self.backend = ""                       # "null": a test without a sound card
        self.sound: AudioOutput | None = None
        self._bass: LoudestBass | None = None
        self._since = 0.0
        out = data.get("output") or {}
        lay = QVBoxLayout(self)
        lay.addWidget(label("Shakers and subwoofers play the bass of the film and the lane Seat vibration, in step with the picture. "
                            "The film's own sound comes from the headsets and screens.", "hint", wrap=True))
        self.computer = ShakerCard("On a sound output of this computer", "Behind the output an amplifier, behind the amplifier the shakers.",
                                   data.get("audio") or {}, False, list_output_devices() if outputs is None else outputs)
        self.btn_try = button("Try it", self.try_it, "play", tip="Bass and seat vibration together, for three seconds: it begins softly and grows to the strongest a show can make")
        self.lbl_try = label("", "small", wrap=True)
        row = hrow(self.btn_try, self.lbl_try)
        row.setStretch(1, 1)
        self.computer.add(row)
        self.computer.body.addStretch(1)
        self.computer.on.toggled.connect(self.btn_try.setEnabled)
        self.btn_try.setEnabled(self.computer.on.isChecked())
        places = QHBoxLayout()
        places.setSpacing(theme.px(12))
        places.addWidget(self.computer, 1)
        self.boards: ShakerCard | None = None
        if out.get("protocol") == "esp32":
            self.boards = ShakerCard("On the sound outputs of the ESP32 boards", "Every platform's board plays for its own platform. A board without a sound output is left out.",
                                     (out.get("esp32") or {}).get("audio") or {}, True)
            self.boards.body.addStretch(1)
            places.addWidget(self.boards, 1)
        lay.addLayout(places)
        self.message = label("", "warning", wrap=True)
        self.message.setVisible(False)
        lay.addWidget(self.message)
        lay.addStretch(1)
        lay.addWidget(ok_cancel(self))
        self._end = QTimer(self)
        self._end.setSingleShot(True)
        self._end.timeout.connect(self.stop_trying)
        self.setMinimumWidth(theme.px(520 if self.boards is None else 960))
        theme.adopt(self)

    # ------------------------------------------------------------------ listening
    def _level(self, now: float) -> float:
        """How strong the tone is at a moment, 0 to 1; never quite 0 before its end, so that bass and vibration swing together."""
        t = now - self._since
        return min(max(t / TRY_S, 1e-6), max(1.0 - (t - TRY_S) / FALL_S, 0.0), 1.0)

    def _state(self) -> AudioState:
        """What the sound output asks for again and again while it is tried."""
        return AudioState(active=True, vibration=self._level(time.monotonic()), feed=self._bass)

    def try_it(self) -> None:
        """Bass and seat vibration on the chosen output, growing to the strongest a show can make. Again: silence."""
        if self.sound is not None:
            self.stop_trying()
            return
        problem = self.computer.problem()
        if problem:
            self.lbl_try.setText(problem)
            return
        chosen = {k: v for k, v in self.computer.values().items() if k in AudioConfig.__dataclass_fields__}
        sound = AudioOutput(BassRenderer(AudioConfig(**chosen)), self._state, self.backend)
        self._bass = LoudestBass(self.computer.tone.value(), self._level)
        self._since = time.monotonic()
        if not sound.start():
            self.lbl_try.setText(sound.error[:1].upper() + sound.error[1:])
            return
        self.sound = sound
        self.btn_try.setText("Stop")
        icons.put(self.btn_try, "square")
        self.lbl_try.setText("It grows for three seconds, on the " + sound.device_name + ".")
        self._end.start(int((TRY_S + FALL_S) * 1000) + 150)

    def stop_trying(self) -> None:
        self._end.stop()
        if self.sound is not None:
            self.sound.stop()
            self.lbl_try.setText(self.sound.error)
        self.sound = None
        self.btn_try.setText("Try it")
        icons.put(self.btn_try, "play")

    # ------------------------------------------------------------------ the end
    def accept(self) -> None:
        problem = self.computer.problem() or (self.boards.problem() if self.boards is not None else "")
        self.message.setText(problem)
        self.message.setVisible(bool(problem))
        if not problem:
            super().accept()

    def done(self, result: int) -> None:
        self.stop_trying()
        super().done(result)

    def result_data(self) -> dict[str, Any]:
        """The patch with what was chosen here."""
        out = copy.deepcopy(self.data)
        audio = self.computer.values()
        if audio:
            out["audio"] = audio
        if self.boards is not None:
            values = self.boards.values()
            if values:
                out["output"].setdefault("esp32", {})["audio"] = values
        return out
