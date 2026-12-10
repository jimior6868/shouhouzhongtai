"""命令行工具：python -m app.cli <命令>

  seed                     写入平台字典和拼多多试点 6 家店
  create-user              新建员工账号（密码在终端里输入，不显示、不记录）
"""
from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from .audit import audit
from .db import session_factory
from .models import AppUser, Role
from .security import hash_password
from .seed import seed


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    cu = sub.add_parser("create-user")
    cu.add_argument("--username", required=True)
    cu.add_argument("--name", required=True, help="显示名，例如 楠木")
    cu.add_argument("--role", choices=[r.value for r in Role], default="admin")
    args = p.parse_args(argv)

    with session_factory()() as db:
        if args.cmd == "seed":
            print("已写入：", seed(db))
            return 0
        if args.cmd == "create-user":
            if db.scalar(select(AppUser).where(AppUser.username == args.username)):
                print("用户名已存在", file=sys.stderr)
                return 1
            pw = getpass.getpass("设置密码（至少 10 位）：")
            if pw != getpass.getpass("再输一次："):
                print("两次输入不一致", file=sys.stderr)
                return 1
            try:
                ph = hash_password(pw)
            except ValueError as e:
                print(e, file=sys.stderr)
                return 1
            u = AppUser(username=args.username, display_name=args.name, password_hash=ph, role=Role(args.role))
            db.add(u)
            db.flush()
            audit(db, actor_type="system", actor_id=None, action="user.create", object_type="app_user",
                  object_id=u.id, after={"username": u.username, "role": u.role.value})
            db.commit()
            print(f"已创建 {args.username}（{args.role}）")
            return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
