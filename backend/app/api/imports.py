from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..ingest.pdd_import import ImportRejected, import_pdd_export
from ..models import AppUser, ImportBatch, Shop
from ..security import require

router = APIRouter(prefix="/api/imports", tags=["导入"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


class BatchOut(BaseModel):
    id: int
    shop_id: int
    file_name: str
    state: str
    total_rows: int
    accepted_rows: int
    unchanged_rows: int
    skipped_rows: int
    failed_rows: int
    reject_reason: str | None
    errors: list[Any]
    started_at: datetime
    duplicate: bool = False


def _out(b: ImportBatch, duplicate: bool = False) -> BatchOut:
    return BatchOut(id=b.id, shop_id=b.shop_id, file_name=b.file_name, state=b.state.value,
                    total_rows=b.total_rows, accepted_rows=b.accepted_rows, unchanged_rows=b.unchanged_rows,
                    skipped_rows=b.skipped_rows, failed_rows=b.failed_rows, reject_reason=b.reject_reason,
                    errors=b.errors or [], started_at=b.started_at, duplicate=duplicate)


@router.post("/pdd-aftersale", response_model=BatchOut)
async def upload_pdd_aftersale(
    shop_id: int = Form(...),
    exported_at: datetime | None = Form(None),
    file: UploadFile = File(...),
    user: AppUser = Depends(require("import:write")),
    db: Session = Depends(get_db),
) -> BatchOut:
    """上传拼多多“售后工作台 > 批量导出”下载的文件。只收退货退款；买家列不入库。"""
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(404, "店铺不存在")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "文件太大（超过 20 MB），请缩小导出时间范围")
    try:
        outcome = import_pdd_export(db, shop=shop, filename=file.filename or "upload.xlsx", content=content,
                                    user=user, exported_at=exported_at)
    except ImportRejected as e:
        raise HTTPException(422, str(e)) from e
    return _out(outcome.batch, outcome.duplicate)


@router.get("", response_model=list[BatchOut])
def list_batches(shop_id: int | None = None, _: AppUser = Depends(require("case:read")),
                 db: Session = Depends(get_db)) -> list[BatchOut]:
    q = select(ImportBatch).order_by(ImportBatch.id.desc()).limit(100)
    if shop_id is not None:
        q = q.where(ImportBatch.shop_id == shop_id)
    return [_out(b) for b in db.scalars(q)]
