"""The platform examples: every one loads, moves inside its limits, and passes a programme made for it."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("cv2")

from fivedx_extractor.constraints import apply_constraints
from fivedx_extractor.pipeline import ExtractionSettings
from fivedx_extractor.validation import validate
from fivedx_motion.platform_config import PlatformConfigError, load_platform_config, parse_platform_config
from fivedx_motion.transport import transport_from_address
from fivedx_studio import platforms
from fivedx_studio.cli import main

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = platforms.examples()
IDS = [e.file.stem for e in EXAMPLES]


def test_there_are_many_and_of_every_kind() -> None:
    assert len(EXAMPLES) >= 45 and len(EXAMPLES) == len(list(platforms.FOLDER.glob("*.toml"))), "one of the files cannot be read"
    assert len({e.name for e in EXAMPLES}) == len(EXAMPLES) and max(len(e.name) for e in EXAMPLES) <= 34
    assert {e.group for e in EXAMPLES} == set(platforms.GROUPS)
    assert {e.board for e in EXAMPLES} == {"Arduino, USB", "ESP32, USB", "ESP32, network", "Modbus TCP", "UDP controller", "simulated"}
    assert {(e.config.actuator, e.config.control) for e in EXAMPLES} >= {
        ("electric", "position"), ("hydraulic", "position"), ("pneumatic", "position"), ("pneumatic", "onoff")}
    assert {e.config.legs for e in EXAMPLES} == {2, 3, 4, 5, 6}
    assert sum(e.group == platforms.GROUPS[0] for e in EXAMPLES) >= 12


def test_the_files_in_config_are_the_same_as_those_in_the_program() -> None:
    copies = sorted((ROOT / "config" / "platforms").glob("*.toml"))
    assert len(copies) == 7
    for copy in copies:
        assert copy.read_text(encoding="utf-8") == (platforms.FOLDER / copy.name).read_text(encoding="utf-8"), copy.name


def test_the_documents_list_every_example() -> None:
    listed = (ROOT / "docs" / "PLATFORM_PROFILES.md").read_text(encoding="utf-8")
    for e in EXAMPLES:
        assert f"| {e.name} | `{e.file.name}` | {platforms.movement_of(e.config)} | {e.board} |" in listed
    for file in ("README.md", "config/platforms/README.md"):
        assert f"{len(EXAMPLES)} " in (ROOT / file).read_text(encoding="utf-8"), f"{file}: how many examples there are"


@pytest.mark.parametrize("e", EXAMPLES, ids=IDS)
def test_an_example_says_what_it_is_and_can_be_checked(e: platforms.Example, capsys: pytest.CaptureFixture[str]) -> None:
    assert len(e.about) > 60
    named = re.findall(r"check-platform ([\w.-]+\.toml)", e.about)
    assert not named or named[0] == e.file.name
    assert main(["controller", "check-platform", str(e.file)]) == 0
    assert "configuration OK" in capsys.readouterr().out
    if e.config.driver in ("esp32", "servo_electric") and e.config.address:
        transport_from_address(e.config.address)              # nothing is opened: the address can be read


@pytest.mark.parametrize("e", EXAMPLES, ids=IDS)
def test_an_example_reaches_its_limits_and_takes_a_programme(e: platforms.Example) -> None:
    cfg = e.config
    act, geo = cfg.actuators, cfg.geometry
    zero = cfg.calibration.zero_offsets
    for i in np.flatnonzero(geo.dof_mask):                    # each direction alone, to both ends
        for limit in (cfg.limits.position_min[i], cfg.limits.position_max[i]):
            pose = np.zeros(6)
            pose[i] = limit
            lengths = geo.leg_lengths(pose + zero)
            assert np.all(lengths >= act.min_length - 1e-9) and np.all(lengths <= act.max_length + 1e-9), (i, limit)
    t = np.arange(0, 12, 0.01)
    raw = np.stack([a * np.sin(2 * np.pi * f * t + p) for a, f, p in          # what a lively video asks for
                    ((0.03, 0.31, 0.0), (0.03, 0.23, 1.0), (0.012, 0.71, 2.0), (0.06, 0.19, 0.5), (0.06, 0.27, 1.5), (0.06, 0.13, 2.5))], axis=1)
    raw *= np.sin(np.pi / 2 * np.clip(np.minimum(t, t[-1] - t) / 1.5, 0, 1))[:, None] ** 2
    motion = apply_constraints(raw, 100.0, cfg, ExtractionSettings().constraints).motion
    report = validate(motion, 100.0, cfg)
    assert report.passed, report.violations
    used = np.abs(motion).max(axis=0)
    assert np.all(used[~geo.dof_mask] == 0) and np.all(used[geo.dof_mask] > 0)


def test_the_same_platform_on_another_board() -> None:
    text = (platforms.FOLDER / "servo-6dof-micro-arduino.toml").read_text(encoding="utf-8")
    usb = platforms.with_board(text, "serial:///dev/ttyUSB3?board=arduino")
    assert 'address = "serial:///dev/ttyUSB3?board=arduino"' in usb and usb.count("\n") == text.count("\n")
    assert usb.splitlines()[0] == text.splitlines()[0]        # comments and all other values stay
    simulated = platforms.with_board(text, None)
    data = tomllib.loads(simulated)
    assert data["platform"]["driver"] == "simulation" and data["platform"]["address"] == ""
    assert parse_platform_config(data).driver == "simulation"
    with pytest.raises(PlatformConfigError):
        platforms.with_board("[other]\n", None)


def test_an_example_becomes_a_file_of_ones_own(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FIVEDX_THEATRE", str(tmp_path / "theatre"))
    file = platforms.FOLDER / "servo-6dof-micro-arduino.toml"
    copy = platforms.own_copy(file)
    assert copy == tmp_path / "platforms" / file.name and copy.read_text(encoding="utf-8") == file.read_text(encoding="utf-8")
    copy.write_text(copy.read_text(encoding="utf-8").replace("Six micro servos, Arduino", "My table"), encoding="utf-8")
    assert platforms.own_copy(file) == copy and "My table" in copy.read_text(encoding="utf-8")     # changes are kept
    assert [e.name for e in platforms.own_profiles()] == ["My table"] and platforms.own_profiles()[0].group == "My platforms"
    (tmp_path / "platforms" / "broken.toml").write_text("[platform\n", encoding="utf-8")
    assert len(platforms.own_profiles()) == 1                  # one that cannot be read does not hide the others
    assert platforms.own_copy(copy) == copy                    # a file of one's own is used where it is
    assert load_platform_config(platforms.own_copy(file, platforms.with_board(file.read_text(encoding="utf-8"), None), True)).driver == "simulation"
