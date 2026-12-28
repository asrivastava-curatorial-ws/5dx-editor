"""The window for shakers and subwoofers: its two parts of the patch, and trying it out."""

from __future__ import annotations

import copy
import os
import time
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QDialog

from fivedx_fx.audio import AudioState, BassRenderer
from fivedx_fx.patch import patch_from_dict
from fivedx_studio.gui import shakers, theme
from fivedx_studio.gui.shakers import USUAL, LoudestBass, ShakersDialog, channels_of, shaker_words
from fivedx_studio.theatre import patch_words

OUTPUTS = ["Built-in Audio Analog Stereo", "USB Audio CODEC Analog Stereo"]
SACN: dict[str, Any] = {"output": {"protocol": "sacn"}, "fixtures": []}
BOARDS: dict[str, Any] = {"output": {"protocol": "esp32", "esp32": {"theatre": "192.168.10.150"}}, "fixtures": []}


@pytest.fixture(scope="module")
def app() -> QApplication:
    out = QApplication.instance() or QApplication([])
    theme.apply(out)
    return out  # type: ignore[return-value]


def wait(app: QApplication, cond: Callable[[], bool], seconds: float = 5.0) -> None:
    end = time.monotonic() + seconds
    while not cond() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert cond(), "timed out"


def test_a_sound_output_of_this_computer(app: QApplication) -> None:
    window = ShakersDialog(None, SACN, OUTPUTS)
    card = window.computer
    assert card.device is not None and card.device.currentText() == USUAL and not card.on.isChecked()
    assert not card.fields.isEnabled() and not window.btn_try.isEnabled() and window.boards is None
    assert window.result_data() == SACN                       # nothing chosen, nothing written
    card.on.setChecked(True)
    assert card.fields.isEnabled() and window.result_data()["audio"] == {"enabled": True}
    card.device.setCurrentIndex(card.device.findText(OUTPUTS[1]))
    card.bass_to.setCurrentText("Left")
    card.vibration_to.setCurrentText("3, 4")                  # an interface with more than two outputs
    card.vibration.setValue(-3.0)
    card.tone.setValue(38.0)
    card.earlier.setValue(35)
    got = window.result_data()
    assert got["audio"] == {"enabled": True, "device": OUTPUTS[1], "channels": 4, "bass_channels": [1], "vibration_channels": [3, 4],
                            "vibration_frequency_hz": 38.0, "vibration_gain_db": -3.0, "latency_offset_s": 0.035}
    patch = patch_from_dict(copy.deepcopy(got))
    assert patch.problems([]) == [] and patch.audio.enabled and patch.audio.latency_offset_s == 0.035 and "shakers" in patch_words(patch, [])
    assert shaker_words(got) == f"On: {OUTPUTS[1]}" and shaker_words(SACN) == "Off"
    # the outputs must be some; the window stays open and says what it wants
    card.vibration_to.setCurrentText("the back")
    window.accept()
    assert window.result() != QDialog.DialogCode.Accepted and "seat vibration" in window.message.text()
    card.vibration_to.setCurrentText("Right")
    window.accept()
    assert window.result() == QDialog.DialogCode.Accepted and window.result_data()["audio"]["vibration_channels"] == [2]
    theme.dispose(window)


def test_what_was_not_touched_stays_as_it_was_written(app: QApplication) -> None:
    had = {**SACN, "audio": {"enabled": True, "device": "USB", "bass_gain_db": -2.25, "latency_offset_s": 0.0125, "buffer_ms": 20, "vibration_frequency_hz": 45}}
    window = ShakersDialog(None, had, OUTPUTS)
    assert window.computer.device is not None and window.computer.device.currentText() == OUTPUTS[1]      # the patch names a part of it
    assert window.result_data() == had
    window.computer.on.setChecked(False)
    assert window.result_data()["audio"] == {**had["audio"], "enabled": False}       # off, with everything kept for later
    theme.dispose(window)
    # the sound card is not there today
    away = ShakersDialog(None, had, OUTPUTS[:1])
    assert away.computer.device is not None and away.computer.device.currentText() == "USB  (not connected now)" and away.result_data() == had
    away.try_it()
    assert away.sound is None and away.lbl_try.text() == "No sound output is called 'USB'"
    theme.dispose(away)


