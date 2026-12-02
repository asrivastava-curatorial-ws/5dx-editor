"""Content storage (content-addressed by SHA-256) and programme validation."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import shutil
import struct
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import motionfile
from .config import ContentSection
from .db import Programme
from .media_probe import ProbeError, VideoInfo, container_for, probe_video
from .protocol import MotionAsset, ProgrammeAsset, Projection, StereoMode, VideoAsset

log = logging.getLogger(__name__)
CHUNK = 1024 * 1024


class UploadError(ValueError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class StagedUpload:
    path: Path
    sha256: str
    size: int


class ContentStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.videos = root / "videos"
        self.motions = root / "motions"
        self.tmp = root / "tmp"
        for d in (self.videos, self.motions, self.tmp):
            d.mkdir(parents=True, exist_ok=True)
        for stale in self.tmp.glob("*.part"):
            stale.unlink(missing_ok=True)

    def video_path(self, sha256: str, container: str) -> Path:
        return self.videos / f"{sha256}.{container}"

    def motion_path(self, sha256: str) -> Path:
        return self.motions / f"{sha256}.motion"

    def find_video(self, sha256: str) -> Path | None:
        for candidate in self.videos.glob(f"{sha256}.*"):
            return candidate
        return None

    async def receive(self, chunks: AsyncIterator[bytes], max_bytes: int) -> StagedUpload:
        tmp = self.tmp / f"{uuid.uuid4().hex}.part"
        h = hashlib.sha256()
        size = 0
        try:
            with tmp.open("wb") as fh:
                async for chunk in chunks:
                    if not chunk:
                        continue
                    size += len(chunk)
                    if size > max_bytes:
                        raise UploadError(f"upload exceeds limit of {max_bytes // (1024 * 1024)} MB")
                    h.update(chunk)
                    fh.write(chunk)
                fh.flush()
                os.fsync(fh.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        if size == 0:
            tmp.unlink(missing_ok=True)
            raise UploadError("empty upload")
        return StagedUpload(tmp, h.hexdigest(), size)

    def commit(self, staged: StagedUpload, target: Path) -> Path:
        if target.exists():
            staged.path.unlink(missing_ok=True)
        else:
            os.replace(staged.path, target)
        return target

    def discard(self, staged: StagedUpload) -> None:
        staged.path.unlink(missing_ok=True)

    def garbage_collect(self, referenced: set[str]) -> int:
        removed = 0
        for folder in (self.videos, self.motions):
            for f in folder.iterdir():
                if f.is_file() and f.name.split(".")[0] not in referenced:
                    f.unlink(missing_ok=True)
                    removed += 1
        return removed

    def usage_bytes(self) -> int:
        return sum(f.stat().st_size for d in (self.videos, self.motions) for f in d.iterdir() if f.is_file())

    def free_bytes(self) -> int:
        return shutil.disk_usage(self.root).free


def probe_staged_video(staged: StagedUpload, filename: str) -> VideoInfo:
    try:
        return probe_video(staged.path, filename)
    except (ProbeError, OSError, struct.error, IndexError) as exc:
        raise UploadError(f"cannot read video metadata: {exc}") from exc


def inspect_staged_motion(staged: StagedUpload) -> motionfile.MotionFile:
    try:
        return motionfile.read_motion(staged.path, verify=True)
    except motionfile.MotionFormatError as exc:
        raise UploadError(f"invalid .motion file: {exc}") from exc


# -------------------------------------------------------------- validation
def expected_aspect(projection: str, stereo: str) -> float | None:
    """Nominal width/height of the full frame for each format (None = any)."""
    if projection == Projection.FLAT:
        return None
    base = 2.0 if projection == Projection.DEG360 else 1.0  # per-eye equirect aspect
    if stereo == StereoMode.SBS:
        return base * 2.0
    if stereo == StereoMode.OU:
        return base / 2.0
    return base


def validate_programme(prog: Programme, store: ContentStore, cfg: ContentSection) -> tuple[bool, list[dict[str, Any]]]:
    checks: list[dict[str, Any]] = []

    def add(name: str, status: str, detail: str = "") -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    # --- video
    video_file = store.find_video(prog.video_sha256) if prog.video_sha256 else None
    if not prog.video_sha256:
        add("video_exists", "fail", "no video uploaded")
    elif video_file is None:
        add("video_exists", "fail", f"video file {prog.video_sha256[:12]}… missing from content store")
    else:
        add("video_exists", "pass", f"{prog.video_filename} ({prog.video_size} bytes, version {prog.video_version})")
        actual = sha256_file(video_file)
        if actual == prog.video_sha256:
            add("video_checksum", "pass", f"SHA-256 {actual[:16]}…")
        else:
            add("video_checksum", "fail", f"SHA-256 mismatch: stored {prog.video_sha256[:12]}…, file {actual[:12]}…")
        try:
            info = probe_video(video_file, prog.video_filename)
            if abs(info.duration_s - prog.video_duration_s) > 0.01:
                add(
                    "duration",
                    "fail",
                    f"probed {info.duration_s:.3f}s differs from recorded {prog.video_duration_s:.3f}s",
                )
            elif info.duration_s <= 0.5:
                add("duration", "fail", f"duration {info.duration_s:.3f}s is too short")
            else:
                add(
                    "duration", "pass", f"{info.duration_s:.3f} s @ {info.frame_rate:g} fps, {info.width}x{info.height}"
                )
        except (ProbeError, OSError) as exc:
            add("duration", "fail", f"cannot probe video: {exc}")

    # --- projection / stereo metadata
    try:
        projection = Projection(prog.projection)
        add("projection_metadata", "pass", f"projection {projection.value}")
    except ValueError:
        add("projection_metadata", "fail", f"invalid projection {prog.projection!r}")
        projection = None
    try:
        stereo = StereoMode(prog.stereo)
        add("stereo_metadata", "pass", f"stereo {stereo.value}")
    except ValueError:
        add("stereo_metadata", "fail", f"invalid stereo mode {prog.stereo!r}")
        stereo = None
    if prog.video_sha256 and projection is not None and stereo is not None:
        allowed = cfg.mono_containers if stereo == StereoMode.MONO else cfg.stereo_containers
        if prog.video_container not in allowed:
            add(
                "player_support",
                "fail",
                f"5Dx Player on a headset cannot play .{prog.video_container} as {projection.value}/{stereo.value}; "
                f"use one of: {', '.join('.' + c for c in allowed)} (see VIDEO_FORMATS.md)",
            )
        else:
            add("player_support", "pass", f".{prog.video_container} supported for {projection.value}/{stereo.value}")
        aspect = expected_aspect(projection, stereo)
        if aspect and prog.video_width and prog.video_height:
            actual_aspect = prog.video_width / prog.video_height
            if abs(actual_aspect - aspect) / aspect > 0.15:
                add(
                    "frame_layout",
                    "warn",
                    f"frame {prog.video_width}x{prog.video_height} (aspect {actual_aspect:.2f}) is unusual for "
                    f"{projection.value}/{stereo.value} (expected about {aspect:.2f})",
                )
            else:
                add("frame_layout", "pass", f"aspect {actual_aspect:.2f} matches {projection.value}/{stereo.value}")

    # --- motion
    if not prog.motion_sha256:
        add("motion_exists", "fail" if cfg.require_motion else "warn", "no .motion file uploaded")
    else:
        mpath = store.motion_path(prog.motion_sha256)
        if not mpath.exists():
            add("motion_exists", "fail", f"motion file {prog.motion_sha256[:12]}… missing from content store")
        else:
            add(
                "motion_exists",
                "pass",
                f"{prog.motion_filename} ({prog.motion_size} bytes, version {prog.motion_version})",
            )
            actual = sha256_file(mpath)
            if actual == prog.motion_sha256:
                add("motion_checksum", "pass", f"SHA-256 {actual[:16]}…")
            else:
                add("motion_checksum", "fail", "SHA-256 mismatch (file changed or corrupted)")
            try:
                mf = motionfile.read_motion(mpath, verify=True)
                add(
                    "motion_format",
                    "pass",
                    f"format {mf.header['format_version']}, {mf.sample_count} samples @ {mf.sample_rate_hz:g} Hz",
                )
                _motion_checks(prog, mf, cfg, add)
            except motionfile.MotionFormatError as exc:
                add("motion_format", "fail", str(exc))
    ok = not any(c["status"] == "fail" for c in checks)
    return ok, checks


def _motion_checks(prog: Programme, mf: motionfile.MotionFile, cfg: ContentSection, add: Any) -> None:
    if prog.video_sha256:
        if mf.video_sha256 == prog.video_sha256:
            add("motion_video_match", "pass", "motion was generated from this exact video version")
        else:
            add(
                "motion_video_match",
                "fail",
                f"motion was generated from a different video version (motion references "
                f"{mf.video_sha256[:12] or 'none'}…, programme video v{prog.video_version} is "
                f"{prog.video_sha256[:12]}…). Re-run the Motion Extractor on the current video.",
            )
    if mf.programme_id == prog.id:
        add("motion_programme_id", "pass", f"programme id {mf.programme_id}")
    else:
        add("motion_programme_id", "fail", f"motion file is for programme {mf.programme_id}, not {prog.id}")
    if prog.video_duration_s > 0:
        diff = abs(mf.duration_s - prog.video_duration_s)
        status = "pass" if diff <= cfg.duration_tolerance_s else "fail"
        add(
            "motion_duration",
            status,
            f"motion {mf.duration_s:.3f}s vs video {prog.video_duration_s:.3f}s (Δ {diff:.3f}s, "
            f"tolerance {cfg.duration_tolerance_s}s)",
        )
    problems = motionfile.sample_problems(
        mf.samples, mf.sample_rate_hz, cfg.motion_max_translation_m, cfg.motion_max_rotation_rad
    )
    expected_n = motionfile.expected_sample_count(mf.duration_s, mf.sample_rate_hz)
    if abs(expected_n - mf.sample_count) > 1:
        problems.append(f"sample count {mf.sample_count} inconsistent with duration (expected {expected_n})")
    if problems:
        add("motion_validity", "fail", "; ".join(problems))
    else:
        peak_t = float(abs(mf.samples[:, :3]).max())
        peak_r = math.degrees(float(abs(mf.samples[:, 3:]).max()))
        add("motion_validity", "pass", f"peaks: translation {peak_t * 1000:.1f} mm, rotation {peak_r:.1f}°")
    validation = mf.header.get("validation") or {}
    if validation.get("passed") is True:
        add("motion_profile_validation", "pass", f"validated against profile '{validation.get('profile', '?')}'")
    else:
        add("motion_profile_validation", "warn", "extractor did not record a passed platform-profile validation")


def programme_asset(prog: Programme) -> ProgrammeAsset:
    if not prog.video_sha256:
        raise ValueError(f"programme {prog.id} has no video")
    motion = None
    if prog.motion_sha256:
        motion = MotionAsset(
            url=f"/content/v1/motion/{prog.motion_sha256}",
            sha256=prog.motion_sha256,
            size=prog.motion_size,
            filename=prog.motion_filename,
            sample_rate_hz=prog.motion_sample_rate_hz,
            duration_s=prog.motion_duration_s,
        )
    return ProgrammeAsset(
        programme_id=prog.id,
        name=prog.name,
        revision=prog.revision,
        duration_s=prog.video_duration_s,
        projection=Projection(prog.projection),
        stereo=StereoMode(prog.stereo),
        loop=prog.loop,
        video=VideoAsset(
            url=f"/content/v1/video/{prog.video_sha256}",
            sha256=prog.video_sha256,
            size=prog.video_size,
            filename=prog.video_filename,
            width=prog.video_width,
            height=prog.video_height,
            container=prog.video_container,
            frame_rate=prog.video_frame_rate,
        ),
        motion=motion,
    )


def report_json(checks: list[dict[str, Any]]) -> str:
    return json.dumps(checks)


__all__ = [
    "ContentStore",
    "StagedUpload",
    "UploadError",
    "container_for",
    "inspect_staged_motion",
    "probe_staged_video",
    "programme_asset",
    "sha256_file",
    "validate_programme",
]
