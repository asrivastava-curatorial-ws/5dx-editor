"""Servo arms: a Stewart platform on six RC servos with horns and rods ([actuators] type = "rotary")."""

from __future__ import annotations

import math
import tomllib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from controller_helpers import EXAMPLE, ROOT, FakeClock, make_runtime, run_for, write_motion
from fivedx_motion.cli import main, nudge_plan
from fivedx_motion.drivers import Esp32Driver, SimulationDriver
from fivedx_motion.esp32_protocol import Capabilities
from fivedx_motion.kinematics import TOGGLE_LIMIT, rotary_hexapod
from fivedx_motion.platform_config import PlatformConfigError, load_platform_config, parse_platform_config
from fivedx_motion.runtime import Phase
from fivedx_motion.transport import LoopbackTransport

ROTARY = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"
HORN, ROD = 0.024, 0.125


def _geometry():
    return rotary_hexapod(0.075, 0.060, 35.0, 20.0, HORN, ROD, rotation_centre=(0.0, 0.0, 0.02))


def _data() -> dict:
    return tomllib.loads(ROTARY.read_text(encoding="utf-8"))


def test_level_horns_are_the_neutral_pose_and_the_rods_keep_their_length() -> None:
    geo = _geometry()
    assert geo.rotary and geo.legs == 6
    assert np.allclose(geo.horn_angles(np.zeros(6)), 0.0, atol=1e-9)
    assert np.allclose(geo.neutral_lengths(), math.pi / 2)                 # the middle of 180 degrees of travel
    rng = np.random.default_rng(7)
    checked = 0
    for _ in range(500):
        pose = rng.uniform([-0.012] * 3 + [-0.14] * 3, [0.012] * 3 + [0.14] * 3)
        if geo.toggle_margin(pose) < 1.0 - TOGGLE_LIMIT:
            continue
        rods = np.linalg.norm(geo.joint_positions(pose) - geo.horn_tips(pose), axis=1)
        assert np.allclose(rods, ROD, atol=1e-12)
        horns = np.linalg.norm(geo.horn_tips(pose) - geo.base_joints, axis=1)
        assert np.allclose(horns, HORN, atol=1e-12)
        checked += 1
    assert checked > 400


def test_heave_raises_every_horn_and_mirrored_servos_turn_the_other_way() -> None:
    geo = _geometry()
    up = np.array([0.0, 0.0, 0.008, 0.0, 0.0, 0.0])
    assert np.all(geo.horn_angles(up) > 0.2) and np.all(geo.horn_angles(-up) < -0.2)
    travel = geo.leg_lengths(up) - math.pi / 2
    assert np.all(travel[0::2] > 0) and np.all(travel[1::2] < 0)          # servos 2, 4, 6 are mirror images
    assert np.allclose(np.abs(travel), geo.horn_angles(up))
    both = geo.leg_lengths_many(np.stack([up, -up]))
    assert np.allclose(both[0], geo.leg_lengths(up)) and np.allclose(both[1], geo.leg_lengths(-up))


def test_a_pose_out_of_reach_lies_outside_every_servo_limit() -> None:
    geo = _geometry()
    far = geo.leg_lengths(np.array([0.0, 0.0, 0.06, 0.0, 0.0, 0.0]))      # 60 mm up: the rods are too short
    assert np.all(np.isfinite(far)) and np.all(np.abs(far - math.pi / 2) > 2 * math.pi)
    assert geo.toggle_margin(np.array([0.0, 0.0, 0.06, 0.0, 0.0, 0.0])) == 0.0
    heights = np.linspace(0.0, 0.03, 301)                                   # up through the toggle point (about 22 mm)
    poses = np.zeros((301, 6))
    poses[:, 2] = heights
    horn = geo.leg_lengths_many(poses)[:, 0] - math.pi / 2
    assert np.all(np.diff(horn) > 0)                                        # no jump back on the way: it only climbs
    at_toggle = int(np.argmax([geo.toggle_margin(p) == 0.0 for p in poses]))
    assert 0.018 < heights[at_toggle] < 0.026 and np.all(horn[at_toggle:] > math.pi / 2)
    assert np.all(np.abs(np.diff(horn[:at_toggle - 12])) < math.radians(4))   # ... smoothly while well inside
    assert 0.5 < geo.toggle_margin(np.zeros(6)) <= 1.0                     # level horns: far from the toggle point
    jac = geo.jacobian(np.array([0.0, 0.0, 0.0215, 0.0, 0.0, 0.0]))       # just below the toggle point: still smooth
    assert np.all(np.isfinite(jac)) and float(np.max(np.abs(jac))) < 1e4


