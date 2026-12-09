# -*- coding: utf-8 -*-
"""章后退回试解析门闩测试。

覆盖需求点：
* 失败测甲：试解析行已回写而章仍在 —— 帧解析写口必须拒，试解析集合零回涨。
* 失败测乙：解压进度把非法退回对账成可再解假绿 —— 解压边锁定、不发绿。
* 争用失败测：两名值班对同一正式章抢退回试解析 —— 至多一次生效，绝不双写。
* 假绿三分：盖章(release_sign)、帧解析(frame_parse)、解压(inflate_job)各自的章后退回都红。
* 只挡帧解析写口时，解压假绿仍须红（解压写口独立受门闩约束）。
* 在线热切换压测：零异常、零非法退回、试解析集合零回涨，seal/chain 两模式分类逐行一致。
* 账实：盖章主行与帧解析边、解压进度边对账一致，章后影子试解析不得当现行。
"""
from __future__ import annotations

import threading

import pytest

from db import connect, ensure_db
from services import frames_svc, inflate_svc, releases_svc, seal_guard, gate_switch, samples_svc
from services.seal_guard import RollbackBlocked


@pytest.fixture()
def db_env(tmp_path, monkeypatch):
    monkeypatch.setenv("MALFRAME_DATA", str(tmp_path))
    from seed import seed_data
    ensure_db()
    seed_data()
    gate_switch.switch_mode("seal", "test-reset")
    yield tmp_path


def _id(table: str, key_col: str, key: str) -> int:
    with connect() as conn:
        return int(conn.execute(
            f"SELECT id FROM {table} WHERE {key_col}=?", (key,)
        ).fetchone()["id"])


def _trial_total() -> int:
    return int(seal_guard.trial_digest()["_total"])


# ---------- 基础拦截 ----------

def test_formal_frame_cannot_rollback_to_trial(db_env):
    """失败测甲：正式帧退回试解被写口拒绝，试解析集合不回涨。"""
    fid = _id("frame_parse", "frame_no", "FRM-01")
    before = _trial_total()
    with pytest.raises(RollbackBlocked) as ei:
        frames_svc.update_status(fid, "试解", "dispatcher-a")
    assert ei.value.reason_code == seal_guard.REASON_SELF_FORMAL
    # 库里状态未被改动
    with connect() as conn:
        st = conn.execute("SELECT status FROM frame_parse WHERE id=?", (fid,)).fetchone()["status"]
    assert st == "正式"
    assert _trial_total() == before


def test_latch_is_irreversible_through_other_status(db_env):
    """正式 -> 已完成 -> 试解 的绕行路径仍被不可逆闩锁封死。"""
    fid = _id("frame_parse", "frame_no", "FRM-01")
    frames_svc.update_status(fid, "已完成", "a")
    with pytest.raises(RollbackBlocked) as ei:
        frames_svc.update_status(fid, "试解", "a")
    assert ei.value.reason_code == seal_guard.REASON_SELF_FORMAL
    with connect() as conn:
        assert conn.execute(
            "SELECT seal_latched FROM frame_parse WHERE id=?", (fid,)
        ).fetchone()["seal_latched"] == 1


def test_upstream_formal_seals_downstream_trial_write(db_env):
    """上游正式章落下后，下游（解压）再写试解被拒（上游拒因）。"""
    iid = _id("inflate_job", "job_no", "INF-01")
    before = _trial_total()
    with pytest.raises(RollbackBlocked) as ei:
        inflate_svc.update_status(iid, "试解", "a")
    assert ei.value.reason_code == seal_guard.REASON_UPSTREAM_FORMAL
    assert _trial_total() == before


def test_draft_to_trial_allowed_before_seal(db_env):
    """未盖章的草稿行允许进入试解（门闩不误伤正常推进）。"""
    # SMP-DRAFT 是草稿、未闩锁
    sid = _id("sample_inbound", "sample_tag", "SMP-DRAFT")
    out = samples_svc.update_status(sid, "试解", "a")
    assert out["status"] == "试解"


def test_legal_advance_still_works(db_env):
    fid = _id("frame_parse", "frame_no", "FRM-01")
    out = frames_svc.update_status(fid, "已完成", "a")
    assert out["status"] == "已完成"


# ---------- 失败测乙：解压假绿 ----------

