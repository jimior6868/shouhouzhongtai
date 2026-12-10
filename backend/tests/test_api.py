from sqlalchemy import select

from app.models import Shop
from tests.conftest import login, make_user
from tests.fake_pdd import fake_row, to_xlsx


def _shop_id(db, name="烨成图书专营店"):
    return db.scalar(select(Shop.id).where(Shop.shop_name == name))


def test_requires_login(client):
    assert client.get("/api/cases").status_code == 401
    assert client.get("/api/cases", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_wrong_password(client, db):
    make_user(db, "a1", "admin")
    r = client.post("/api/auth/login", json={"username": "a1", "password": "wrong-password"})
    assert r.status_code == 401


def test_permissions_enforced_on_backend(client, db):
    make_user(db, "viewer1", "viewer")
    h = login(client, "viewer1")
    r = client.post("/api/imports/pdd-aftersale", headers=h, data={"shop_id": _shop_id(db)},
                    files={"file": ("e.xlsx", to_xlsx([fake_row(1)]))})
    assert r.status_code == 403
    assert client.post(f"/api/shops/{_shop_id(db)}/pause", headers=h, json={"paused": True}).status_code == 403
    assert client.get("/api/audit", headers=h).status_code == 403
    assert client.get("/api/cases", headers=h).status_code == 200


def test_upload_then_browse_cases(client, db):
    make_user(db, "kf1", "aftersale")
    h = login(client, "kf1")
    sid = _shop_id(db)
    r = client.post("/api/imports/pdd-aftersale", headers=h, data={"shop_id": sid},
                    files={"file": ("e.xlsx", to_xlsx([fake_row(1), fake_row(2, 超时时间="2026-12-10 11:00:00")]))})
    assert r.status_code == 200, r.text
    assert r.json()["accepted_rows"] == 2
    page = client.get("/api/cases", headers=h, params={"shop_id": sid}).json()
    assert page["total"] == 2
    assert page["items"][0]["platform_case_no"] == "DEMO0000000002"  # 先到期的排前面
    detail = client.get(f"/api/cases/{page['items'][0]['id']}", headers=h).json()
    assert any(o["field"] == "platform_status" for o in detail["history"])
    found = client.get("/api/cases", headers=h, params={"q": "261210-000000000000001"}).json()
    assert found["total"] == 1
    shops = client.get("/api/shops", headers=h).json()
    yc = next(s for s in shops if s["id"] == sid)
    assert yc["freshness"][0]["source_type"] == "EXPORT_FILE"
    assert len(shops) == 6


def test_pause_shop_audited(client, db):
    make_user(db, "admin1", "admin")
    h = login(client, "admin1")
    sid = _shop_id(db)
    assert client.post(f"/api/shops/{sid}/pause", headers=h, json={"paused": True, "reason": "测试"}).json() == {"paused": True}
    r = client.post("/api/imports/pdd-aftersale", headers=h, data={"shop_id": sid},
                    files={"file": ("e.xlsx", to_xlsx([fake_row(1)]))})
    assert r.status_code == 422 and "紧急停止" in r.json()["detail"]
    actions = [a["action"] for a in client.get("/api/audit", headers=h).json()]
    assert "shop.pause" in actions and "auth.login" in actions


def test_logout_revokes_token(client, db):
    make_user(db, "u1", "viewer")
    h = login(client, "u1")
    assert client.post("/api/auth/logout", headers=h).status_code == 204
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_admin_creates_user_password_rule(client, db):
    make_user(db, "admin1", "admin")
    h = login(client, "admin1")
    r = client.post("/api/auth/users", headers=h, json={"username": "kf2", "display_name": "刘阳", "password": "short", "role": "aftersale"})
    assert r.status_code == 422
    r = client.post("/api/auth/users", headers=h, json={"username": "kf2", "display_name": "刘阳", "password": "long-enough-pw", "role": "aftersale"})
    assert r.status_code == 201
