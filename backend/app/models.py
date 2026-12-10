"""统一数据模型（P1 第一批）。设计依据 docs/planning/DATABASE_DESIGN.md。

本批落库：主数据（平台/主体/店铺）、身份与会话、审计、证据、导入批次、
原始记录、字段观测、同步新鲜度、平台订单、售后案件、异常队列。
ERP 单据、包裹、任务、Worker、浏览器档案、通知升级放到下一批迁移。
"""
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSONB, list[Any]: JSONB}


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DemoMixin:
    # C-04：演示数据必须标记
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


# ---------------------------------------------------------------- 枚举


class SourceType(str, enum.Enum):
    PLATFORM_API = "PLATFORM_API"
    ERP_API = "ERP_API"
    BROWSER_READ = "BROWSER_READ"
    EXPORT_FILE = "EXPORT_FILE"
    MANUAL = "MANUAL"
    MESSAGE_IMPORT = "MESSAGE_IMPORT"


class Role(str, enum.Enum):
    admin = "admin"          # 管理员：用户、店铺、配置
    aftersale = "aftersale"  # 售后：看案件、导入数据
    viewer = "viewer"        # 只读


class ImportState(str, enum.Enum):
    running = "running"
    succeeded = "succeeded"
    partial = "partial"      # 部分行失败
    rejected = "rejected"    # 整批拒绝（例如疑似选错店铺）


SOURCE_TYPE = Enum(SourceType, name="source_type")


# ---------------------------------------------------------------- 主数据


class Platform(Base):
    __tablename__ = "platform"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))


class Subject(TimestampMixin, Base):
    __tablename__ = "subject"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    kind: Mapped[str | None] = mapped_column(String(16))  # 企业 / 个体
    note: Mapped[str | None] = mapped_column(Text)


