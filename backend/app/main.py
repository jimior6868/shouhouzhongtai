from __future__ import annotations

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from .api import audit_log, auth, cases, imports, shops
from .config import get_settings
from .db import get_db

app = FastAPI(title="售后中台", version="0.1.0",
              description="P1 只读数据底座。本服务不对任何电商平台做写操作。")
app.include_router(auth.router)
app.include_router(shops.router)
app.include_router(imports.router)
app.include_router(cases.router)
app.include_router(audit_log.router)


@app.get("/api/health", tags=["运行状态"])
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("select 1"))
    return {"status": "ok", "env": get_settings().env}
