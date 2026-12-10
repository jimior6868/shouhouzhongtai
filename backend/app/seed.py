"""基础数据：平台字典 + 拼多多首个试点主体的 6 家店（P0 验收已定）。可重复执行。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import audit
from .models import Platform, Shop, Subject

PLATFORMS = [
    ("pdd", "拼多多"), ("tmall", "天猫"), ("taobao", "淘宝"), ("tmcs", "猫超"),
    ("doudian", "抖店"), ("xhs", "小红书"), ("wxshop", "视频号小店"),
]

PDD_PILOT_SUBJECT = "拼多多试点主体（名称待补）"
# (店铺名, 内部代号)
PDD_PILOT_SHOPS = [
    ("烨成图书专营店", "灵山"),
    ("嗨同学图书专营店", "天门"),
    ("智库图书专营店", "黄山"),
    ("阅享时光图书专营店", "紫云"),
    ("大学霸图书专营店", "清源"),
    ("满分学霸图书专营店", "紫金"),
]


def seed(db: Session) -> dict[str, int]:
    added = {"platform": 0, "shop": 0}
    for code, name in PLATFORMS:
        if db.scalar(select(Platform).where(Platform.code == code)) is None:
            db.add(Platform(code=code, name=name))
            added["platform"] += 1
    db.flush()
    pdd = db.scalar(select(Platform).where(Platform.code == "pdd"))
    assert pdd is not None
    subj = db.scalar(select(Subject).where(Subject.name == PDD_PILOT_SUBJECT))
    if subj is None:
        subj = Subject(name=PDD_PILOT_SUBJECT, note="6 家图书专营店，主体名称待负责人补充")
        db.add(subj)
        db.flush()
    for name, code in PDD_PILOT_SHOPS:
        if db.scalar(select(Shop).where(Shop.platform_id == pdd.id, Shop.shop_name == name)) is None:
            db.add(Shop(platform_id=pdd.id, subject_id=subj.id, shop_name=name, internal_code=code,
                        scope="P1 试点"))
            added["shop"] += 1
    audit(db, actor_type="system", actor_id=None, action="seed", after=added)
    db.commit()
    return added