def test_inflate_shadow_trial_never_green(db_env):
    """失败测乙：解压进度边的章后试解析是影子，不现行、不发绿。"""
    view = seal_guard.guarded_list("inflate_job")
    inf = next(i for i in view["items"] if i["job_no"] == "INF-01")
    assert inf["seal"]["locked"] is True
    assert inf["seal"]["shadow_trial"] is True
    assert inf["seal"]["current"] is False
    assert inf["seal"]["green"] is False


def test_inflate_write_port_independently_blocks(db_env):
    """只挡帧解析写口时，解压假绿仍须红：解压写口独立拦截，不依赖帧侧。"""
    iid = _id("inflate_job", "job_no", "INF-01")
    # 即使帧解析侧完全不参与，直接对解压写口发起退回也被拒
    with pytest.raises(RollbackBlocked):
        inflate_svc.update_status(iid, "试解", "a")
    report = seal_guard.reconcile()
    assert report["ok"] is True
    # 解压影子边出现在告警里，但绝不产生假绿硬失败
    infl_edges = [e for e in report["edges"] if e["edge"] in ("inflate", "frame->inflate")]
    assert infl_edges and all(e["green"] is False for e in infl_edges)


# ---------- 假绿三分：盖章 / 帧解析 / 解压 ----------

@pytest.mark.parametrize("svc,table,key_col,key", [
    (releases_svc, "release_sign", "rel_no", "REL-01"),
    (frames_svc, "frame_parse", "frame_no", "FRM-01"),
    (inflate_svc, "inflate_job", "job_no", "INF-01"),
])
def test_rollback_blocked_across_three_ports(db_env, svc, table, key_col, key):
    """假绿分属盖章、帧解析、解压：三个写口的章后退回全部拒绝。"""
    rid = _id(table, key_col, key)
    # releases REL-01 当前是草稿，先把它推进到正式以盖章
    if table == "release_sign":
        svc.update_status(rid, "正式", "sealer")
    before = _trial_total()
    with pytest.raises(RollbackBlocked):
        svc.update_status(rid, "试解", "a")
    assert _trial_total() == before


# ---------- 争用：两名值班抢同一正式章退回 ----------

def test_concurrent_rollback_race_no_double_write(db_env):
    """争用失败测：两名值班并发对同一正式帧抢退回试解，零双写、集合零回涨。"""
    fid = _id("frame_parse", "frame_no", "FRM-01")
    before = _trial_total()
    results: list[Exception | str] = []

    def attempt(actor: str) -> None:
        try:
            frames_svc.update_status(fid, "试解", actor)
            results.append("OK")
        except RollbackBlocked as e:
            results.append(e)
        except Exception as e:  # pragma: no cover - 压测不允许出现未预期异常
            results.append(e)

    t1 = threading.Thread(target=attempt, args=("duty-1",))
    t2 = threading.Thread(target=attempt, args=("duty-2",))
    t1.start(); t2.start(); t1.join(); t2.join()

    # 没有任何一次成功写回试解
    assert "OK" not in results
    assert all(isinstance(r, RollbackBlocked) for r in results)
    with connect() as conn:
        st = conn.execute("SELECT status FROM frame_parse WHERE id=?", (fid,)).fetchone()["status"]
    assert st == "正式"
    assert _trial_total() == before


def test_concurrent_mixed_advance_and_rollback(db_env):
    """一名值班合法推进、另一名抢退回：推进最多一次成功，退回永不成功。"""
    fid = _id("frame_parse", "frame_no", "FRM-01")
    outcomes: dict[str, str] = {}

    def rollback() -> None:
        try:
            frames_svc.update_status(fid, "试解", "duty-rollback")
            outcomes["rollback"] = "OK"
        except RollbackBlocked:
            outcomes["rollback"] = "blocked"

    def advance() -> None:
        try:
            frames_svc.update_status(fid, "已封", "duty-advance")
            outcomes["advance"] = "OK"
        except RollbackBlocked:
            outcomes["advance"] = "conflict"

    t1 = threading.Thread(target=rollback)
    t2 = threading.Thread(target=advance)
    t1.start(); t2.start(); t1.join(); t2.join()

    assert outcomes["rollback"] == "blocked"
    with connect() as conn:
        st = conn.execute("SELECT status FROM frame_parse WHERE id=?", (fid,)).fetchone()["status"]
    assert st != "试解"


# ---------- 热切换压测 ----------

