from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AftersaleCase, AppUser, FieldObservation, PlatformOrder
from ..security import require

router = APIRouter(prefix="/api/cases", tags=["售后案件（只读）"])


class CaseOut(BaseModel):
    id: int
    shop_id: int
    shop_name: str
    platform_case_no: str
    platform_order_no: str | None
    case_type: str
    platform_status_raw: str | None
    platform_status: str | None
    refund_amount: Decimal | None
    applied_at: datetime | None
    deadline_at: datetime | None
    return_waybill_no: str | None
    return_logistics_status: str | None
    handling_state: str
    last_observed_at: datetime | None
    last_source_type: str | None
    is_demo: bool


class CasePage(BaseModel):
    total: int
    items: list[CaseOut]


def _out(c: AftersaleCase) -> CaseOut:
    return CaseOut(
        id=c.id, shop_id=c.shop_id, shop_name=c.shop.shop_name, platform_case_no=c.platform_case_no,
        platform_order_no=c.order.platform_order_no if c.order else None, case_type=c.case_type,
        platform_status_raw=c.platform_status_raw, platform_status=c.platform_status,
        refund_amount=c.refund_amount, applied_at=c.applied_at, deadline_at=c.deadline_at,
        return_waybill_no=c.return_waybill_no, return_logistics_status=c.return_logistics_status,
        handling_state=c.handling_state, last_observed_at=c.last_observed_at,
        last_source_type=c.last_source_type.value if c.last_source_type else None, is_demo=c.is_demo,
    )


@router.get("", response_model=CasePage)
def list_cases(
    shop_id: int | None = None,
    platform_status: str | None = None,
    due_within_hours: int | None = Query(None, ge=1, le=24 * 30, description="只看多少小时内到期的"),
    q: str | None = Query(None, description="售后编号或订单编号"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: AppUser = Depends(require("case:read")),
    db: Session = Depends(get_db),
) -> CasePage:
    stmt = select(AftersaleCase)
    if shop_id is not None:
        stmt = stmt.where(AftersaleCase.shop_id == shop_id)
    if platform_status:
        stmt = stmt.where(AftersaleCase.platform_status == platform_status)
    if due_within_hours is not None:
        now = datetime.now(timezone.utc)
        stmt = stmt.where(AftersaleCase.deadline_at.is_not(None),
                          AftersaleCase.deadline_at <= now + timedelta(hours=due_within_hours))
    if q:

        stmt = stmt.outerjoin(PlatformOrder, AftersaleCase.order_id == PlatformOrder.id).where(
            (AftersaleCase.platform_case_no == q) | (PlatformOrder.platform_order_no == q))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AftersaleCase.deadline_at.asc().nulls_last(), AftersaleCase.id)
                      .limit(limit).offset(offset)).all()
    return CasePage(total=total, items=[_out(c) for c in rows])


class ObservationOut(BaseModel):
    field: str
    raw_value: str | None
    std_value: str | None
    source_type: str
    observed_at: datetime
    source_record_id: int


class CaseDetail(CaseOut):
    apply_reason: str | None
    sku_info: str | None
    seller_remark: str | None
    intercept_status: str | None
    agreed_refund_at: datetime | None
    agreed_return_at: datetime | None
    history: list[ObservationOut]


@router.get("/{case_id}", response_model=CaseDetail)
def get_case(case_id: int, _: AppUser = Depends(require("case:read")),
             db: Session = Depends(get_db)) -> CaseDetail:
    c = db.get(AftersaleCase, case_id)
    if c is None:
        raise HTTPException(404, "案件不存在")
    obs = db.scalars(select(FieldObservation).where(
        FieldObservation.entity_type == "aftersale_case", FieldObservation.entity_id == c.id,
    ).order_by(FieldObservation.observed_at.desc(), FieldObservation.id.desc())).all()
    base = _out(c).model_dump()
    return CaseDetail(
        **base, apply_reason=c.apply_reason, sku_info=c.sku_info, seller_remark=c.seller_remark,
        intercept_status=c.intercept_status, agreed_refund_at=c.agreed_refund_at,
        agreed_return_at=c.agreed_return_at,
        history=[ObservationOut(field=o.field, raw_value=o.raw_value, std_value=o.std_value,
                                source_type=o.source_type.value, observed_at=o.observed_at,
                                source_record_id=o.source_record_id) for o in obs],
    )
