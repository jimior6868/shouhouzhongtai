"""假数据：生成与拼多多售后导出表头一致的文件（C-04：全部是演示数据）。"""
from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook

from app.connectors.pdd_export import ALL_COLUMNS


def fake_row(n: int, **over: Any) -> dict[str, Any]:
    row = {
        "售后编号": f"DEMO{n:010d}",
        "订单编号": f"261210-{n:015d}",
        "交易金额": "39.80",
        "售后状态": "待商家收货",
        "退款类型": "退货退款",
        "退款金额": "39.80",
        "订单状态": "已签收",
        "发货运单号": f"YT{n:013d}",
        "商品ID": f"{600000000 + n}",
        "买家": f"演示买家{n}",
        "超时时间": "2026-12-12 10:00:00",
        "申请时间": "2026-12-09 09:30:00",
        "退款原因": "不想要了",
        "退货运单号": f"SF{n:012d}",
        "退货物流状态": "运输中",
        "退货物流状态对应时间": "2026-12-10 08:00:00",
        "同意退款时间": None,
        "同意退款人": None,
        "同意退货时间": "2026-12-09 10:00:00",
        "同意退货人": "演示客服",
        "快递拦截状态": None,
        "sku信息": "演示图书 第一册",
        "订单标记": None,
        "备注": None,
    }
    row.update(over)
    return row


def to_xlsx(rows: list[dict[str, Any]], columns: list[str] = ALL_COLUMNS) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(columns)
    for r in rows:
        ws.append([r.get(c) for c in columns])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_csv(rows: list[dict[str, Any]], encoding: str = "gb18030") -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=ALL_COLUMNS)
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode(encoding)
