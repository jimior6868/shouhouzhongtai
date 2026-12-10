from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import AppUser, Shop, SyncStatus
from ..security import require

router = APIRouter(prefix="/api/shops", tags=["店铺"])


class FreshnessOut(BaseModel):
    data_type: str
    source_type: str
    last_success_at: datetime | None
    stale: bool
    last_error: str | None


class ShopOut(BaseModel):
    id: int
    platform: str
    subject: str | None
    shop_name: str
    scope: str | None
    paused: bool
    freshness: list[FreshnessOut]


def _freshness(rows: list[SyncStatus], now: datetime) -> list[FreshnessOut]:
    out = []
    for s in rows:
        stale = s.last_success_at is None or (now - s.last_success_at).total_seconds() > s.stale_after_minutes * 60
        out.append(FreshnessOut(data_type=s.data_type, source_type=s.source_type.value,
                                last_success_at=s.last_success_at, stale=stale, last_error=s.last_error))
    return out


@router.get("", response_model=list[ShopOut])
def list_shops(_: AppUser = Depends(require("shop:read")), db: Session = Depends(get_db)) -> list[ShopOut]:
    now = datetime.now(timezone.utc)
    shops = db.scalars(select(Shop).order_by(Shop.platform_id, Shop.id)).all()
    statuses = db.scalars(select(SyncStatus)).all()
    by_shop: dict[int, list[SyncStatus]] = {}
    for s in statuses:
        by_shop.setdefault(s.shop_id, []).append(s)
    return [ShopOut(id=s.id, platform=s.platform.code, subject=s.subject.name if s.subject else None,
                    shop_name=s.shop_name, scope=s.scope, paused=s.paused,
                    freshness=_freshness(by_shop.get(s.id, []), now)) for s in shops]


class PauseIn(BaseModel):
    paused: bool
    reason: str | None = None


@router.post("/{shop_id}/pause")
def set_paused(shop_id: int, body: PauseIn, user: AppUser = Depends(require("control:stop")),
               db: Session = Depends(get_db)) -> dict[str, bool]:
    """店铺级紧急停止 / 恢复（AC-27 的店铺范围）。"""
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(404, "店铺不存在")
    before = shop.paused
    shop.paused = body.paused
    audit(db, actor_type="user", actor_id=user.id, action="shop.pause" if body.paused else "shop.resume",
          object_type="shop", object_id=shop.id, before={"paused": before}, after={"paused": body.paused},
          detail=body.reason)
    db.commit()
    return {"paused": shop.paused}
