"""员工登录与权限。权限在后端强制（F-18、F-24），前端隐藏按钮只是辅助。"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import AppUser, Role, UserSession

_hasher = PasswordHasher()

# 角色 → 权限。P1 只有只读和导入类权限；没有任何外部写动作权限（C-05）。
PERMISSIONS: dict[Role, set[str]] = {
    Role.admin: {"case:read", "shop:read", "shop:write", "import:write", "user:write", "audit:read",
                 "control:stop"},
    Role.aftersale: {"case:read", "shop:read", "import:write"},
    Role.viewer: {"case:read", "shop:read"},
}

MIN_PASSWORD_LEN = 10


def hash_password(raw: str) -> str:
    if len(raw) < MIN_PASSWORD_LEN:
        raise ValueError(f"密码至少 {MIN_PASSWORD_LEN} 位")
    return _hasher.hash(raw)


def verify_password(hashed: str, raw: str) -> bool:
    try:
        return _hasher.verify(hashed, raw)
    except VerificationError:
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_session(db: Session, user: AppUser) -> str:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(
        user_id=user.id,
        token_hash=_token_hash(token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=get_settings().session_hours),
    ))
    return token


def revoke_session(db: Session, token: str) -> None:
    s = db.scalar(select(UserSession).where(UserSession.token_hash == _token_hash(token)))
    if s and s.revoked_at is None:
        s.revoked_at = datetime.now(timezone.utc)


_bearer = HTTPBearer(auto_error=False)


def current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> AppUser:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "请先登录")
    s = db.scalar(select(UserSession).where(UserSession.token_hash == _token_hash(cred.credentials)))
    now = datetime.now(timezone.utc)
    if s is None or s.revoked_at is not None or s.expires_at <= now or not s.user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "登录已失效，请重新登录")
    return s.user


def require(perm: str):
    def dep(user: AppUser = Depends(current_user)) -> AppUser:
        if perm not in PERMISSIONS.get(user.role, set()):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "没有权限")
        return user

    return dep
