# -*- coding: utf-8 -*-
"""门闩 HTTP 层集成测试：409 主键拒因、热切换、对账、权限。"""
from __future__ import annotations

import pytest

from db import ensure_db
from main import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MALFRAME_DATA", str(tmp_path))
    from seed import seed_data
    ensure_db()
    seed_data()
    app = create_app()
    app.testing = True
    c = app.test_client()
    tok = c.post("/api/login", json={"username": "admin", "password": "admin123"}).get_json()["token"]
    c.environ_base["HTTP_X_MALFRAME_TOKEN"] = tok
    return c


def _id(client, slug, key_field, key):
    items = client.get(f"/api/gate/view/{slug}").get_json()["items"]
    return next(i["id"] for i in items if i[key_field] == key)


def test_rollback_returns_409_with_reason_code(client):
    fid = _id(client, "frames", "frame_no", "FRM-01")
    r = client.post(f"/api/frames/{fid}/status", json={"status": "试解"})
    assert r.status_code == 409
    body = r.get_json()
    assert body["reason_code"].startswith("SEAL_GUARD_")
    assert "error" in body


def test_inflate_port_409_independent_of_frames(client):
    iid = _id(client, "inflate", "job_no", "INF-01")
    r = client.post(f"/api/inflate/{iid}/status", json={"status": "试解"})
    assert r.status_code == 409
    assert r.get_json()["reason_code"] == "SEAL_GUARD_UPSTREAM_FORMAL"


def test_release_port_409_after_seal(client):
    rid = _id(client, "releases", "rel_no", "REL-01")
    assert client.post(f"/api/releases/{rid}/status", json={"status": "已签发"}).status_code == 200
    r = client.post(f"/api/releases/{rid}/status", json={"status": "试解"})
    assert r.status_code == 409


def test_mode_switch_and_reconcile_endpoints(client):
    r = client.post("/api/gate/mode", json={"mode": "chain"})
    assert r.status_code == 200 and r.get_json()["mode"] == "chain"
    assert client.post("/api/gate/mode", json={"mode": "nope"}).status_code == 400
    rep = client.get("/api/gate/reconcile").get_json()
    assert rep["ok"] is True
    assert rep["mode_diff"] == []
    view = client.get("/api/gate/view/inflate").get_json()
    assert view["mode"] == "chain"
    inf = next(i for i in view["items"] if i["job_no"] == "INF-01")
    assert inf["seal"]["shadow_trial"] is True
    assert inf["seal"]["green"] is False


def test_observer_cannot_write_or_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("MALFRAME_DATA", str(tmp_path))
    from seed import seed_data
    ensure_db()
    seed_data()
    app = create_app()
    c = app.test_client()
    tok = c.post("/api/login", json={"username": "observer", "password": "admin123"}).get_json()["token"]
    c.environ_base["HTTP_X_MALFRAME_TOKEN"] = tok
    fid = _id(c, "frames", "frame_no", "FRM-01")
    assert c.post(f"/api/frames/{fid}/status", json={"status": "正式"}).status_code == 403
    assert c.post("/api/gate/mode", json={"mode": "chain"}).status_code == 403
    # 只读账号仍可看对账
    assert c.get("/api/gate/reconcile").status_code == 200


def test_guard_views_on_three_target_pages(client):
    for slug in ("frames", "inflate", "releases"):
        view = client.get(f"/api/gate/view/{slug}").get_json()
        assert "items" in view and "key_field" in view and "mode" in view
        for it in view["items"]:
            seal = it["seal"]
            # 试解析徽与现行徽不并写
            assert not (seal["shadow_trial"] and seal["current"])
            assert not (seal["shadow_trial"] and seal["green"])
