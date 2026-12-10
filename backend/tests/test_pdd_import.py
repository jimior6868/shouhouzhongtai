from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.ingest.pdd_import import ImportRejected, import_pdd_export
from app.models import (
    AftersaleCase, AuditLog, ExceptionItem, FieldObservation, ImportState, Shop, SourceRecord, SyncStatus,
)
from tests.fake_pdd import fake_row, to_xlsx

T0 = datetime(2026, 12, 10, 2, 0, tzinfo=timezone.utc)


def shop(db, name="烨成图书专营店"):
    return db.scalar(select(Shop).where(Shop.shop_name == name))


def run(db, rows, s=None, now=T0, name="export.xlsx"):
    return import_pdd_export(db, shop=s or shop(db), filename=name, content=to_xlsx(rows), user=None,
                             is_demo=True, now=now)


def test_import_creates_cases_and_evidence(db):
    out = run(db, [fake_row(1), fake_row(2), fake_row(3, 退款类型="仅退款")])
    b = out.batch
    assert b.state == ImportState.succeeded
    assert (b.total_rows, b.accepted_rows, b.skipped_rows, b.failed_rows) == (3, 2, 1, 0)
    assert db.scalar(select(func.count()).select_from(AftersaleCase)) == 2
    c = db.scalar(select(AftersaleCase).where(AftersaleCase.platform_case_no == "DEMO0000000001"))
    assert c.is_demo and c.order.platform_order_no == "261210-000000000000001"
    assert c.last_source_type.value == "EXPORT_FILE"
    # 证据副本里没有买家列
    from app.config import get_settings
    from app.models import Evidence
    ev = db.get(Evidence, b.evidence_id)
    data = (get_settings().evidence_dir / ev.storage_path).read_text("utf-8-sig")
    assert "买家" not in data and "演示买家" not in data
    st = db.scalar(select(SyncStatus).where(SyncStatus.shop_id == c.shop_id))
    assert st.last_success_at == T0
    assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "import.pdd_export")) == 1


def test_same_file_twice_is_idempotent(db):
    rows = [fake_row(1)]
    a = run(db, rows)
    b = run(db, rows)
    assert b.duplicate and b.batch.id == a.batch.id
    assert db.scalar(select(func.count()).select_from(SourceRecord)) == 1


def test_unchanged_rows_not_rewritten_and_changes_tracked(db):
    run(db, [fake_row(1), fake_row(2)])
    out = run(db, [fake_row(1), fake_row(2, 售后状态="退款成功", 同意退款时间="2026-12-10 15:00:00")],
              now=T0 + timedelta(hours=2))
    assert (out.batch.accepted_rows, out.batch.unchanged_rows) == (1, 1)
    c = db.scalar(select(AftersaleCase).where(AftersaleCase.platform_case_no == "DEMO0000000002"))
    assert c.platform_status == "REFUNDED"
    hist = db.scalars(select(FieldObservation.std_value).where(
        FieldObservation.entity_id == c.id, FieldObservation.field == "platform_status")).all()
    assert sorted(hist) == ["REFUNDED", "WAIT_SELLER_RECEIVE"]


def test_older_file_does_not_overwrite_current(db):
    s = shop(db)
    new = import_pdd_export(db, shop=s, filename="new.xlsx", content=to_xlsx([fake_row(1, 售后状态="退款成功")]),
                            user=None, exported_at=T0 + timedelta(hours=5), now=T0 + timedelta(hours=5))
    assert new.batch.state == ImportState.succeeded
    import_pdd_export(db, shop=s, filename="old.xlsx", content=to_xlsx([fake_row(1)]), user=None,
                      exported_at=T0, now=T0 + timedelta(hours=6))
    c = db.scalar(select(AftersaleCase))
    assert c.platform_status == "REFUNDED"
    assert db.scalar(select(func.count()).select_from(SourceRecord)) == 2


def test_wrong_shop_rejected(db):
    run(db, [fake_row(1), fake_row(2), fake_row(3)])
    out = run(db, [fake_row(1), fake_row(2), fake_row(3)], s=shop(db, "智库图书专营店"))
    assert out.batch.state == ImportState.rejected
    assert "选错店铺" in out.batch.reject_reason
    assert db.scalar(select(func.count()).select_from(AftersaleCase)) == 3
    assert db.scalar(select(func.count()).select_from(ExceptionItem)) == 1


def test_single_foreign_row_goes_to_exception(db):
    run(db, [fake_row(1)])
    out = run(db, [fake_row(1), fake_row(10), fake_row(11)], s=shop(db, "智库图书专营店"))
    assert out.batch.state == ImportState.partial
    assert out.batch.accepted_rows == 2 and out.batch.failed_rows == 1
    assert db.scalar(select(ExceptionItem.reason)) == "店铺不一致"


def test_paused_shop_rejects_import(db):
    s = shop(db)
    s.paused = True
    db.commit()
    with pytest.raises(ImportRejected, match="紧急停止"):
        run(db, [fake_row(1)])


def test_bad_file_rejected(db):
    with pytest.raises(ImportRejected):
        import_pdd_export(db, shop=shop(db), filename="x.xlsx", content=b"not excel", user=None)


def test_append_only_tables_cannot_be_modified(db):
    run(db, [fake_row(1)])
    for t in ("source_record", "audit_log", "field_observation"):
        with pytest.raises(DBAPIError, match="只允许追加"):
            db.execute(text(f"UPDATE {t} SET id = id"))
        db.rollback()
        with pytest.raises(DBAPIError, match="只允许追加"):
            db.execute(text(f"DELETE FROM {t}"))
        db.rollback()
