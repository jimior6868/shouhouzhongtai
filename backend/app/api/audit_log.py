from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AppUser, AuditLog
from ..security import require

router = APIRouter(prefix="/api/audit", tags=["操作记录"])


class AuditOut(BaseModel):
    id: int
    at: datetime
    actor_type: str
    actor_id: str | None
    action: str
    object_type: str | None
    object_id: str | None
    result: str
    detail: str | None
    after: dict[str, Any] | None


@router.get("", response_model=list[AuditOut])
def list_audit(limit: int = Query(100, ge=1, le=1000), _: AppUser = Depends(require("audit:read")),
               db: Session = Depends(get_db)) -> list[AuditOut]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))
    return [AuditOut(id=r.id, at=r.at, actor_type=r.actor_type, actor_id=r.actor_id, action=r.action,
                     object_type=r.object_type, object_id=r.object_id, result=r.result, detail=r.detail,
                     after=r.after) for r in rows]
