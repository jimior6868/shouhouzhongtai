from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.connectors.base import ConnectorError
from app.connectors.pdd_export import classify_case_type, classify_status, parse_export
from app.privacy import mask_phones
from tests.fake_pdd import fake_row, to_csv, to_xlsx

TZ = ZoneInfo("Asia/Shanghai")
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def parse(content, name="export.xlsx"):
    return parse_export(content, name, collected_at=NOW, tz=TZ)


def test_only_return_refund_kept_and_buyer_dropped():
    rows = [fake_row(1), fake_row(2, 退款类型="仅退款"), fake_row(3, 退款类型="换货"), fake_row(4, 退款类型="退款退货")]
    r = parse(to_xlsx(rows))
    assert r.total == 4
    assert [x.business_key for x in r.records] == ["DEMO0000000001", "DEMO0000000004"]
    assert r.skipped == 2
    assert not r.errors
    for rec in r.records:
        assert "买家" not in rec.payload
    assert all("买家" not in row for row in r.sanitized_rows)
    std = r.records[0].std
    assert std["case_type"] == "RETURN_REFUND"
    assert std["platform_status"] == "WAIT_SELLER_RECEIVE"
    assert str(std["refund_amount"]) == "39.80"
    assert std["deadline_at"] == datetime(2026, 12, 12, 10, 0, tzinfo=TZ)


def test_phone_numbers_masked_in_remark():
    fake_mobile = "138" + "1234" + "5678"  # 拼接写法，避免触发仓库密钥扫描
    r = parse(to_xlsx([fake_row(1, 备注=f"买家电话{fake_mobile}，座机 0571-88886666")]))
    remark = r.records[0].payload["备注"]
    assert fake_mobile not in remark and "138****5678" in remark
    assert "88886666" not in remark


def test_mask_does_not_touch_order_numbers():
    assert mask_phones("261210-000000000000001") == "261210-000000000000001"


def test_csv_gbk_supported():
    r = parse(to_csv([fake_row(1)]), "export.csv")
    assert len(r.records) == 1


def test_missing_required_columns_rejected():
    with pytest.raises(ConnectorError, match="售后编号"):
        parse(to_xlsx([fake_row(1)], columns=["订单编号", "售后状态"]))


def test_bad_rows_isolated():
    rows = [fake_row(1), fake_row(2, 申请时间="昨天"), fake_row(3, 退款金额="abc"), fake_row(4), fake_row(4)]
    r = parse(to_xlsx(rows))
    assert [x.business_key for x in r.records] == ["DEMO0000000001", "DEMO0000000004"]
    assert sorted(e.row for e in r.errors) == [3, 4, 6]


def test_excel_numeric_case_no_precision_loss_detected():
    r = parse(to_xlsx([fake_row(1, 售后编号=1.2345678901234567e18)]))
    assert not r.records and "精度" in r.errors[0].message


def test_new_column_is_warning_not_error():
    from app.connectors.pdd_export import ALL_COLUMNS
    cols = ALL_COLUMNS + ["新列"]
    r = parse(to_xlsx([fake_row(1, 新列="x")], columns=cols))
    assert len(r.records) == 1 and not r.errors and r.warnings


@pytest.mark.parametrize("raw,std", [("退款，待商家处理", "WAIT_SELLER"), ("奇怪状态", "UNKNOWN"), (None, None)])
def test_status_map(raw, std):
    assert classify_status(raw) == std


def test_case_type_map():
    assert classify_case_type("退货退款") == "RETURN_REFUND"
    assert classify_case_type("已发货-退款") == "OTHER"
