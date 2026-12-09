# -*- coding: utf-8 -*-
"""章后退回拦截门闩。

唯一页态取舍（敲定后不改口）：

* 正式态 FORMAL_STATUSES = 正式 / 已封 / 已签发；试解析 = 试解。
* 行本身已正式，或链路上游已落下正式章时，禁止再把状态写成试解。
  拦截在全部写口统一生效，不只是帧解析写口。
* 同一业务键只保留一副现行页态：正式链下的试解行一律是影子试解析
  （shadow_trial），不得当现行、不得对账成可再解假绿。
* 写库走「BEGIN IMMEDIATE + 条件 UPDATE」单事务原子提交，
  两名值班抢同一正式章退回时，要么被门闩拒，要么撞并发条件，
  绝无静默双写、试解析集合绝不回涨。
"""
from __future__ import annotations

from typing import Any

from db import audit, connect, now_iso
from services.gate_switch import current_mode, current_version
from services.policy import validate_status

TRIAL = "试解"
FORMAL_STATUSES = ("正式", "已封", "已签发")
_FORMAL_RANK = {"正式": 1, "已封": 2, "已签发": 3}
_FAILURE_STATUSES = ("失败", "坏魔数", "截断", "越界")

# 拒因码（界面「主键拒因」直接展示）
REASON_SELF_FORMAL = "SEAL_GUARD_SELF_FORMAL"
REASON_UPSTREAM_FORMAL = "SEAL_GUARD_UPSTREAM_FORMAL"
REASON_WRITE_CONFLICT = "SEAL_GUARD_WRITE_CONFLICT"

# slug -> 表 / 业务键 / 父链(父表, 父键列, 本表外键列)
CHAIN: list[dict[str, Any]] = [
    {"slug": "samples", "table": "sample_inbound", "key": "sample_tag",
     "parent": None},
    {"slug": "frames", "table": "frame_parse", "key": "frame_no",
     "parent": ("sample_inbound", "sample_tag", "sample_tag")},
    {"slug": "inflate", "table": "inflate_job", "key": "job_no",
     "parent": ("frame_parse", "frame_no", "frame_no")},
    {"slug": "archives", "table": "archive_expand", "key": "arc_no",
     "parent": ("inflate_job", "job_no", "job_no")},
    {"slug": "checksums", "table": "checksum_verify", "key": "chk_no",
     "parent": ("archive_expand", "arc_no", "arc_no")},
    {"slug": "reports", "table": "fight_report", "key": "rpt_no",
     "parent": ("checksum_verify", "chk_no", "chk_no")},
    {"slug": "releases", "table": "release_sign", "key": "rel_no",
     "parent": ("fight_report", "rpt_no", "rpt_no")},
]

_BY_TABLE = {c["table"]: c for c in CHAIN}
_BY_SLUG = {c["slug"]: c for c in CHAIN}


class RollbackBlocked(ValueError):
    """章后退回试解析被门闩拦截（或同键并发抢写失败）。"""

    def __init__(self, reason_code: str, message: str, table: str = "", key: Any = None):
        super().__init__(message)
        self.reason_code = reason_code
        self.message = message
        self.table = table
        self.key = key

    def payload(self) -> dict[str, str]:
        return {"error": self.message, "reason_code": self.reason_code}


def table_of(slug_or_table: str) -> dict[str, Any]:
    if slug_or_table in _BY_TABLE:
        return _BY_TABLE[slug_or_table]
    if slug_or_table in _BY_SLUG:
        return _BY_SLUG[slug_or_table]
    raise KeyError(f"未知工序: {slug_or_table}")


def _is_formal(status: Any) -> bool:
    return str(status or "") in FORMAL_STATUSES


def _is_latched(row: dict[str, Any]) -> bool:
    # 不可逆盖章闩锁：曾经正式即永久锁定，与当前是否仍显示正式无关
    return bool(row.get("seal_latched"))