def test_hot_switch_stress_zero_failure(db_env):
    """在线热切换压测：切换与并发只读/拦截并行，零异常、零非法退回、试解析集合零回涨。"""
    fid = _id("frame_parse", "frame_no", "FRM-01")
    iid = _id("inflate_job", "job_no", "INF-01")
    digest_before = seal_guard.trial_digest()
    errors: list[Exception] = []
    stop = threading.Event()

    def switcher() -> None:
        try:
            for i in range(60):
                gate_switch.switch_mode(gate_switch.MODES[i % 2], "stress")
        except Exception as e:  # pragma: no cover
            errors.append(e)
        finally:
            stop.set()

    def reader() -> None:
        try:
            while not stop.is_set():
                seal_guard.guarded_list("frame_parse")
                seal_guard.guarded_list("inflate_job")
                seal_guard.reconcile()
        except Exception as e:  # pragma: no cover
            errors.append(e)

    def attacker() -> None:
        try:
            while not stop.is_set():
                for svc, rid in ((frames_svc, fid), (inflate_svc, iid)):
                    try:
                        svc.update_status(rid, "试解", "stress")
                    except RollbackBlocked:
                        pass
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [
        threading.Thread(target=switcher),
        threading.Thread(target=reader),
        threading.Thread(target=reader),
        threading.Thread(target=attacker),
        threading.Thread(target=attacker),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)

    assert not errors, f"热切换压测出现异常: {errors!r}"
    # 试解析集合指纹前后完全一致（零回涨）
    assert seal_guard.trial_digest() == digest_before
    # 两种模式分类逐行一致
    assert seal_guard.mode_classification_diff() == []


def test_switch_is_atomic_and_monotonic(db_env):
    v0 = gate_switch.current_version()
    st = gate_switch.switch_mode("chain", "t")
    assert st["mode"] == "chain" and st["version"] == v0 + 1
    # 切到相同模式不推进版本
    same = gate_switch.switch_mode("chain", "t")
    assert same["version"] == st["version"]
    snap = gate_switch.snapshot()
    assert snap["mode"] == "chain" and "write_guard" in snap


# ---------- 账实对账 ----------

def test_reconcile_flags_shadow_and_keeps_single_current(db_env):
    report = seal_guard.reconcile()
    # 种子数据下无硬失败：影子未被当现行、无假绿、同键唯一现行
    assert report["ok"] is True
    # INF-01 是章后影子试解析，应在告警中体现
    assert any(w["key"] == "INF-01" for w in report["warnings"])
    view = seal_guard.guarded_list("inflate_job")
    for key in {i["job_no"] for i in view["items"]}:
        currents = [i for i in view["items"] if i["job_no"] == key and i["seal"]["current"]]
        assert len(currents) <= 1


def test_sealed_release_chain_edges_never_shadow_green(db_env):
    """盖章主行 → 帧/解压边对账：正式盖章链上不允许影子假绿。"""
    rid = _id("release_sign", "rel_no", "REL-01")
    releases_svc.update_status(rid, "已签发", "sealer")
    report = seal_guard.reconcile()
    assert report["ok"] is True
    rel_edges = [e for e in report["edges"] if e.get("rel_no") == "REL-01"]
    assert rel_edges, "盖章主行必须产出帧边/解压边对账记录"
    for e in rel_edges:
        assert e["green"] is False or e["shadow_trial"] is False
        if e["shadow_trial"]:
            assert e["green"] is False


def test_trial_and_current_badges_never_co_written(db_env):
    """试解析徽与现行徽禁并写：任何行不可能同时 is_trial+shadow 又 current。"""
    for table in ("frame_parse", "inflate_job", "release_sign"):
        for item in seal_guard.guarded_list(table, limit=500)["items"]:
            seal = item["seal"]
            if seal["shadow_trial"]:
                assert seal["current"] is False
                assert seal["green"] is False


def test_direct_sql_cannot_clear_latch(db_env):
    """数据库触发器兜底：绕过应用层直接清闩被 ABORT（RAISE 归类为 IntegrityError）。"""
    fid = _id("frame_parse", "frame_no", "FRM-01")
    import sqlite3
    with pytest.raises(sqlite3.DatabaseError):
        with connect() as conn:
            conn.execute("UPDATE frame_parse SET seal_latched=0 WHERE id=?", (fid,))
            conn.commit()
