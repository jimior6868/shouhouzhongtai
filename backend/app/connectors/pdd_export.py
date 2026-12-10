"""拼多多“售后工作台 > 批量导出”文件解析（导出文件连接器，EXPORT_FILE）。

表头来自 2026-12-10 烨成店实地调研（PLATFORM_RESEARCH.md §6 R1，共 24 列）。
- “买家”列是个人信息：直接丢弃，不进数据库、不进证据副本（ADR-007）。
- 备注、退款原因里可能夹着手机号：入库前打码。
- 导出文件没有“店铺”列：店铺由导入人选择，导入服务另做一致性检查。
- P1 首批只收“退货退款”（负责人 2026-12-10），其他类型计入“跳过”，不报错。
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import PurePath
from typing import Any
from zoneinfo import ZoneInfo

from openpyxl import load_workbook

from ..models import SourceType
from ..privacy import mask_phones
from .base import ConnectorError, ParseResult, RawRecord, RowError

CONNECTOR = "pdd.aftersale_export"
VERSION = "1"
TEMPLATE = f"{CONNECTOR}.v{VERSION}"

ALL_COLUMNS = [
    "售后编号", "订单编号", "交易金额", "售后状态", "退款类型", "退款金额", "订单状态", "发货运单号",
    "商品ID", "买家", "超时时间", "申请时间", "退款原因", "退货运单号", "退货物流状态",
    "退货物流状态对应时间", "同意退款时间", "同意退款人", "同意退货时间", "同意退货人",
    "快递拦截状态", "sku信息", "订单标记", "备注",
]
REQUIRED_COLUMNS = ["售后编号", "订单编号", "售后状态", "退款类型", "退款金额", "申请时间"]
PII_COLUMNS = {"买家"}
FREE_TEXT_COLUMNS = {"备注", "退款原因", "sku信息"}

# 拼多多退款类型原值 → 标准售后类型。页面下拉写“退款退货”，导出可能写“退货退款”，两种都认。
CASE_TYPE_MAP = {
    "退货退款": "RETURN_REFUND",
    "退款退货": "RETURN_REFUND",
    "仅退款": "REFUND_ONLY",
    "退款": "REFUND_ONLY",
    "换货": "EXCHANGE",
    "补寄": "RESEND",
    "维修": "REPAIR",
}
DEFAULT_ACCEPTED_TYPES = frozenset({"RETURN_REFUND"})

# 售后状态原值 → 标准状态（页面下拉的取值；导出里如出现新值，原样保留并标 UNKNOWN）
STATUS_MAP = {
    "待商家处理": "WAIT_SELLER",
    "待商家收货": "WAIT_SELLER_RECEIVE",
    "待消费者发货": "WAIT_BUYER_RETURN",
    "待买家发货": "WAIT_BUYER_RETURN",
    "待买家处理": "WAIT_BUYER",
    "平台处理中": "PLATFORM_HANDLING",
    "退款成功": "REFUNDED",
    "退款关闭": "CLOSED",
}


def classify_case_type(raw: str | None) -> str | None:
    if not raw:
        return None
    raw = raw.strip()
    if raw in CASE_TYPE_MAP:
        return CASE_TYPE_MAP[raw]
    if "退货" in raw and "退款" in raw:
        return "RETURN_REFUND"
    return "OTHER"


def classify_status(raw: str | None) -> str | None:
    if not raw:
        return None
    raw = raw.strip()
    if raw in STATUS_MAP:
        return STATUS_MAP[raw]
    for k, v in STATUS_MAP.items():  # 例如“退款，待商家处理”
        if k in raw:
            return v
    return "UNKNOWN"


def _cell_str(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, float):
        if v.is_integer():
            # Excel 把长数字存成浮点时会丢精度，这种单号不可信
            if abs(v) >= 2**53:
                raise ValueError("单号被 Excel 当成数字保存，精度已丢失，请导出为文本或 CSV")
            return str(int(v))
        return repr(v)
    s = str(v).strip()
    if s.startswith("\t") or s.startswith("'"):
        s = s[1:]
    s = s.strip()
    return s or None


_TIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y-%m-%d")


def parse_time(raw: str | None, tz: ZoneInfo) -> datetime | None:
    if raw is None or raw in ("-", "--", "无"):
        return None
    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=tz)
        except ValueError:
            continue
    raise ValueError(f"时间格式无法识别：{raw}")


_MONEY_CLEAN = re.compile(r"[¥￥,\s元]")


def parse_money(raw: str | None) -> Decimal | None:
    if raw is None or raw in ("-", "--"):
        return None
    try:
        return Decimal(_MONEY_CLEAN.sub("", raw)).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError(f"金额无法识别：{raw}") from None


def _read_rows(content: bytes, filename: str) -> list[list[Any]]:
    suffix = PurePath(filename).suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as e:  # noqa: BLE001
            raise ConnectorError(f"Excel 文件打不开：{e}") from e
        ws = wb.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
        return rows
    if suffix == ".csv":
        for enc in ("utf-8-sig", "gb18030"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ConnectorError("CSV 编码无法识别（试过 UTF-8、GBK）")
        return [row for row in csv.reader(io.StringIO(text))]
    raise ConnectorError("只支持 .xlsx 或 .csv 文件")


def parse_export(
    content: bytes,
    filename: str,
    *,
    collected_at: datetime,
    tz: ZoneInfo,
    accepted_types: frozenset[str] = DEFAULT_ACCEPTED_TYPES,
) -> ParseResult:
    rows = _read_rows(content, filename)
    # 去掉开头的空行
    while rows and all(c in (None, "") for c in rows[0]):
        rows.pop(0)
    if not rows:
        raise ConnectorError("文件是空的")
    header = [(_cell_str(c) or "") for c in rows[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise ConnectorError(
            "表头缺少必需列：" + "、".join(missing) + "。请确认是拼多多“售后工作台 > 批量导出”下载的文件"
        )
    idx = {name: i for i, name in enumerate(header) if name}
    unknown = [h for h in idx if h not in ALL_COLUMNS]

    records: list[RawRecord] = []
    errors: list[RowError] = []
    sanitized: list[dict[str, Any]] = []
    skipped = 0
    total = 0
    seen: set[str] = set()

    for line_no, row in enumerate(rows[1:], start=2):
        if all(c in (None, "") for c in row):
            continue
        total += 1
        key: str | None = None
        try:
            values: dict[str, str | None] = {}
            for name, i in idx.items():
                if name in PII_COLUMNS:
                    continue
                v = _cell_str(row[i]) if i < len(row) else None
                if name in FREE_TEXT_COLUMNS:
                    v = mask_phones(v)
                values[name] = v
            sanitized.append(values)
            key = values.get("售后编号")
            if not key:
                raise ValueError("售后编号为空")
            if key in seen:
                raise ValueError("同一文件里售后编号重复")
            seen.add(key)
            order_no = values.get("订单编号")
            if not order_no:
                raise ValueError("订单编号为空")
            case_type = classify_case_type(values.get("退款类型"))
            if case_type is None:
                raise ValueError("退款类型为空")
            if case_type not in accepted_types:
                skipped += 1
                continue
            std: dict[str, Any] = {
                "platform_order_no": order_no,
                "case_type": case_type,
                "case_type_raw": values.get("退款类型"),
                "platform_status_raw": values.get("售后状态"),
                "platform_status": classify_status(values.get("售后状态")),
                "refund_amount": parse_money(values.get("退款金额")),
                "order_pay_amount": parse_money(values.get("交易金额")),
                "order_status_raw": values.get("订单状态"),
                "ship_waybill_no": values.get("发货运单号"),
                "deadline_at": parse_time(values.get("超时时间"), tz),
                "applied_at": parse_time(values.get("申请时间"), tz),
                "apply_reason": values.get("退款原因"),
                "return_waybill_no": values.get("退货运单号"),
                "return_logistics_status": values.get("退货物流状态"),
                "return_logistics_at": parse_time(values.get("退货物流状态对应时间"), tz),
                "agreed_refund_at": parse_time(values.get("同意退款时间"), tz),
                "agreed_return_at": parse_time(values.get("同意退货时间"), tz),
                "intercept_status": values.get("快递拦截状态"),
                "sku_info": values.get("sku信息"),
                "order_flag": values.get("订单标记"),
                "seller_remark": values.get("备注"),
            }
            if std["applied_at"] is None:
                raise ValueError("申请时间为空")
            biz_times = [t for t in (std["applied_at"], std["agreed_refund_at"], std["agreed_return_at"],
                                     std["return_logistics_at"]) if t]
            records.append(RawRecord(
                source_type=SourceType.EXPORT_FILE,
                connector=CONNECTOR,
                connector_version=VERSION,
                data_type="aftersale",
                business_key=key,
                payload=values,
                collected_at=collected_at,
                # 导出没有“更新时间”列，取已知业务时间里最晚的一个作参考（PLATFORM_RESEARCH.md §6）
                biz_updated_at=max(biz_times) if biz_times else None,
                std=std,
            ))
        except ValueError as e:
            errors.append(RowError(row=line_no, business_key=key, message=str(e)))

    result = ParseResult(records=records, errors=errors, skipped=skipped, total=total, sanitized_rows=sanitized)
    if unknown:
        result.warnings.append("发现新的列（已保留原值，未做标准化）：" + "、".join(unknown))
    return result