def _latched_ancestor(conn, table: str, row: dict[str, Any]) -> dict[str, Any] | None:
    """沿父链找第一个已落不可逆盖章闩锁的上游行。"""
    cfg = _BY_TABLE.get(table)
    if not cfg or not cfg["parent"]:
        return None
    guard = 0
    cur_table, cur_row = table, row
    while cfg and cfg["parent"] and guard < len(CHAIN) + 1:
        parent_table, parent_key_col, self_fk_col = cfg["parent"]
        fk_value = cur_row.get(self_fk_col)
        if fk_value in (None, ""):
            return None
        parent_cfg = _BY_TABLE[parent_table]
        prow = conn.execute(
            f"SELECT * FROM {parent_table} WHERE {parent_key_col}=? ORDER BY id DESC LIMIT 1",
            (fk_value,),
        ).fetchone()
        if prow is None:
            return None
        pdict = dict(prow)
        if _is_latched(pdict):
            return {
                "table": parent_table,
                "key": pdict.get(parent_cfg["key"]),
                "status": pdict.get("status"),
            }
        cur_table, cur_row = parent_table, pdict
        cfg = parent_cfg
        guard += 1
    return None


def _lock_reason(conn, table: str, row: dict[str, Any]) -> dict[str, Any] | None:
    """返回该行的退回禁令；无禁令返回 None。以不可逆闩锁为准。"""
    status = str(row.get("status") or "")
    key = row.get(_BY_TABLE[table]["key"])
    if _is_latched(row):
        return {
            "reason_code": REASON_SELF_FORMAL,
            "reason_zh": (
                f"本键 {key} 盖章闩锁已置位（当前 {status}），正式章不可逆，禁止退回试解析"
            ),
            "self_formal": True,
            "upstream_formal": False,
        }
    ancestor = _latched_ancestor(conn, table, row)
    if ancestor:
        return {
            "reason_code": REASON_UPSTREAM_FORMAL,
            "reason_zh": (
                f"上游 {ancestor['table']} 正式章已落下"
                f"（{ancestor['key']}={ancestor['status']}），章后禁止退回试解析"
            ),
            "self_formal": False,
            "upstream_formal": True,
        }
    return None


def guarded_update_status(table: str, item_id: int, new_status: str, actor: str) -> dict[str, Any]:
    """所有工序统一的状态写口：章后退回试解析一律拒绝，且并发安全。"""
    if not new_status:
        raise ValueError("状态不能为空")
    validate_status(table, new_status)
    key_col = _BY_TABLE[table]["key"]
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        if row is None:
            raise ValueError("记录不存在")
        old = dict(row)
        old_status = str(old.get("status") or "")
        key = old.get(key_col)

        if new_status == TRIAL:
            ban = _lock_reason(conn, table, old)
            if ban is not None:
                conn.rollback()
                # 独立连接记录拦截留痕，便于事后核查争用（不依赖被回滚的事务）
                audit(table, item_id, "seal_blocked",
                      f"{ban['reason_code']}|{old_status}->{new_status}|key={key}", actor)
                raise RollbackBlocked(ban["reason_code"], ban["reason_zh"], table, key)

        # 进入正式态即落不可逆闩锁；闩锁一旦置位，任何后续写都不得清零
        new_latched = 1 if (bool(old.get("seal_latched")) or _is_formal(new_status)) else 0

        # 条件 UPDATE：只有库内现状仍是读到的旧态才允许落库，
        # 并发抢写时 rowcount=0，绝不静默覆盖、绝不双写。
        cur = conn.execute(
            f"UPDATE {table} SET status=?, seal_latched=?, updated_at=? "
            "WHERE id=? AND status=? AND COALESCE(seal_latched,0)=?",
            (new_status, new_latched, now_iso(), item_id, old_status, int(bool(old.get("seal_latched")))),
        )
        if cur.rowcount != 1:
            conn.rollback()
            audit(table, item_id, "seal_blocked",
                  f"{REASON_WRITE_CONFLICT}|{old_status}->{new_status}|key={key}", actor)
            raise RollbackBlocked(
                REASON_WRITE_CONFLICT,
                f"同键 {key} 被另一值班并发推进，本次写口作废，请刷新后重试",
                table,
                key,
            )
        conn.execute(
            "INSERT INTO audit_log(table_name, row_id, action, detail, actor, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (table, item_id, "status", f"{old_status} -> {new_status}", actor, now_iso()),
        )
        conn.commit()
        fresh = conn.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
    item = dict(fresh)
    return item


