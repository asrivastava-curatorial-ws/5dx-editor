"""Kinematics of a motion platform moved by linear actuators or by servo arms (rigid-body transformations).

A Stewart platform has six actuators and moves on all six axes. A motion seat may have two to six
actuators and fewer axes: three under the seat around a central guided pivot (heave, roll, pitch),
two beside a fixed pivot (roll, pitch). The same formula gives every actuator's length; the axes a
platform does not have (``dof_mask``) stay at zero. See STEWART_KINEMATICS.md.

Servo arms (``RotaryArms``): each actuator is a servo that turns a horn, and a rod of fixed length
joins the horn's tip to the platform - the usual small Stewart platform on six RC servos. The
actuator's position is then the servo's travel in radians instead of a length in metres; everything
that works with "lengths" (limits, strokes, the links to the boards) works with it unchanged.

Conventions
-----------
* Base frame: X forward, Y left, Z up (metres). Joint coordinates are measured in this frame
  (base joints) or in the platform frame (platform joints, relative to the platform origin).
* A *pose* is ``[surge, sway, heave, roll, pitch, yaw]`` = offset from the neutral pose.
  Rotation matrix ``R(roll, pitch, yaw) = Rz(yaw) @ Ry(pitch) @ Rx(roll)``.
* Rotations are about ``rotation_centre`` (platform frame), typically the passenger's head,
  so a pure rotation keeps that point fixed.

Inverse kinematics for leg i::

    R      = R0 @ R(roll, pitch, yaw)                 (R0 = neutral orientation)
    origin = n + R0 @ c + R0 @ t - R @ c              (n = neutral position, c = rotation centre, t = translation)
    leg_i  = origin + R @ p_i - b_i ;   L_i = |leg_i|

A servo arm i (horn length a, rod length s, the horn turning in the vertical plane through the base's
direction u_i = (cos beta_i, sin beta_i, 0); alpha_i = the horn's angle above the horizontal)::

    M = 2 a leg_z ;  N = 2 a (leg . u) ;  L = |leg|^2 + a^2 - s^2
    alpha = asin(L / sqrt(M^2 + N^2)) - atan2(N, M)
    travel_i = centre_i + sign_i * alpha_i            (sign -1: a mirrored servo)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

AXES = ("surge", "sway", "heave", "roll", "pitch", "yaw")


def rotation_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    return np.array(
        [
            [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
            [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
            [-sp, cp * sr, cp * cr],
        ]
    )


def rotation_matrices(rpy: np.ndarray) -> np.ndarray:
    """Vectorised rotation matrices for an (N, 3) array of roll, pitch, yaw -> (N, 3, 3)."""
    rpy = np.asarray(rpy, dtype=np.float64)
    cr, sr = np.cos(rpy[:, 0]), np.sin(rpy[:, 0])
    cp, sp = np.cos(rpy[:, 1]), np.sin(rpy[:, 1])
    cy, sy = np.cos(rpy[:, 2]), np.sin(rpy[:, 2])
    out = np.empty((rpy.shape[0], 3, 3))
    out[:, 0, 0] = cy * cp
    out[:, 0, 1] = cy * sp * sr - sy * cr
    out[:, 0, 2] = cy * sp * cr + sy * sr
    out[:, 1, 0] = sy * cp
    out[:, 1, 1] = sy * sp * sr + cy * cr
    out[:, 1, 2] = sy * sp * cr - cy * sr
    out[:, 2, 0] = -sp
    out[:, 2, 1] = cp * sr
    out[:, 2, 2] = cp * cr
    return out


def matrix_to_rpy(r: np.ndarray) -> tuple[float, float, float]:
    """Inverse of rotation_matrix (valid for |pitch| < 90 degrees)."""
    pitch = -math.asin(max(-1.0, min(1.0, float(r[2, 0]))))
    roll = math.atan2(float(r[2, 1]), float(r[2, 2]))
    yaw = math.atan2(float(r[1, 0]), float(r[0, 0]))
    return roll, pitch, yaw


MIN_LEGS, MAX_LEGS = 2, 6

# Servo arms: when the horn and the rod come into line the servo loses its grip on the platform (a
# toggle point). From this share of the way there on (5 degrees before it) ...
TOGGLE_LIMIT = math.sin(math.radians(85.0))
# ... the servo travel a pose asks for climbs this steeply (rad per unit of that share), so that a pose at
# or past a toggle point always lies outside the horn angles a servo may use - without a jump on the way.
TOGGLE_SLOPE = 1000.0


@dataclass(frozen=True)
class RotaryArms:
    """Servo arms instead of linear actuators: a horn on each servo, a rod from its tip to the platform.

    ``base_joints`` of the geometry are then the centres the horns turn about (on the servos' shafts,
    in the plane the rod joint moves in) and ``platform_joints`` the rods' upper joints.
    """

    horn_length: np.ndarray     # (n,) m: servo shaft to the rod joint on the horn
    rod_length: np.ndarray      # (n,) m: between the rod's two joints
    horn_direction: np.ndarray  # (n,) rad: where the level horn points, seen from above (0 = +X forward, +90 deg = +Y left)
    sign: np.ndarray            # (n,) +1: more servo travel raises the horn; -1: lowers it (a mirrored servo)
    centre: np.ndarray          # (n,) rad of servo travel at which the horn is level

    def __post_init__(self) -> None:
        n = np.asarray(self.horn_length).shape[0] if np.asarray(self.horn_length).ndim == 1 else -1
        for name in ("horn_length", "rod_length", "horn_direction", "sign", "centre"):
            arr = np.asarray(getattr(self, name), dtype=np.float64)
            if arr.shape != (n,) or n < 1:
                raise ValueError(f"servo arms: {name} needs one value per servo")
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"servo arms: {name} contains non-finite values")
            object.__setattr__(self, name, arr)
        if np.any(self.horn_length <= 0) or np.any(self.rod_length <= 0):
            raise ValueError("servo arms: horn_length and rod_length must be positive")
        if np.any(np.abs(np.abs(self.sign) - 1.0) > 1e-12):
            raise ValueError("servo arms: sign must be +1 or -1")


@dataclass(frozen=True)
class StewartGeometry:
    base_joints: np.ndarray  # (n, 3) base frame, n = 2..6 actuators
    platform_joints: np.ndarray  # (n, 3) platform frame
    neutral_position: np.ndarray  # (3,) platform origin in base frame at neutral
    neutral_orientation: np.ndarray = field(default_factory=lambda: np.zeros(3))  # roll, pitch, yaw
    rotation_centre: np.ndarray = field(default_factory=lambda: np.zeros(3))  # platform frame (the pivot of a seat)
    dof_mask: np.ndarray = field(default_factory=lambda: np.ones(6, dtype=bool))  # the axes the platform can move
    arms: RotaryArms | None = None  # servo arms: the actuators' positions are servo travel (rad), not lengths (m)

    def __post_init__(self) -> None:
        base = np.asarray(self.base_joints, dtype=np.float64)
        n = base.shape[0] if base.ndim == 2 else -1
        if not MIN_LEGS <= n <= MAX_LEGS:
            raise ValueError(f"base_joints must list {MIN_LEGS} to {MAX_LEGS} actuators, got shape {base.shape}")
        for name, shape in (
            ("base_joints", (n, 3)),
            ("platform_joints", (n, 3)),
            ("neutral_position", (3,)),
            ("neutral_orientation", (3,)),
            ("rotation_centre", (3,)),
        ):
            arr = np.asarray(getattr(self, name), dtype=np.float64)
            if arr.shape != shape:
                raise ValueError(f"{name} must have shape {shape}, got {arr.shape}")
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"{name} contains non-finite values")
            object.__setattr__(self, name, arr)
        mask = np.asarray(self.dof_mask, dtype=bool)
        if mask.shape != (6,) or not mask.any():
            raise ValueError("dof_mask must name at least one of the six axes")
        if int(mask.sum()) > n:
            raise ValueError(f"{n} actuators cannot move {int(mask.sum())} axes")
        object.__setattr__(self, "dof_mask", mask)
        object.__setattr__(self, "_r0", rotation_matrix(*self.neutral_orientation))
        if self.arms is not None:
            if self.arms.horn_length.shape != (n,):
                raise ValueError(f"servo arms: {n} servos are needed, got {self.arms.horn_length.shape[0]}")
            beta = self.arms.horn_direction
            object.__setattr__(self, "_u", np.stack([np.cos(beta), np.sin(beta), np.zeros(n)], axis=1))

    @property
    def r0(self) -> np.ndarray:
        return self._r0  # type: ignore[attr-defined,no-any-return]

    @property
    def rotary(self) -> bool:
        return self.arms is not None

    # ------------------------------------------------------------------ servo arms
    def _toggle_ratio(self, legs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """For leg vectors (..., n, 3): how far each arm is towards its toggle point (-1..1 reachable) and the
        angle atan2(N, M) of the formula in the module's text."""
        arms = self.arms
        assert arms is not None
        a, s = arms.horn_length, arms.rod_length
        m = 2.0 * a * legs[..., 2]
        nn = 2.0 * a * np.einsum("...ni,ni->...n", legs, self._u)  # type: ignore[attr-defined]
        big_l = np.sum(legs * legs, axis=-1) + a * a - s * s
        return big_l / np.maximum(np.hypot(m, nn), 1e-12), np.arctan2(nn, m)

    def _horn_angles(self, legs: np.ndarray, guard: bool) -> np.ndarray:
        """The horns' angles above the horizontal (rad) for leg vectors (..., n, 3).

        Past a toggle point the curve is continued in a straight line, so the result is always a
        number. With ``guard`` it climbs steeply from TOGGLE_LIMIT on: at a toggle point, and for every
        pose that cannot be reached at all, it is more than 90 degrees from level - outside what any
        servo may use."""
        ratio, shift = self._toggle_ratio(legs)
        size = np.abs(ratio)
        if guard:
            beyond = TOGGLE_SLOPE * np.minimum(np.maximum(size - TOGGLE_LIMIT, 0.0), 10.0)
        else:
            beyond = np.minimum(np.maximum(size - 1.0, 0.0), 1e3)
        return np.arcsin(np.clip(ratio, -1.0, 1.0)) + np.sign(ratio) * beyond - shift  # type: ignore[no-any-return]

    def _positions(self, legs: np.ndarray, guard: bool = True) -> np.ndarray:
        """The actuators' positions for leg vectors (..., n, 3): lengths (m), or servo travel (rad)."""
        if self.arms is None:
            return np.linalg.norm(legs, axis=-1)  # type: ignore[no-any-return]
        return self.arms.centre + self.arms.sign * self._horn_angles(legs, guard)  # type: ignore[no-any-return]

    def horn_angles(self, pose: np.ndarray) -> np.ndarray:
        """Servo arms: each horn's angle above the horizontal (rad) for a pose (a number even when unreachable)."""
        if self.arms is None:
            raise ValueError("this platform has linear actuators, no servo arms")
        return self._horn_angles(self.leg_vectors(pose), guard=False)

    def horn_tips(self, pose: np.ndarray) -> np.ndarray:
        """Servo arms: where the rods' lower joints are (base frame, (n, 3)) for a pose."""
        alpha = self.horn_angles(pose)
        arms = self.arms
        assert arms is not None
        up = np.zeros((self.legs, 3))
        up[:, 2] = 1.0
        return (self.base_joints + arms.horn_length[:, None]  # type: ignore[no-any-return]
                * (np.cos(alpha)[:, None] * self._u + np.sin(alpha)[:, None] * up))  # type: ignore[attr-defined]

    def toggle_margin(self, pose: np.ndarray) -> float:
        """Servo arms: 1 = the horns are far from their toggle points, 0 = one is at it (linear actuators: 1)."""
        if self.arms is None:
            return 1.0
        ratio, _shift = self._toggle_ratio(self.leg_vectors(pose))
        return float(max(0.0, 1.0 - float(np.max(np.abs(ratio)))))

    @property
    def legs(self) -> int:
        return int(self.base_joints.shape[0])

    @property
    def dof(self) -> tuple[str, ...]:
        return tuple(a for a, on in zip(AXES, self.dof_mask, strict=True) if on)

    def transform(self, pose: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Platform origin (base frame) and rotation matrix for a pose."""
        pose = np.asarray(pose, dtype=np.float64)
        r = self.r0 @ rotation_matrix(pose[3], pose[4], pose[5])
        c = self.rotation_centre
        origin = self.neutral_position + self.r0 @ c + self.r0 @ pose[:3] - r @ c
        return origin, r

    def joint_positions(self, pose: np.ndarray) -> np.ndarray:
        origin, r = self.transform(pose)
        return origin + self.platform_joints @ r.T

    def leg_vectors(self, pose: np.ndarray) -> np.ndarray:
        return self.joint_positions(pose) - self.base_joints

    def leg_lengths(self, pose: np.ndarray) -> np.ndarray:
        """Inverse kinematics: the actuators' positions for a pose - pin-to-pin lengths (m); with servo
        arms each servo's travel (rad), outside every servo's limits where the pose cannot be reached."""
        return self._positions(self.leg_vectors(pose))

    def leg_lengths_many(self, poses: np.ndarray) -> np.ndarray:
        """Vectorised inverse kinematics for an (N, 6) pose array -> (N, n) lengths."""
        poses = np.atleast_2d(np.asarray(poses, dtype=np.float64))
        rm = np.einsum("ij,njk->nik", self.r0, rotation_matrices(poses[:, 3:]))
        c = self.rotation_centre
        origin = self.neutral_position + self.r0 @ c + poses[:, :3] @ self.r0.T - np.einsum("nij,j->ni", rm, c)
        joints = origin[:, None, :] + np.einsum("nij,kj->nki", rm, self.platform_joints)
        return self._positions(joints - self.base_joints[None, :, :])

    def neutral_lengths(self) -> np.ndarray:
        return self.leg_lengths(np.zeros(6))

    def jacobian(self, pose: np.ndarray, h: float = 1e-6) -> np.ndarray:
        """d(lengths)/d(pose), central differences (n x 6)."""
        pose = np.asarray(pose, dtype=np.float64)
        jac = np.empty((self.legs, 6))
        for k in range(6):
            dp = np.zeros(6)
            dp[k] = h
            ahead = self._positions(self.leg_vectors(pose + dp), guard=False)
            jac[:, k] = (ahead - self._positions(self.leg_vectors(pose - dp), guard=False)) / (2 * h)
        return jac

    def forward(
        self, lengths: np.ndarray, guess: np.ndarray | None = None, tol: float = 1e-10, max_iter: int = 60
    ) -> np.ndarray:
        """Forward kinematics: the pose (on the platform's own axes) whose actuator lengths are ``lengths``.

        Gauss-Newton on the axes of ``dof_mask``; the others stay zero. With as many actuators as axes
        the lengths are met exactly; with more (a seat on four cylinders) the pose that fits best is
        returned if no actuator is more than a millimetre off.
        """
        target = np.asarray(lengths, dtype=np.float64)
        if target.shape != (self.legs,):
            raise ValueError(f"{self.legs} actuator lengths are needed, got {target.shape}")
        free = np.flatnonzero(self.dof_mask)
        x = np.zeros(6) if guess is None else np.asarray(guess, dtype=np.float64).copy()
        x[~self.dof_mask] = 0.0
        for _ in range(max_iter):
            residual = self.leg_lengths(x) - target
            worst = float(np.max(np.abs(residual)))
            if worst < tol:
                return x
            step, *_ = np.linalg.lstsq(self.jacobian(x)[:, free], residual, rcond=None)
            x[free] -= step
            if not np.all(np.isfinite(x)):
                break
            if float(np.max(np.abs(step))) < 1e-13:          # least-squares optimum (more actuators than axes)
                if float(np.max(np.abs(self.leg_lengths(x) - target))) < 1e-3:
                    return x
                break
        raise ValueError("forward kinematics did not converge (lengths outside the reachable workspace?)")

    def dof_problem(self) -> str:
        """Why the actuators cannot move the platform on all of its axes at neutral, or ""."""
        free = np.flatnonzero(self.dof_mask)
        jac = self.jacobian(np.zeros(6))[:, free]
        _u, s, vt = np.linalg.svd(jac, full_matrices=False)
        if s.size and s[-1] > 1e-4 and s[-1] / s[0] > 1e-3:
            return ""
        weakest = vt[-1]
        axis = AXES[int(free[int(np.argmax(np.abs(weakest)))])]
        return (f"the actuators cannot move the platform on '{axis}' (the joints are placed so that this axis changes no "
                "actuator's length): check base_joints, platform_joints and rotation_centre, or leave the axis out of dof")


def seat_geometry(
    legs: int,
    radius: float,
    neutral_leg_length: float,
    pivot_height: float = 0.0,
    base_z: float = 0.0,
) -> StewartGeometry:
    """A motion seat on 2 or 3 upright actuators around a central pivot (the usual seat layouts).

    3 actuators: one at the front, two at the rear corners (0, 120, 240 deg); the pivot can rise and
    fall: heave, roll, pitch. 2 actuators: at the rear corners (150 and 210 deg) behind a fixed pivot:
    roll and pitch. ``pivot_height`` is the pivot's height above the platform's joint plane.
    """
    angles: tuple[float, ...]
    dof: tuple[str, ...]
    if legs == 3:
        angles, dof = (0.0, 120.0, 240.0), ("heave", "roll", "pitch")
    elif legs == 2:
        angles, dof = (150.0, 210.0), ("roll", "pitch")
    else:
        raise ValueError("a seat layout has 2 or 3 actuators (use symmetric_hexapod for six)")
    pts = np.array([(radius * math.cos(math.radians(a)), radius * math.sin(math.radians(a)), 0.0) for a in angles])
    base = pts + np.array([0.0, 0.0, base_z])
    return StewartGeometry(
        base_joints=base,
        platform_joints=pts,
        neutral_position=np.array([0.0, 0.0, base_z + neutral_leg_length]),
        rotation_centre=np.array([0.0, 0.0, pivot_height]),
        dof_mask=np.array([a in dof for a in AXES]),
    )


def symmetric_hexapod(
    base_radius: float,
    platform_radius: float,
    base_pair_angle_deg: float,
    platform_pair_angle_deg: float,
    neutral_leg_length: float,
    base_z: float = 0.0,
    rotation_centre: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> StewartGeometry:
    """Classic 6-6 hexapod: three base joint pairs at 0/120/240 deg, platform pairs at 60/180/300 deg.

    Each leg connects a base pair to the adjacent platform pair (the familiar zig-zag truss).
    The neutral height is chosen so every leg has ``neutral_leg_length`` at the neutral pose.
    """
    hb = math.radians(base_pair_angle_deg) / 2
    hp = math.radians(platform_pair_angle_deg) / 2
    base, plat = [], []
    for k in range(3):
        c = math.radians(120 * k)
        pairs = ((c + hb, c + math.radians(60) - hp), (c + math.radians(120) - hb, c + math.radians(60) + hp))
        for ab, ap in pairs:
            base.append((base_radius * math.cos(ab), base_radius * math.sin(ab), base_z))
            plat.append((platform_radius * math.cos(ap), platform_radius * math.sin(ap), 0.0))
    b = np.array(base)
    p = np.array(plat)
    d_xy = float(np.linalg.norm(p[0, :2] - b[0, :2]))
    if neutral_leg_length <= d_xy:
        raise ValueError("neutral leg length too short for the chosen radii")
    height = base_z + math.sqrt(neutral_leg_length**2 - d_xy**2)
    return StewartGeometry(
        base_joints=b,
        platform_joints=p,
        neutral_position=np.array([0.0, 0.0, height]),
        rotation_centre=np.array(rotation_centre, dtype=np.float64),
    )


def rotary_hexapod(
    base_radius: float,
    platform_radius: float,
    base_pair_angle_deg: float,
    platform_pair_angle_deg: float,
    horn_length: float,
    rod_length: float,
    servo_travel_deg: float = 180.0,
    base_z: float = 0.0,
    rotation_centre: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> StewartGeometry:
    """A Stewart platform on six servos: the joints of ``symmetric_hexapod``, a horn on each servo.

    ``base_radius`` is where the servo shafts are. Each horn lies along the base circle (a tangent)
    and points towards its own platform joint, so the two servos of a base pair are mirror images:
    servos 1, 3, 5 raise their horn with more travel, servos 2, 4, 6 with less (swap one in the
    profile if it is built the other way). Level horns are the neutral pose.
    """
    hb = math.radians(base_pair_angle_deg) / 2
    hp = math.radians(platform_pair_angle_deg) / 2
    base, plat, direction, sign = [], [], [], []
    for k in range(3):
        c = math.radians(120 * k)
        pairs = ((c + hb, c + math.radians(60) - hp, 1.0), (c + math.radians(120) - hb, c + math.radians(60) + hp, -1.0))
        for ab, ap, turn in pairs:
            base.append((base_radius * math.cos(ab), base_radius * math.sin(ab), base_z))
            plat.append((platform_radius * math.cos(ap), platform_radius * math.sin(ap), 0.0))
            direction.append(ab + turn * math.pi / 2)        # along the circle, towards the leg's platform joint
            sign.append(turn)
    b = np.array(base)
    p = np.array(plat)
    beta = np.array(direction)
    tips = b[:, :2] + horn_length * np.stack([np.cos(beta), np.sin(beta)], axis=1)
    d_xy = float(np.linalg.norm(p[0, :2] - tips[0]))
    if rod_length <= d_xy:
        raise ValueError("the rods are too short for the chosen radii and horn length")
    n = len(base)
    return StewartGeometry(
        base_joints=b,
        platform_joints=p,
        neutral_position=np.array([0.0, 0.0, base_z + math.sqrt(rod_length**2 - d_xy**2)]),
        rotation_centre=np.array(rotation_centre, dtype=np.float64),
        arms=RotaryArms(
            horn_length=np.full(n, horn_length),
            rod_length=np.full(n, rod_length),
            horn_direction=beta,
            sign=np.array(sign),
            centre=np.full(n, math.radians(servo_travel_deg) / 2),
        ),
    )
