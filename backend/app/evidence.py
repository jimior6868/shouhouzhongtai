"""证据存储（ADR-009）：先存本机数据目录，数据库只记路径、哈希和元数据。"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from sqlalchemy.orm import Session

from .config import get_settings
from .models import Evidence


def _safe_rel(rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("证据路径不合法")
    return p


def store_evidence(
    db: Session, *, kind: str, data: bytes, rel_dir: str, filename: str, contains_pii: bool
) -> Evidence:
    root = get_settings().evidence_dir
    rel = _safe_rel(rel_dir) / _safe_rel(filename)
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, target)
    ev = Evidence(kind=kind, storage_path=rel.as_posix(), sha256=hashlib.sha256(data).hexdigest(),
                  size_bytes=len(data), contains_pii=contains_pii)
    db.add(ev)
    db.flush()
    return ev