def _lock_reason_zh(ban_code: str, table: str, row: dict[str, Any], conn) -> str:
    key = row.get(_BY_TABLE[table]["key"])
    status = str(row.get("status") or "")
    if ban_code == REASON_SELF_FORMAL:
        return f"本键 {key} 盖章闩锁已置位（当前 {status}），正式章不可逆，禁止退回试解析"
    ancestor = _latched_ancestor(conn, table, row)
    if ancestor:
        return (
            f"上游 {ancestor['table']} 正式章已落下"
            f"（{ancestor['key']}={ancestor['status']}），章后禁止退回试解析"
        )
    return "章后禁止退回试解析"


def _classify_rows(conn, table: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """给行打章后门闩视图，并在每个业务键内只选一副现行态。

    读侧语义来自当前热切换模式对应的独立镜头（guard_lenses），
    seal/chain 两镜头算法独立、结果须逐行一致。
    """
    from services import guard_lenses

    cfg = _BY_TABLE[table]
    key_col = cfg["key"]
    mode = current_mode()
    version = current_version()

    # 独立镜头产出语义布尔位（locked/shadow/self/upstream/reason_code 等）
    decorated = guard_lenses.base_flags(conn, mode, table, rows)
    for row in decorated:
        seal = row["seal"]
        # 统一补模式/版本与中文措辞（措辞不参与双镜头比对）
        seal["mode"] = mode
        seal["version"] = version
        seal["reason_zh"] = (
            _lock_reason_zh(seal["reason_code"], table, row, conn)
            if seal["reason_code"] else ""
        )
        seal["current"] = False
        seal["green"] = False

    # 同一业务键只留一副现行页态
    groups: dict[Any, list[dict[str, Any]]] = {}
    for row in decorated:
        groups.setdefault(row.get(key_col), []).append(row)
    for key, peers in groups.items():
        # 现行只在非影子（可见）行里挑；全键皆影子时该键没有现行页态。
        visible = [r for r in peers if not r["seal"]["shadow_trial"]]
        if not visible:
            for r in peers:
                r["seal"]["current"] = False
                r["seal"]["green"] = False
            continue
        formal_peers = [r for r in visible if _is_latched(r)]
        if formal_peers:
            winner = max(formal_peers, key=lambda r: (_FORMAL_RANK.get(str(r["status"]), 0), r.get("id", 0)))
        else:
            winner = max(visible, key=lambda r: r.get("id", 0))
        winner["seal"]["current"] = True
        for r in peers:
            st = str(r.get("status") or "")
            # 影子试解析永不发绿；失败态不绿；只有现行且健康才绿
            r["seal"]["green"] = (
                r["seal"]["current"]
                and not r["seal"]["shadow_trial"]
                and st not in _FAILURE_STATUSES
            )
    return decorated


def guarded_list(table: str, limit: int = 200) -> dict[str, Any]:
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(
            f"SELECT * FROM {table} ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()]
        items = _classify_rows(conn, table, rows)
    return {
        "table": table,
        "key_field": _BY_TABLE[table]["key"],
        "mode": current_mode(),
        "version": current_version(),
        "items": items,
    }


def trial_digest() -> dict[str, Any]:
    """当前全链试解析集合指纹：压测前后必须一致（拦截有效则零回涨）。"""
    out: dict[str, Any] = {}
    with connect() as conn:
        for cfg in CHAIN:
            table, key_col = cfg["table"], cfg["key"]
            rows = conn.execute(
                f"SELECT id, {key_col} AS k, status FROM {table} WHERE status=? ORDER BY id",
                (TRIAL,),
            ).fetchall()
            out[table] = [{"id": r["id"], "key": r["k"]} for r in rows]
    out["_total"] = sum(len(v) for v in out.values() if isinstance(v, list))
    return out


def reconcile() -> dict[str, Any]:
    """盖章主行 vs 帧解析边 vs 解压进度边对账。

    硬失败：影子试解析被当现行 / 两种热切换模式分类不一致 / 同键多副现行。
    告警：正式链下存在被锁定的影子试解析（不得当现行、不得发绿）。
    """
    hard_failures: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    edge_report: list[dict[str, Any]] = []

    with connect() as conn:
        views: dict[str, list[dict[str, Any]]] = {}
        for cfg in CHAIN:
            table = cfg["table"]
            rows = [dict(r) for r in conn.execute(
                f"SELECT * FROM {table} ORDER BY id"
            ).fetchall()]
            views[table] = _classify_rows(conn, table, rows)

        # 1) 全局不变量：影子不现行、不发绿、试解析徽与现行徽不并写
        for table, items in views.items():
            current_keys: set[Any] = set()
            key_col = _BY_TABLE[table]["key"]
            for r in items:
                seal = r["seal"]
                if seal["shadow_trial"] and seal["current"]:
                    hard_failures.append({
                        "table": table, "id": r.get("id"), "key": r.get(key_col),
                        "code": "SHADOW_AS_CURRENT",
                        "text": "章后影子试解析被当成现行页态",
                    })
                if seal["shadow_trial"] and seal["green"]:
                    hard_failures.append({
                        "table": table, "id": r.get("id"), "key": r.get(key_col),
                        "code": "SHADOW_FAKE_GREEN",
                        "text": "章后影子试解析被对账成可再解假绿",
                    })
                if seal["current"]:
                    k = r.get(key_col)
                    if k in current_keys:
                        hard_failures.append({
                            "table": table, "key": k,
                            "code": "DUAL_CURRENT",
                            "text": "同一业务键出现两副现行页态",
                        })
                    current_keys.add(k)
                if seal["shadow_trial"]:
                    warnings.append({
                        "table": table, "id": r.get("id"), "key": r.get(key_col),
                        "code": seal["reason_code"],
                        "text": seal["reason_zh"],
                    })

        # 2) 盖章主行 → 帧解析边 / 解压进度边逐链对账
        for rel in views["release_sign"]:
            if not _is_latched(rel):
                continue
            rpt_no = rel.get("rpt_no")
            rpt = _latest(views["fight_report"], "rpt_no", rpt_no)
            chk = _latest(views["checksum_verify"], "chk_no", rpt.get("chk_no") if rpt else None)
            arc = _latest(views["archive_expand"], "arc_no", chk.get("arc_no") if chk else None)
            inf = _latest(views["inflate_job"], "job_no", arc.get("job_no") if arc else None)
            frm = _latest(views["frame_parse"], "frame_no", inf.get("frame_no") if inf else None)
            edges = {"release": rel, "frame": frm, "inflate": inf}
            for edge_name, row in edges.items():
                if not row:
                    hard_failures.append({
                        "table": "release_sign", "id": rel.get("id"), "key": rel.get("rel_no"),
                        "code": "CHAIN_EDGE_MISSING",
                        "text": f"盖章主行 {rel.get('rel_no')} 缺 {edge_name} 边",
                    })
                    continue
                seal = row["seal"]
                edge_report.append({
                    "rel_no": rel.get("rel_no"),
                    "edge": edge_name,
                    "key": _edge_key(edge_name, row),
                    "status": row.get("status"),
                    "current": seal["current"],
                    "shadow_trial": seal["shadow_trial"],
                    "green": seal["green"],
                    "reason_code": seal["reason_code"],
                })
                # 影子边被正确锁定（非现行、非绿）属正常拦截态 -> 告警；
                # 若影子竟被当现行/发绿，已在上面全局不变量里记为硬失败。
                if seal["shadow_trial"]:
                    warnings.append({
                        "table": "release_sign", "id": rel.get("id"), "key": rel.get("rel_no"),
                        "code": "SEALED_CHAIN_SHADOW_EDGE",
                        "text": (
                            f"盖章主行 {rel.get('rel_no')} 的 {edge_name} 边是章后影子试解析，"
                            "已锁定非现行、不发绿、不可再解"
                        ),
                    })

        # 3) 正式帧 → 解压边对账（帧解析/解压两侧页态必须一致）
        for frm in views["frame_parse"]:
            if not _is_latched(frm):
                continue
            infs = [r for r in views["inflate_job"] if r.get("frame_no") == frm.get("frame_no")]
            for inf in infs:
                if inf["seal"]["shadow_trial"]:
                    warnings.append({
                        "table": "inflate_job", "id": inf.get("id"), "key": inf.get("job_no"),
                        "code": inf["seal"]["reason_code"],
                        "text": (
                            f"正式帧 {frm.get('frame_no')} 挂着章后试解析 {inf.get('job_no')}，"
                            "解压进度边锁定为影子，不发绿、不可再解"
                        ),
                    })
                edge_report.append({
                    "rel_no": None,
                    "edge": "frame->inflate",
                    "key": inf.get("job_no"),
                    "status": inf.get("status"),
                    "current": inf["seal"]["current"],
                    "shadow_trial": inf["seal"]["shadow_trial"],
                    "green": inf["seal"]["green"],
                    "reason_code": inf["seal"]["reason_code"],
                })

    return {
        "ok": not hard_failures,
        "mode": current_mode(),
        "version": current_version(),
        "hard_failures": hard_failures,
        "warnings": warnings,
        "edges": edge_report,
        "trial_digest": trial_digest(),
        "checked_at": now_iso(),
    }


def _edge_key(edge_name: str, row: dict[str, Any]) -> Any:
    table = {"release": "release_sign", "frame": "frame_parse", "inflate": "inflate_job"}[edge_name]
    return row.get(_BY_TABLE[table]["key"])


def _latest(rows: list[dict[str, Any]], key_col: str, key: Any) -> dict[str, Any] | None:
    if key is None:
        return None
    matches = [r for r in rows if r.get(key_col) == key]
    if not matches:
        return None
    return max(matches, key=lambda r: r.get("id", 0))


def mode_classification_diff() -> list[dict[str, Any]]:
    """热切换双门闩对账：直接比对 seal/chain 两个独立镜头。

    不切换全局模式、无副作用；逐行比对语义字段（不含措辞/模式版本）。
    """
    from services import guard_lenses

    diffs: list[dict[str, Any]] = []
    fields = guard_lenses.SEMANTIC_FIELDS
    with connect() as conn:
        for cfg in CHAIN:
            table = cfg["table"]
            rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall()]
            chain_view = {int(r["id"]): r["seal"] for r in guard_lenses.chain_flags(conn, table, rows)}
            seal_view = {int(r["id"]): r["seal"] for r in guard_lenses.seal_flags(conn, table, rows)}
            if set(chain_view) != set(seal_view):
                diffs.append({"table": table, "code": "MODE_ROW_SET_DIFF", "text": "热切换两侧行集合不一致"})
                continue
            for rid in chain_view:
                a = {k: chain_view[rid][k] for k in fields}
                b = {k: seal_view[rid][k] for k in fields}
                if a != b:
                    diffs.append({
                        "table": table, "id": rid, "code": "MODE_CLASSIFY_DIFF",
                        "text": f"热切换两侧页态分类不一致 chain={a} seal={b}",
                    })
    return diffs
