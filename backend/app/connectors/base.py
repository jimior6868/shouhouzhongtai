"""连接器统一抽象（ARCHITECTURE.md §5.3、ADR-005）。

所有来源（平台接口、ERP 接口、浏览器读取、导出文件、人工导入）都产出同一种 RawRecord，
上层的案件、规则、Skill 只认标准字段，不关心数据从哪来。
前期所有平台连接器都不实现 submit（外部写动作未授权，C-05）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..models import SourceType


@dataclass
class RawRecord:
    source_type: SourceType
    connector: str
    connector_version: str
    data_type: str
    business_key: str
    payload: dict[str, Any]           # 已去除个人信息的原始字段
    collected_at: datetime
    biz_updated_at: datetime | None = None
    std: dict[str, Any] = field(default_factory=dict)  # 标准化后的字段
    raw_for_std: dict[str, str | None] = field(default_factory=dict)  # 标准字段对应的原值


@dataclass
class RowError:
    row: int          # 文件中的行号（含表头，从 1 开始）
    business_key: str | None
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"row": self.row, "business_key": self.business_key, "message": self.message}


@dataclass
class ParseResult:
    records: list[RawRecord]
    errors: list[RowError]
    skipped: int        # 合法但不在本次导入范围内（例如非退货退款）
    total: int
    sanitized_rows: list[dict[str, Any]]  # 脱敏后的全部行，用作证据副本
    warnings: list[str] = field(default_factory=list)


class ConnectorError(Exception):
    """整份数据无法处理（表头不对、文件损坏等），不是单行错误。"""