def test_forward_kinematics_finds_the_pose_again() -> None:
    geo = _geometry()
    pose = np.array([0.004, -0.003, 0.005, 0.05, -0.04, 0.06])
    assert np.allclose(geo.forward(geo.leg_lengths(pose)), pose, atol=1e-9)
    assert geo.dof_problem() == ""


def test_profile_is_read_in_degrees_and_kept_as_servo_travel() -> None:
    cfg = load_platform_config(ROTARY)
    act = cfg.actuators
    assert act.rotary and act.kind == "rotary" and act.unit[0] == "deg"
    assert np.allclose(act.min_length, 0.0) and np.allclose(act.stroke, math.pi)
    assert np.allclose(act.lower, math.radians(45)) and np.allclose(act.upper, math.radians(135))
    assert act.max_velocity == pytest.approx(math.radians(300)) and act.soft_margin == pytest.approx(math.radians(2))
    assert np.allclose(cfg.geometry.arms.sign, [1, -1, 1, -1, 1, -1])
    assert cfg.to_summary()["actuator_kind"] == "rotary"
    assert load_platform_config(EXAMPLE).actuators.kind == "linear" and not load_platform_config(EXAMPLE).geometry.rotary

    data = _data()
    data["actuators"].update(min_angle_deg=-30, max_angle_deg=50, trim_deg=[3, 3, 0, 0, 0, 0])
    trimmed = parse_platform_config(data)
    assert trimmed.actuators.lower[0] == pytest.approx(math.radians(90 - 30))        # servo 1: more travel = horn up
    assert trimmed.actuators.upper[0] == pytest.approx(math.radians(90 + 50))
    assert trimmed.actuators.lower[1] == pytest.approx(math.radians(90 - 50))        # servo 2 is mirrored
    assert trimmed.actuators.upper[1] == pytest.approx(math.radians(90 + 30))
    assert np.allclose(trimmed.calibration.actuator_offsets[:2], [math.radians(3), -math.radians(3)])


@pytest.mark.parametrize(("change", "message"), [
    (lambda d: d["actuators"].pop("rod_length"), "needs rod_length"),
    (lambda d: d["actuators"].update(min_length=0.1), "min_length: for linear actuators"),
    (lambda d: d["actuators"].update(reversed=[True, False]), "actuators.reversed must list 6 values"),
    (lambda d: d["actuators"].update(max_angle_deg=95), "between -90 and 90 degrees"),
    (lambda d: d["actuators"].update(servo_travel_deg=60), "needs more than servo_travel_deg gives"),
    (lambda d: d["actuators"].update(min_angle_deg=10, max_angle_deg=12), "more than 2 x soft_margin_deg"),
    (lambda d: d["calibration"].update(actuator_offsets=[0.0] * 6), "trim_deg"),
    (lambda d: d["actuators"].update(rod_length=0.02), "horn angles"),
    (lambda d: d["limits"]["position"].update(heave=[-0.03, 0.03]), "horn angles the servos may use"),
    (lambda d: (d["platform"].update(control="onoff", actuator="pneumatic")), "cannot be control"),
])
def test_profile_mistakes_are_named(change, message: str) -> None:
    data = _data()
    change(data)
    with pytest.raises(PlatformConfigError, match=message):
        parse_platform_config(data)


def test_linear_profile_with_a_servo_key_is_refused() -> None:
    data = tomllib.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["actuators"]["horn_length"] = 0.03
    with pytest.raises(PlatformConfigError, match='belong to servo arms: add type = "rotary"'):
        parse_platform_config(data)


