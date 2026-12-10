from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import AppUser, Role
from ..security import (
    PERMISSIONS,
    _bearer,
    current_user,
    hash_password,
    issue_session,
    require,
    revoke_session,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["登录"])


class LoginIn(BaseModel):
    username: str
    password: str


class LoginOut(BaseModel):
    token: str
    display_name: str
    role: Role


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> LoginOut:
    user = db.scalar(select(AppUser).where(AppUser.username == body.username))
    if user is None or not user.active or not verify_password(user.password_hash, body.password):
        audit(db, actor_type="user", actor_id=body.username[:64], action="auth.login", result="failed")
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户名或密码不对")
    token = issue_session(db, user)
    audit(db, actor_type="user", actor_id=user.id, action="auth.login")
    db.commit()
    return LoginOut(token=token, display_name=user.display_name, role=user.role)


@router.post("/logout", status_code=204)
def logout(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
    user: AppUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> None:
    assert cred is not None
    revoke_session(db, cred.credentials)
    audit(db, actor_type="user", actor_id=user.id, action="auth.logout")
    db.commit()


class MeOut(BaseModel):
    username: str
    display_name: str
    role: Role
    permissions: list[str]


@router.get("/me", response_model=MeOut)
def me(user: AppUser = Depends(current_user)) -> MeOut:
    return MeOut(username=user.username, display_name=user.display_name, role=user.role,
                 permissions=sorted(PERMISSIONS[user.role]))


class UserIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=1, max_length=64)
    password: str
    role: Role


@router.post("/users", status_code=201)
def create_user(body: UserIn, admin: AppUser = Depends(require("user:write")),
                db: Session = Depends(get_db)) -> dict[str, int]:
    if db.scalar(select(AppUser).where(AppUser.username == body.username)):
        raise HTTPException(409, "用户名已存在")
    try:
        pw = hash_password(body.password)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    u = AppUser(username=body.username, display_name=body.display_name, password_hash=pw, role=body.role)
    db.add(u)
    db.flush()
    audit(db, actor_type="user", actor_id=admin.id, action="user.create", object_type="app_user",
          object_id=u.id, after={"username": u.username, "role": u.role.value})
    db.commit()
    return {"id": u.id}
