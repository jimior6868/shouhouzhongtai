"""配置：全部从环境变量读取，代码里只出现变量名，不出现任何密钥（ADR-008）。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str
    env: str  # test / prod（C-15：测试和正式分库）
    data_dir: Path
    session_hours: int
    timezone: str

    @property
    def evidence_dir(self) -> Path:
        return self.data_dir / "evidence"


def load_settings() -> Settings:
    url = os.environ.get("ZT_DATABASE_URL")
    if not url:
        raise RuntimeError("缺少环境变量 ZT_DATABASE_URL（见 .env.example）")
    env = os.environ.get("ZT_ENV", "test")
    if env not in ("test", "prod"):
        raise RuntimeError("ZT_ENV 只能是 test 或 prod")
    return Settings(
        database_url=url,
        env=env,
        data_dir=Path(os.environ.get("ZT_DATA_DIR", "./data")),
        session_hours=int(os.environ.get("ZT_SESSION_HOURS", "12")),
        timezone=os.environ.get("ZT_TIMEZONE", "Asia/Shanghai"),
    )


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings


def reset_settings() -> None:
    global _settings
    _settings = None
