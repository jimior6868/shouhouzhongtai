# backend — 中央服务（P1）

Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL 16（ADR-003）。

## 目录

- `app/models.py`：统一数据模型（DATABASE_DESIGN.md 的第一批表）
- `app/security.py`：登录、会话、角色权限（后端强制）
- `app/connectors/`：连接器。`pdd_export.py` 解析拼多多售后导出
- `app/ingest/pdd_import.py`：导出文件 → 原始记录 → 售后案件
- `app/api/`：接口；`/docs` 为接口测试页面
- `alembic/versions/`：数据库迁移。`audit_log`、`source_record`、`field_observation` 由触发器保证只追加
- `tests/`：全部用演示数据（`tests/fake_pdd.py`）

## 开发

```
pip install -e ".[dev]"
export ZT_DATABASE_URL=postgresql+psycopg://zt:<密码>@localhost/zt_test
alembic upgrade head
python -m pytest
python ../scripts/secret_scan.py   # 提交前
```

测试会清空 `ZT_DATABASE_URL` 指向的库，只能指向测试库。