def test_a_show_runs_on_the_simulated_servos(tmp_path: Path) -> None:
    cfg = load_platform_config(ROTARY)
    clock = FakeClock()
    rt = make_runtime(cfg, tmp_path, clock)
    sha = write_motion(rt.cache.path("x"), programme_id=1, duration=6.0)   # far more than the model can do: it is limited
    rt.cache.path("x").rename(rt.cache.path(sha))
    run_for(rt, clock, 0.2)
    assert rt.pipeline.initialised and rt.phase == Phase.IDLE
    assert np.allclose(rt.pipeline.pose, 0.0, atol=1e-6)                   # parked at the middle of the travel: horns level
    rt.register_programme(1, sha, 6.0)
    rt.cmd_play(1, 2, rt.clock.master_time(clock()) + 1.0, 6.0, False)
    act = cfg.actuators
    seen = []
    peak = 0.0
    for _ in range(700):
        clock.advance(0.01)
        rt.tick(clock())
        seen.append(rt.pipeline.strokes.copy())
        peak = max(peak, rt.pipeline.stroke_utilisation())
    strokes = np.array(seen)
    assert np.all(strokes >= act.usable_min() - 1e-9) and np.all(strokes <= act.usable_max() + 1e-9)
    assert float(np.ptp(strokes, axis=0).min()) > math.radians(10)         # every servo really moved
    status = rt.status()
    assert status["link"]["connected"] and not status["link"]["faults"]
    assert 0.3 < peak <= 1.0 and status["stroke_utilisation"] < 0.05       # of the horns' range; level again at the end
    device = rt.driver.device                                               # type: ignore[attr-defined]
    assert device.guard.cfg.rotary and device.guard.cfg.stroke_um[0] == int(math.pi * 1e6)
    assert np.allclose(device.guard.output / 1e6, strokes[-1], atol=0.05)   # the board follows, in micro-radians


def test_board_and_profile_must_agree_about_servo_arms() -> None:
    rotary = load_platform_config(ROTARY)
    linear = replace(load_platform_config(EXAMPLE), driver="simulation")
    for cfg, board_cfg, text in ((rotary, linear, "not a servo build"), (linear, rotary, "is a servo build")):
        clock = FakeClock()
        board = SimulationDriver(replace(board_cfg, driver="simulation"), clock=clock).device
        board.guard.cfg.axes = 6
        driver = Esp32Driver(LoopbackTransport(board, clock), board.guard.cfg.platform_id, cfg.actuators.stroke, 250, clock,
                             rotary=cfg.actuators.rotary)
        driver.open()
        from fivedx_motion.drivers import ActuatorCommand, park_strokes
        from fivedx_motion.esp32_protocol import CommandState

        for _ in range(5):
            clock.advance(0.01)
            driver.send(ActuatorCommand(CommandState.IDLE, park_strokes(cfg), clock()))
            link = driver.poll(clock())
        assert any(text in f for f in link.faults), link.faults


def test_capabilities_word_carries_the_servo_flag() -> None:
    word = Capabilities(6, False, "position", False, True).encode()
    assert word == 0x106 and Capabilities.decode(word).rotary and Capabilities.decode(word).actuators == 6
    assert not Capabilities.decode(0x96).rotary and Capabilities.decode(0x96).supply_input


