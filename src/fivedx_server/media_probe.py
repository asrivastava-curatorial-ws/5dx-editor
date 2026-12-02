"""Dependency-free probing of video files (MP4/MOV and Ogg Theora).

Only container metadata is read (duration, frame size, frame rate); no decoding.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

SUPPORTED_CONTAINERS = {"mp4": "mp4", "m4v": "mp4", "mov": "mp4", "ogv": "ogv", "ogg": "ogv"}


class ProbeError(ValueError):
    pass


@dataclass
class VideoInfo:
    container: str
    duration_s: float
    width: int
    height: int
    frame_rate: float


def container_for(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in SUPPORTED_CONTAINERS:
        raise ProbeError(f"unsupported video container '.{ext}' (supported: .mp4, .m4v, .mov, .ogv)")
    return SUPPORTED_CONTAINERS[ext]


def probe_video(path: str | Path, filename: str | None = None) -> VideoInfo:
    p = Path(path)
    kind = container_for(filename or p.name)
    with p.open("rb") as fh:
        if kind == "mp4":
            return _probe_mp4(fh, p.stat().st_size)
        return _probe_ogg_theora(fh, p.stat().st_size)


# ------------------------------------------------------------------ MP4
_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}


def _iter_boxes(fh: BinaryIO, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        fh.seek(pos)
        header = fh.read(8)
        if len(header) < 8:
            return
        size, kind = struct.unpack(">I4s", header)
        hdr_len = 8
        if size == 1:
            ext = fh.read(8)
            if len(ext) < 8:
                return
            size = struct.unpack(">Q", ext)[0]
            hdr_len = 16
        elif size == 0:
            size = end - pos
        if size < hdr_len or pos + size > end:
            raise ProbeError(f"corrupt MP4 box {kind!r} at offset {pos}")
        yield kind, pos + hdr_len, pos + size
        pos += size


def _probe_mp4(fh: BinaryIO, file_size: int) -> VideoInfo:
    movie_duration = 0.0
    tracks: list[dict[str, float | int | bytes]] = []

    def walk(start: int, end: int, track: dict[str, float | int | bytes] | None) -> None:
        nonlocal movie_duration
        for kind, body, box_end in _iter_boxes(fh, start, end):
            if kind == b"trak":
                t: dict[str, float | int | bytes] = {}
                walk(body, box_end, t)
                tracks.append(t)
            elif kind in _CONTAINERS:
                walk(body, box_end, track)
            elif kind == b"mvhd":
                fh.seek(body)
                version = fh.read(1)[0]
                fh.seek(body + (20 if version == 1 else 12))
                if version == 1:
                    timescale, duration = struct.unpack(">IQ", fh.read(12))
                else:
                    timescale, duration = struct.unpack(">II", fh.read(8))
                if timescale:
                    movie_duration = duration / timescale
            elif track is not None and kind == b"tkhd":
                fh.seek(body)
                version = fh.read(1)[0]
                fh.seek(body + (4 + 8 + 8 + 4 + 4 + 8 if version == 1 else 4 + 4 + 4 + 4 + 4 + 4))
                fh.seek(8 + 2 + 2 + 2 + 2 + 36, 1)
                w, h = struct.unpack(">II", fh.read(8))
                track["width"] = w >> 16
                track["height"] = h >> 16
            elif track is not None and kind == b"hdlr":
                fh.seek(body + 8)
                track["handler"] = fh.read(4)
            elif track is not None and kind == b"mdhd":
                fh.seek(body)
                version = fh.read(1)[0]
                fh.seek(body + (20 if version == 1 else 12))
                if version == 1:
                    timescale, duration = struct.unpack(">IQ", fh.read(12))
                else:
                    timescale, duration = struct.unpack(">II", fh.read(8))
                track["timescale"] = timescale
                track["duration"] = duration
            elif track is not None and kind == b"stts":
                fh.seek(body + 4)
                (count,) = struct.unpack(">I", fh.read(4))
                total = 0
                for _ in range(min(count, 1_000_000)):
                    n, _delta = struct.unpack(">II", fh.read(8))
                    total += n
                track["samples"] = total

    walk(0, file_size, None)
    video = next((t for t in tracks if t.get("handler") == b"vide"), None)
    if video is None:
        raise ProbeError("MP4 file has no video track (or no moov box)")
    duration = movie_duration
    timescale = int(video.get("timescale", 0) or 0)
    if timescale and video.get("duration"):
        duration = int(video["duration"]) / timescale
    if duration <= 0:
        raise ProbeError("MP4 duration is zero or unknown")
    samples = int(video.get("samples", 0) or 0)
    fps = samples / duration if samples and duration > 0 else 0.0
    return VideoInfo("mp4", duration, int(video.get("width", 0)), int(video.get("height", 0)), round(fps, 3))


# ------------------------------------------------------------- Ogg Theora
_OGG_HEADER = struct.Struct("<4sBBqIIIB")


def _read_page(fh: BinaryIO, offset: int) -> tuple[int, int, int, bytes, int] | None:
    """Returns (header_type, granulepos, serial, payload, next_offset)."""
    fh.seek(offset)
    raw = fh.read(_OGG_HEADER.size)
    if len(raw) < _OGG_HEADER.size:
        return None
    capture, version, htype, granule, serial, _seq, _crc, nseg = _OGG_HEADER.unpack(raw)
    if capture != b"OggS" or version != 0:
        raise ProbeError(f"invalid Ogg page at offset {offset}")
    lacing = fh.read(nseg)
    size = sum(lacing)
    payload = fh.read(size)
    return htype, granule, serial, payload, offset + _OGG_HEADER.size + nseg + size


def _probe_ogg_theora(fh: BinaryIO, file_size: int) -> VideoInfo:
    offset = 0
    serial = None
    ident = b""
    for _ in range(64):
        page = _read_page(fh, offset)
        if page is None:
            break
        htype, _granule, ser, payload, offset = page
        if htype & 0x02 and payload.startswith(b"\x80theora"):
            serial, ident = ser, payload
            break
    if serial is None or len(ident) < 42:
        raise ProbeError("no Theora video stream found in Ogg file")
    vmaj, vmin, vrev = ident[7], ident[8], ident[9]
    if vmaj != 3:
        raise ProbeError(f"unsupported Theora version {vmaj}.{vmin}.{vrev}")
    picw = int.from_bytes(ident[14:17], "big")
    pich = int.from_bytes(ident[17:20], "big")
    frn, frd = struct.unpack(">II", ident[22:30])
    kfgshift = ((ident[40] & 0x03) << 3) | (ident[41] >> 5)
    if frn == 0 or frd == 0:
        raise ProbeError("Theora stream has an invalid frame rate")
    fps = frn / frd
    last_granule = _last_granule(fh, file_size, serial)
    if last_granule is None or last_granule < 0:
        raise ProbeError("could not determine Theora stream length")
    iframe = last_granule >> kfgshift
    pframe = last_granule - (iframe << kfgshift)
    frames = iframe + pframe + (0 if (vmin, vrev) >= (2, 1) else 1)
    return VideoInfo("ogv", frames / fps, picw, pich, round(fps, 3))


def _last_granule(fh: BinaryIO, file_size: int, serial: int) -> int | None:
    window = 65536
    while True:
        start = max(0, file_size - window)
        fh.seek(start)
        chunk = fh.read(file_size - start)
        idx = len(chunk)
        while True:
            idx = chunk.rfind(b"OggS", 0, idx)
            if idx < 0:
                break
            if idx + _OGG_HEADER.size <= len(chunk):
                _cap, version, _ht, granule, ser, *_ = _OGG_HEADER.unpack_from(chunk, idx)
                if version == 0 and ser == serial and granule != -1:
                    return int(granule)
        if start == 0:
            return None
        window *= 4