class Shop(TimestampMixin, DemoMixin, Base):
    __tablename__ = "shop"
    __table_args__ = (UniqueConstraint("platform_id", "shop_name", name="uq_shop_platform_name"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platform.id"))
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("subject.id"))
    platform_shop_id: Mapped[str | None] = mapped_column(String(64))  # 待补（P0 验收 C3）
    shop_name: Mapped[str] = mapped_column(String(128))
    internal_code: Mapped[str | None] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    scope: Mapped[str | None] = mapped_column(String(32))  # 例如 P1 试点
    # AC-27 紧急停止：店铺级开关，停掉后该店所有采集任务不再执行
    paused: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    platform: Mapped[Platform] = relationship()
    subject: Mapped[Subject | None] = relationship()


# ---------------------------------------------------------------- 身份


class AppUser(TimestampMixin, Base):
    __tablename__ = "app_user"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class UserSession(Base):
    __tablename__ = "user_session"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # 只存令牌哈希
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[AppUser] = relationship()


# ---------------------------------------------------------------- 治理


class AuditLog(Base):
    """审计日志：只追加，数据库触发器禁止修改和删除。"""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor_type: Mapped[str] = mapped_column(String(16))  # user / worker / skill / system
    actor_id: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    object_type: Mapped[str | None] = mapped_column(String(64))
    object_id: Mapped[str | None] = mapped_column(String(64))
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    result: Mapped[str] = mapped_column(String(16), default="ok")
    detail: Mapped[str | None] = mapped_column(Text)


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))  # export_file / screenshot / snapshot / api_response
    storage_path: Mapped[str] = mapped_column(String(512))  # 相对证据根目录
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    contains_pii: Mapped[bool] = mapped_column(Boolean, default=False)
    retain_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportBatch(DemoMixin, Base):
    __tablename__ = "import_batch"
    __table_args__ = (UniqueConstraint("shop_id", "file_sha256", "template", name="uq_import_file"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    template: Mapped[str] = mapped_column(String(64))  # 例如 pdd.aftersale_export.v1
    shop_id: Mapped[int] = mapped_column(ForeignKey("shop.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    file_sha256: Mapped[str] = mapped_column(String(64))  # 原始文件哈希（原文件含买家信息，不保存）
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"))  # 脱敏副本
    exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    state: Mapped[ImportState] = mapped_column(Enum(ImportState, name="import_state"))
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    accepted_rows: Mapped[int] = mapped_column(Integer, default=0)
    skipped_rows: Mapped[int] = mapped_column(Integer, default=0)  # 不在首批类型内
    unchanged_rows: Mapped[int] = mapped_column(Integer, default=0)
    failed_rows: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    reject_reason: Mapped[str | None] = mapped_column(Text)
    imported_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SourceRecord(DemoMixin, Base):
    """原始记录：只追加（C-12），数据库触发器禁止修改和删除。payload 已去除个人信息。"""

    __tablename__ = "source_record"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_type: Mapped[SourceType] = mapped_column(SOURCE_TYPE)
    connector: Mapped[str] = mapped_column(String(64))
    connector_version: Mapped[str] = mapped_column(String(16))
    shop_id: Mapped[int | None] = mapped_column(ForeignKey("shop.id"))
    data_type: Mapped[str] = mapped_column(String(32))  # aftersale / order / erp_refund ...
    business_key: Mapped[str] = mapped_column(String(128), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    payload_hash: Mapped[str] = mapped_column(String(64))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    biz_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batch.id"))
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"))


class FieldObservation(Base):
    """字段级观测：同一字段可来自多个来源，只追加。"""

    __tablename__ = "field_observation"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[int] = mapped_column(BigInteger)
    field: Mapped[str] = mapped_column(String(64))
    raw_value: Mapped[str | None] = mapped_column(Text)
    std_value: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[SourceType] = mapped_column(SOURCE_TYPE)
    source_record_id: Mapped[int] = mapped_column(ForeignKey("source_record.id"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SyncStatus(Base):
    """数据新鲜度：每店 × 数据类型 × 来源一行（C-09）。"""

    __tablename__ = "sync_status"
    __table_args__ = (UniqueConstraint("shop_id", "data_type", "source_type", name="uq_sync_status"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shop.id"))
    data_type: Mapped[str] = mapped_column(String(32))
    source_type: Mapped[SourceType] = mapped_column(SOURCE_TYPE)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    stale_after_minutes: Mapped[int] = mapped_column(Integer, default=24 * 60)


# ---------------------------------------------------------------- 订单与售后


class PlatformOrder(TimestampMixin, DemoMixin, Base):
    __tablename__ = "platform_order"
    __table_args__ = (UniqueConstraint("shop_id", "platform_order_no", name="uq_order_shop_no"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shop.id"))
    platform_order_no: Mapped[str] = mapped_column(String(64))
    order_status_raw: Mapped[str | None] = mapped_column(String(64))
    pay_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    ship_waybill_no: Mapped[str | None] = mapped_column(String(64))
    flag: Mapped[str | None] = mapped_column(String(32))


class AftersaleCase(TimestampMixin, DemoMixin, Base):
    __tablename__ = "aftersale_case"
    __table_args__ = (UniqueConstraint("shop_id", "platform_case_no", name="uq_case_shop_no"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shop.id"))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("platform_order.id"))
    platform_case_no: Mapped[str] = mapped_column(String(64))
    case_type: Mapped[str] = mapped_column(String(32))  # 标准类型，例如 RETURN_REFUND
    case_type_raw: Mapped[str | None] = mapped_column(String(64))
    platform_status_raw: Mapped[str | None] = mapped_column(String(64))
    platform_status: Mapped[str | None] = mapped_column(String(32))  # 标准状态
    refund_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    apply_reason: Mapped[str | None] = mapped_column(Text)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 平台“超时时间”
    return_waybill_no: Mapped[str | None] = mapped_column(String(64))
    return_logistics_status: Mapped[str | None] = mapped_column(String(64))
    return_logistics_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    agreed_refund_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    agreed_return_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    intercept_status: Mapped[str | None] = mapped_column(String(64))
    sku_info: Mapped[str | None] = mapped_column(Text)
    seller_remark: Mapped[str | None] = mapped_column(Text)  # 已打码手机号
    handling_state: Mapped[str] = mapped_column(String(16), default="待处理", server_default="待处理")
    last_observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_source_type: Mapped[SourceType | None] = mapped_column(SOURCE_TYPE)

    order: Mapped[PlatformOrder | None] = relationship()
    shop: Mapped[Shop] = relationship()


class ExceptionItem(Base):
    """异常队列：冲突、疑似店铺不一致、页面变化等转人工的事项。"""

    __tablename__ = "exception_item"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    reason: Mapped[str] = mapped_column(String(32))
    object_type: Mapped[str | None] = mapped_column(String(32))
    object_id: Mapped[str | None] = mapped_column(String(64))
    shop_id: Mapped[int | None] = mapped_column(ForeignKey("shop.id"))
    detail: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
