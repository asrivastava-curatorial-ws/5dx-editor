"""Append-only audit log (user, timestamp, action, programme, result)."""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import func, select

from .db import AuditLog, Database

log = logging.getLogger("fivedx.audit")


class AuditLogger:
    def __init__(self, db: Database) -> None:
        self.db = db

    def record(
        self,
        *,
        request_id: str,
        user: str,
        action: str,
        result: str,
        programme_id: int | None = None,
        detail: str | dict[str, Any] = "",
        source: str = "",
    ) -> None:
        text = detail if isinstance(detail, str) else json.dumps(detail, separators=(",", ":"))
        with self.db.session() as s:
            s.add(
                AuditLog(
                    request_id=request_id,
                    user=user,
                    action=action,
                    programme_id=programme_id,
                    result=result,
                    detail=text[:4000],
                    source=source[:64],
                )
            )
        log.info(
            "audit",
            extra={
                "request_id": request_id,
                "user": user,
                "action": action,
                "programme_id": programme_id,
                "result": result,
                "detail": text[:300],
            },
        )

    def query(
        self, *, limit: int = 100, offset: int = 0, action: str | None = None, user: str | None = None
    ) -> tuple[int, list[dict[str, Any]]]:
        with self.db.session() as s:
            stmt = select(AuditLog)
            count = select(func.count()).select_from(AuditLog)
            if action:
                stmt = stmt.where(AuditLog.action == action)
                count = count.where(AuditLog.action == action)
            if user:
                stmt = stmt.where(AuditLog.user == user)
                count = count.where(AuditLog.user == user)
            total = s.scalar(count) or 0
            rows = s.scalars(stmt.order_by(AuditLog.id.desc()).offset(offset).limit(limit)).all()
            return int(total), [r.to_dict() for r in rows]