def test_cli_geometry_check_and_ik(tmp_path: Path, capsys) -> None:
    args = ["geometry", "--rotary", "--base-radius", "0.075", "--platform-radius", "0.060", "--base-pair-angle", "35",
            "--platform-pair-angle", "20", "--horn-length", "0.024", "--rod-length", "0.125", "--rotation-centre", "0,0,0.02"]
    assert main(args) == 0
    made = tomllib.loads(capsys.readouterr().out)
    example = _data()
    assert np.allclose(made["geometry"]["base_joints"], example["geometry"]["base_joints"], atol=1e-5)
    assert made["actuators"]["type"] == "rotary" and made["actuators"]["reversed"] == [False, True] * 3
    assert np.allclose(made["actuators"]["horn_direction_deg"], example["actuators"]["horn_direction_deg"])
    profile = tmp_path / "mine.toml"
    data = {**example, "geometry": made["geometry"], "actuators": made["actuators"]}
    assert parse_platform_config(data).actuators.rotary                    # what the generator prints is a whole profile part
    assert main(["geometry", "--rotary", "--base-radius", "0.075"]) == 1   # horn and rod are needed
    assert "--horn-length" in capsys.readouterr().err
    assert main(["geometry", "--base-radius", "0.7", "--platform-radius", "0.5"]) == 1
    assert "--neutral-length" in capsys.readouterr().err
    assert main(["check-platform", str(ROTARY)]) == 0
    out = capsys.readouterr().out
    assert "6 servo arms (horn 24 mm, rod 125 mm)" in out and "mirrored servos: 2, 4, 6" in out
    assert "servo-limited" in out and "deg/s" in out and "configuration OK" in out
    assert main(["ik", "--platform", str(ROTARY), "--pose", "0,0,0.008,0.05,0,0"]) == 0
    out = capsys.readouterr().out
    assert "horn angles (deg)" in out and "within the horns' range" in out
    assert main(["ik", "--platform", str(ROTARY), "--pose", "0,0,0.05,0,0,0"]) == 1
    assert "OUTSIDE the horn angles" in capsys.readouterr().out
    assert not profile.exists()


def test_cli_motion_and_play_local_with_servos(tmp_path: Path, capsys) -> None:
    path = tmp_path / "demo.motion"
    write_motion(path, duration=4.0)
    assert main(["motion-info", str(path), "--platform", str(ROTARY)]) == 1      # made for a large platform
    assert "outside the horns' range" in capsys.readouterr().out
    assert main(["play-local", str(path), "--platform", str(ROTARY)]) == 0
    out = capsys.readouterr().out
    assert "simulated ESP32: received" in out and "lost 0" in out and "Fault.NONE" in out


def test_nudge_moves_one_actuator_and_stays_inside_its_range() -> None:
    cfg = load_platform_config(ROTARY)
    start = np.full(6, math.pi / 2)
    target, text = nudge_plan(cfg, 1, 10.0, start)
    assert target[0] == pytest.approx(math.radians(100)) and np.allclose(target[1:], start[1:])
    assert text == "servo 1: horn up 10.0 deg"
    target, text = nudge_plan(cfg, 2, 10.0, start)                         # mirrored: the horn goes up with LESS travel
    assert target[1] == pytest.approx(math.radians(80)) and "horn up 10.0 deg" in text
    target, text = nudge_plan(cfg, 3, -80.0, start)                        # more than it may: stops 2 deg before -45
    assert target[2] == pytest.approx(math.radians(90 - 43)) and "horn down 43.0 deg" in text and "asked -80" in text
    with pytest.raises(ValueError, match="1 to 6"):
        nudge_plan(cfg, 7, 5.0, start)
    linear = load_platform_config(EXAMPLE)
    target, text = nudge_plan(linear, 4, 5.0, np.full(6, 0.15))
    assert target[3] == pytest.approx(0.155) and text == "actuator 4: out 5.0 mm"


def test_cli_nudge_on_a_simulated_platform(tmp_path: Path, capsys) -> None:
    data = _data()
    data["platform"].update(driver="simulation", address="")
    profile = tmp_path / "sim-servos.toml"
    lines = ROTARY.read_text(encoding="utf-8").replace('driver = "esp32"', 'driver = "simulation"')
    profile.write_text(lines, encoding="utf-8")
    assert parse_platform_config(data).driver == "simulation"
    assert main(["nudge", "--platform", str(profile), "--actuator", "2", "--by", "8", "--hold", "0.05"]) == 0
    out = capsys.readouterr().out
    assert "servo 2: horn up 8.0 deg" in out and "back where it was" in out
    assert main(["nudge", "--platform", str(profile), "--actuator", "9", "--by", "8"]) == 1