def test_the_boards_play_unless_they_are_switched_off(app: QApplication) -> None:
    window = ShakersDialog(None, BOARDS, OUTPUTS)
    assert window.boards is not None and window.boards.on.isChecked() and window.boards.device is None and window.result_data() == BOARDS
    assert shaker_words(BOARDS) == "On: the ESP32 boards"
    window.boards.bass_to.setCurrentText("Right")
    window.boards.earlier.setValue(-20)
    got = window.result_data()
    assert got["output"]["esp32"] == {"theatre": "192.168.10.150", "audio": {"bass_channels": [2], "latency_offset_s": -0.02}} and "audio" not in got
    window.computer.on.setChecked(True)
    assert shaker_words(window.result_data()) == "On: the usual sound output, the ESP32 boards"
    window.boards.on.setChecked(False)
    window.computer.on.setChecked(False)
    got = window.result_data()
    patch = patch_from_dict(copy.deepcopy(got))
    assert patch.output.esp32_audio is not None and not patch.output.esp32_audio.enabled and shaker_words(got) == "Off"
    theme.dispose(window)


def test_trying_it_out(app: QApplication, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("miniaudio")
    monkeypatch.setattr(shakers, "TRY_S", 0.4)
    window = ShakersDialog(None, {**SACN, "audio": {"enabled": True}}, OUTPUTS)
    window.backend = "null"
    window.try_it()
    sound = window.sound
    assert sound is not None and window.btn_try.text() == "Stop" and "grows" in window.lbl_try.text()
    levels = []

    def rising() -> bool:
        levels.append(window._state().vibration)
        return window.sound is None

    wait(app, rising)                                         # it ends by itself
    assert max(levels) > 0.8 and levels[0] < 0.2 and not sound.running and sound.callbacks > 0 and window.btn_try.text() == "Try it"
    window.try_it()
    window.try_it()                                           # the same button stops it
    assert window.sound is None
    window.try_it()
    sound = window.sound
    window.reject()                                           # and so does closing the window
    assert sound is not None and not sound.running and window.sound is None
    theme.dispose(window)


def test_the_tone_ends_as_loud_as_the_loudest_show_and_not_louder(app: QApplication) -> None:
    """Whoever sets the amplifier with it has heard the worst: full bass and full seat vibration together."""
    window = ShakersDialog(None, {**SACN, "audio": {"enabled": True, "bass_gain_db": -12.0, "vibration_gain_db": -9.0, "bass_channels": [1]}}, OUTPUTS)
    cfg = patch_from_dict(copy.deepcopy(window.result_data())).audio
    renderer, block, blocks = BassRenderer(cfg), 480, []
    window._since = 100.0
    bass = LoudestBass(cfg.vibration_frequency_hz, window._level)
    for k in range(340):                                      # 3.4 s, a hundredth at a time
        now = 100.0 + k * block / cfg.sample_rate_hz
        blocks.append(renderer.render(block, AudioState(active=True, vibration=window._level(now), feed=bass), now))
    sound = np.concatenate(blocks)
    left, right = (np.abs(sound[:, side]) for side in (0, 1))
    second = cfg.sample_rate_hz
    assert left[: second // 2].max() < 0.12 and np.all(np.diff([left[k * second : (k + 1) * second].max() for k in range(3)]) > 0.1)
    assert left.max() == pytest.approx(10 ** (-12 / 20) + 10 ** (-9 / 20), abs=0.02) and right.max() == pytest.approx(10 ** (-9 / 20), abs=0.02)
    assert left[-second // 20 :].max() < 0.01 and np.abs(np.diff(sound[:, 0])).max() < 0.01      # silent at the end, and no thump
    theme.dispose(window)


@pytest.mark.parametrize(("text", "numbers"), [("Left and right", [1, 2]), ("Right", [2]), ("3, 4", [3, 4]), ("4 and 3", [3, 4]), ("none", [])])
def test_names_of_outputs(text: str, numbers: list[int]) -> None:
    assert channels_of(text) == numbers
