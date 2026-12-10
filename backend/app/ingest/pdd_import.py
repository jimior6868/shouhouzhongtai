"""拼多多售后导出文件 → 原始记录 → 统一售后案件（P1-R-01 第一步）。

只读：这里只把平台导出的数据存进中台，不对平台做任何操作。
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..connectors import pdd_export
from ..connectors.base import ConnectorError, RawRecord, RowError
from ..evidence import store_evidence
from ..models import (
    AftersaleCase,
    AppUser,
    ExceptionItem,
    FieldObservation,
    ImportBatch,
    ImportState,
    PlatformOrder,
    Shop,
    SourceRecord,
    SourceType,
    SyncStatus,
)

# 标准字段 → 案件表字段（会记字段观测）
CASE_FIELDS = [
    "case_type", "case_type_raw", "platform_status_raw", "platform_status", "refund_amount", "apply_reason",
    "applied_at", "deadline_at", "return_waybill_no", "return_logistics_status", "return_logistics_at",
    "agreed_refund_at", "agreed_return_at", "intercept_status", "sku_info", "seller_remark",
]
ORDER_FIELDS = {"order_pay_amount": "pay_amount", "order_status_raw": "order_status_raw",
                "ship_waybill_no": "ship_waybill_no", "order_flag": "flag"}

# 超过这个比例的已知单号属于别的店，就整批拒绝（疑似选错店铺，C-07）
WRONG_SHOP_REJECT_RATIO = 0.5


class ImportRejected(Exception):
    pass


@dataclass
class ImportOutcome:
    batch: ImportBatch
    duplicate: bool  # 同一文件已导入过，直接返回上次结果


def _json_default(v: Any) -> str:
    if isinstance(v, (datetime, Decimal)):
        return str(v)
    raise TypeError(type(v))


def payload_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, default=_json_default).encode()
    ).hexdigest()


def _as_text(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.isoformat()
    return str(v)


def _sanitized_csv(rows: list[dict[str, Any]]) -> bytes:
    cols = [c for c in pdd_export.ALL_COLUMNS if c not in pdd_export.PII_COLUMNS]
    extra = sorted({k for r in rows for k in r} - set(cols))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols + extra, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode("utf-8-sig")


def import_pdd_export(
    db: Session,
    *,
    shop: Shop,
    filename: str,
    content: bytes,
    user: AppUser | None,
    exported_at: datetime | None = None,
    is_demo: bool = False,
    now: datetime | None = None,
) -> ImportOutcome:
    settings = get_settings()
    tz = ZoneInfo(settings.timezone)
    now = now or datetime.now(timezone.utc)
    actor = ("user", user.id) if user else ("system", None)

    if shop.platform.code != "pdd":
        raise ImportRejected("这家店不是拼多多店铺")
    if shop.paused:
        raise ImportRejected("这家店已被紧急停止，恢复后再导入")

    sha = hashlib.sha256(content).hexdigest()
    existing = db.scalar(select(ImportBatch).where(
        ImportBatch.shop_id == shop.id, ImportBatch.file_sha256 == sha,
        ImportBatch.template == pdd_export.TEMPLATE,
    ))
    if existing is not None:
        return ImportOutcome(batch=existing, duplicate=True)

    collected_at = exported_at or now
    try:
        parsed = pdd_export.parse_export(content, filename, collected_at=collected_at, tz=tz)
    except ConnectorError as e:
        audit(db, actor_type=actor[0], actor_id=actor[1], action="import.pdd_export",
              object_type="shop", object_id=shop.id, result="rejected", detail=str(e))
        db.commit()
        raise ImportRejected(str(e)) from e

    batch = ImportBatch(
        template=pdd_export.TEMPLATE, shop_id=shop.id, file_name=filename[:255], file_sha256=sha,
        exported_at=exported_at, state=ImportState.running, total_rows=parsed.total,
        imported_by=user.id if user else None, is_demo=is_demo, errors=[],
    )
    db.add(batch)
    db.flush()

    errors: list[RowError] = list(parsed.errors)

    # ---- 店铺一致性检查：导出文件里没有店铺名，防止选错店
    keys = [r.business_key for r in parsed.records]
    other_shop: dict[str, int] = {}
    if keys:
        for case_no, sid in db.execute(
            select(AftersaleCase.platform_case_no, AftersaleCase.shop_id).where(
                AftersaleCase.platform_case_no.in_(keys), AftersaleCase.shop_id != shop.id,
                AftersaleCase.shop_id.in_(select(Shop.id).where(Shop.platform_id == shop.platform_id)),
            )
        ):
            other_shop[case_no] = sid
    if parsed.records and len(other_shop) / len(parsed.records) >= WRONG_SHOP_REJECT_RATIO:
        top_shop, _ = Counter(other_shop.values()).most_common(1)[0]
        other = db.get(Shop, top_shop)
        reason = (f"文件里 {len(other_shop)}/{len(parsed.records)} 条售后已经属于“{other.shop_name if other else top_shop}”，"
                  f"疑似选错店铺，整批未导入")
        batch.state = ImportState.rejected
        batch.reject_reason = reason
        batch.failed_rows = len(parsed.records)
        batch.finished_at = now
        db.add(ExceptionItem(reason="疑似选错店铺", object_type="import_batch", object_id=str(batch.id),
                             shop_id=shop.id, detail=reason))
        audit(db, actor_type=actor[0], actor_id=actor[1], action="import.pdd_export",
              object_type="import_batch", object_id=batch.id, result="rejected", detail=reason)
        db.commit()
        return ImportOutcome(batch=batch, duplicate=False)

    # ---- 证据：保存去掉买家列、打码后的副本；原文件不落盘
    ev = store_evidence(
        db, kind="export_file", data=_sanitized_csv(parsed.sanitized_rows),
        rel_dir=f"pdd/shop_{shop.id}/{now.astimezone(tz):%Y-%m-%d}", filename=f"batch_{batch.id}.csv",
        contains_pii=False,
    )
    batch.evidence_id = ev.id

    accepted = unchanged = 0
    for rec in parsed.records:
        if rec.business_key in other_shop:
            errors.append(RowError(row=0, business_key=rec.business_key,
                                   message="这条售后已属于另一家店，未导入，已转异常队列"))
            db.add(ExceptionItem(reason="店铺不一致", object_type="aftersale_case", object_id=rec.business_key,
                                 shop_id=shop.id, detail=f"导入批次 {batch.id}：售后编号已存在于店铺 {other_shop[rec.business_key]}"))
            continue
        try:
            with db.begin_nested():
                changed = _apply_record(db, shop=shop, rec=rec, batch=batch, evidence_id=ev.id, is_demo=is_demo)
            if changed:
                accepted += 1
            else:
                unchanged += 1
        except Exception as e:  # noqa: BLE001  单行失败不影响其他行（AC-29）
            errors.append(RowError(row=0, business_key=rec.business_key, message=f"写入失败：{e}"))

    batch.accepted_rows = accepted
    batch.unchanged_rows = unchanged
    batch.skipped_rows = parsed.skipped
    batch.failed_rows = len(errors)
    batch.errors = [e.as_dict() for e in errors] + [{"row": None, "business_key": None, "message": w}
                                                    for w in parsed.warnings]
    batch.state = ImportState.partial if errors else ImportState.succeeded
    batch.finished_at = now

    _touch_sync_status(db, shop_id=shop.id, now=now, ok=True)
    audit(db, actor_type=actor[0], actor_id=actor[1], action="import.pdd_export",
          object_type="import_batch", object_id=batch.id, result=batch.state.value,
          after={"total": batch.total_rows, "accepted": accepted, "unchanged": unchanged,
                 "skipped": parsed.skipped, "failed": len(errors)})
    db.commit()
    return ImportOutcome(batch=batch, duplicate=False)


def _touch_sync_status(db: Session, *, shop_id: int, now: datetime, ok: bool, error: str | None = None) -> None:
    st = db.scalar(select(SyncStatus).where(
        SyncStatus.shop_id == shop_id, SyncStatus.data_type == "aftersale",
        SyncStatus.source_type == SourceType.EXPORT_FILE,
    ))
    if st is None:
        st = SyncStatus(shop_id=shop_id, data_type="aftersale", source_type=SourceType.EXPORT_FILE)
        db.add(st)
    st.last_attempt_at = now
    if ok:
        st.last_success_at = now
        st.last_error = None
    else:
        st.last_error = error


def _apply_record(
    db: Session, *, shop: Shop, rec: RawRecord, batch: ImportBatch, evidence_id: int, is_demo: bool
) -> bool:
    """写一条原始记录并更新案件。返回 False 表示与上次看到的内容完全一样（不重复写）。"""
    h = payload_hash(rec.payload)
    last = db.scalar(
        select(SourceRecord).where(
            SourceRecord.shop_id == shop.id, SourceRecord.data_type == rec.data_type,
            SourceRecord.business_key == rec.business_key, SourceRecord.source_type == rec.source_type,
        ).order_by(SourceRecord.collected_at.desc(), SourceRecord.id.desc()).limit(1)
    )
    if last is not None and last.payload_hash == h:
        return False

    sr = SourceRecord(
        source_type=rec.source_type, connector=rec.connector, connector_version=rec.connector_version,
        shop_id=shop.id, data_type=rec.data_type, business_key=rec.business_key, payload=rec.payload,
        payload_hash=h, collected_at=rec.collected_at, biz_updated_at=rec.biz_updated_at,
        import_batch_id=batch.id, evidence_id=evidence_id, is_demo=is_demo,
    )
    db.add(sr)
    db.flush()

    std = rec.std
    order = db.scalar(select(PlatformOrder).where(
        PlatformOrder.shop_id == shop.id, PlatformOrder.platform_order_no == std["platform_order_no"]))
    if order is None:
        order = PlatformOrder(shop_id=shop.id, platform_order_no=std["platform_order_no"], is_demo=is_demo)
        db.add(order)
        db.flush()

    case = db.scalar(select(AftersaleCase).where(
        AftersaleCase.shop_id == shop.id, AftersaleCase.platform_case_no == rec.business_key))
    created = case is None
    if created:
        case = AftersaleCase(shop_id=shop.id, platform_case_no=rec.business_key, order_id=order.id,
                             case_type=std["case_type"], is_demo=is_demo)
        db.add(case)
        db.flush()

    # 旧文件（采集时间早于案件当前值）只记观测，不覆盖当前值
    is_newer = case.last_observed_at is None or rec.collected_at >= case.last_observed_at

    for f in CASE_FIELDS:
        new = std.get(f)
        if not created and getattr(case, f) == new:
            continue
        db.add(FieldObservation(
            entity_type="aftersale_case", entity_id=case.id, field=f,
            raw_value=_as_text(rec.payload.get(_RAW_COLUMN.get(f, ""), new)), std_value=_as_text(new),
            source_type=rec.source_type, source_record_id=sr.id, observed_at=rec.collected_at,
        ))
        if is_newer:
            setattr(case, f, new)
    if is_newer:
        case.order_id = order.id
        case.last_observed_at = rec.collected_at
        case.last_source_type = rec.source_type
        for sf, of in ORDER_FIELDS.items():
            if std.get(sf) is not None:
                setattr(order, of, std[sf])
    return True


_RAW_COLUMN = {
    "case_type": "退款类型", "case_type_raw": "退款类型", "platform_status_raw": "售后状态",
    "platform_status": "售后状态", "refund_amount": "退款金额", "apply_reason": "退款原因",
    "applied_at": "申请时间", "deadline_at": "超时时间", "return_waybill_no": "退货运单号",
    "return_logistics_status": "退货物流状态", "return_logistics_at": "退货物流状态对应时间",
    "agreed_refund_at": "同意退款时间", "agreed_return_at": "同意退货时间", "intercept_status": "快递拦截状态",
    "sku_info": "sku信息", "seller_remark": "备注",
}
