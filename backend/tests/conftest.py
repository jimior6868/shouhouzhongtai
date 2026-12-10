from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import text

os.environ.setdefault("ZT_DATABASE_URL", "postgresql+psycopg://zt:zt_dev_only@localhost/zt_test")
os.environ["ZT_ENV"] = "test"
if "test" not in os.environ["ZT_DATABASE_URL"].rsplit("/", 1)[-1]:
    raise RuntimeError("测试会清空数据库：ZT_DATABASE_URL 的库名必须含 test")


@pytest.fixture(scope="session", autouse=True)
def _schema(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    os.environ["ZT_DATA_DIR"] = str(tmp_path_factory.mktemp("data"))
    from alembic import command
    from alembic.config import Config

    from app.config import reset_settings
    from app.db import reset_engine

    reset_settings()
    reset_engine()
    cfg = Config(str(Path(__file__).parent.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).parent.parent / "alembic"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture()
def db() -> Iterator:
    from app.db import get_engine, session_factory
    from app.models import Base
    from app.seed import seed

    with get_engine().begin() as conn:
        names = ", ".join(t.name for t in Base.metadata.sorted_tables)
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    s = session_factory()()
    seed(s)
    try:
        yield s
    finally:
        s.close()


@pytest.fixture()
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def make_user(db, username: str, role: str, password: str = "demo-password-1") -> None:
    from app.models import AppUser, Role
    from app.security import hash_password

    db.add(AppUser(username=username, display_name=username, password_hash=hash_password(password), role=Role(role)))
    db.commit()


def login(client, username: str, password: str = "demo-password-1") -> dict[str, str]:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
