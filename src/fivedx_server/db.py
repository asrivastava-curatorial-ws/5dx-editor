"""SQLite persistence (SQLAlchemy 2.x ORM). See DATABASE.md."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    event,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

SCHEMA_VERSION = 1


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class SchemaInfo(Base):
    __tablename__ = "schema_info"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(16))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)


class SessionToken(Base):
    __tablename__ = "session_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)


class Programme(Base):
    __tablename__ = "programmes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text, default="")
    projection: Mapped[str] = mapped_column(String(8), default="360")
    stereo: Mapped[str] = mapped_column(String(8), default="mono")
    loop: Mapped[bool] = mapped_column(Boolean, default=True)
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)

    video_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    video_filename: Mapped[str] = mapped_column(String(255), default="")
    video_size: Mapped[int] = mapped_column(Integer, default=0)
    video_version: Mapped[int] = mapped_column(Integer, default=0)
    video_duration_s: Mapped[float] = mapped_column(Float, default=0.0)
    video_width: Mapped[int] = mapped_column(Integer, default=0)
    video_height: Mapped[int] = mapped_column(Integer, default=0)
    video_frame_rate: Mapped[float] = mapped_column(Float, default=0.0)
    video_container: Mapped[str] = mapped_column(String(8), default="")

    motion_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    motion_filename: Mapped[str] = mapped_column(String(255), default="")
    motion_size: Mapped[int] = mapped_column(Integer, default=0)
    motion_version: Mapped[int] = mapped_column(Integer, default=0)
    motion_duration_s: Mapped[float] = mapped_column(Float, default=0.0)
    motion_sample_rate_hz: Mapped[float] = mapped_column(Float, default=0.0)
    motion_video_sha256: Mapped[str] = mapped_column(String(64), default="")
    motion_programme_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    validation_status: Mapped[str] = mapped_column(String(16), default="unknown")
    validation_report: Mapped[str] = mapped_column(Text, default="[]")
    validated_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    published_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def duration_s(self) -> float:
        return self.video_duration_s

    def to_dict(self) -> dict[str, Any]:
        return {
            "programme_id": self.id,
            "name": self.name,
            "description": self.description,
            "projection": self.projection,
            "stereo": self.stereo,
            "loop": self.loop,
            "published": self.published,
            "revision": self.revision,
            "duration_s": self.video_duration_s,
            "video": {
                "sha256": self.video_sha256,
                "filename": self.video_filename,
                "size": self.video_size,
                "version": self.video_version,
                "duration_s": self.video_duration_s,
                "width": self.video_width,
                "height": self.video_height,
                "frame_rate": self.video_frame_rate,
                "container": self.video_container,
            },
            "motion": {
                "sha256": self.motion_sha256,
                "filename": self.motion_filename,
                "size": self.motion_size,
                "version": self.motion_version,
                "duration_s": self.motion_duration_s,
                "sample_rate_hz": self.motion_sample_rate_hz,
                "video_sha256": self.motion_video_sha256,
                "programme_id": self.motion_programme_id,
            },
            "validation": {
                "status": self.validation_status,
                "report": json.loads(self.validation_report or "[]"),
                "validated_at": _iso(self.validated_at),
            },
            "published_at": _iso(self.published_at),
            "created_at": _iso(self.created_at),
            "updated_at": _iso(self.updated_at),
        }


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    device_type: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(128), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    app_version: Mapped[str] = mapped_column(String(32), default="")
    protocol_version: Mapped[str] = mapped_column(String(16), default="")
    capabilities: Mapped[str] = mapped_column(Text, default="{}")
    hardware: Mapped[str] = mapped_column(Text, default="{}")
    first_seen: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    last_seen: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    last_address: Mapped[str] = mapped_column(String(64), default="")


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(64), index=True)
    timestamp: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, index=True)
    user: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64), index=True)
    programme_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result: Mapped[str] = mapped_column(String(16))
    detail: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(64), default="")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "request_id": self.request_id,
            "timestamp": _iso(self.timestamp),
            "user": self.user,
            "action": self.action,
            "programme_id": self.programme_id,
            "result": self.result,
            "detail": self.detail,
            "source": self.source,
        }


def _iso(value: dt.datetime | None) -> str | None:
    return value.isoformat() + "Z" if value else None


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine: Engine = create_engine(
            f"sqlite:///{path}", connect_args={"check_same_thread": False, "timeout": 30}
        )
        event.listen(self.engine, "connect", _sqlite_pragmas)
        self._factory = sessionmaker(self.engine, expire_on_commit=False)

    def create_schema(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.session() as s:
            info = s.get(SchemaInfo, 1)
            if info is None:
                s.add(SchemaInfo(id=1, version=SCHEMA_VERSION))
            elif info.version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema version {info.version} is newer than this server ({SCHEMA_VERSION})"
                )

    @contextmanager
    def session(self) -> Iterator[Session]:
        s = self._factory()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    def schema_version(self) -> int:
        with self.session() as s:
            info = s.scalar(select(SchemaInfo).where(SchemaInfo.id == 1))
            return info.version if info else 0

    def dispose(self) -> None:
        self.engine.dispose()


def _sqlite_pragmas(dbapi_conn: Any, _record: Any) -> None:
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.execute("PRAGMA synchronous=NORMAL")
    cur.close()
