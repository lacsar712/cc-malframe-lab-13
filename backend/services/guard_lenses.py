# -*- coding: utf-8 -*-
"""热切换双只读门闩镜头。

两套算法独立实现、互不调用，对同一批行的语义分类必须逐行一致
（见 seal_guard.mode_classification_diff）：

* chain 镜头（自下而上）：对每行沿父链向上回溯，自己闩锁或任一祖先闩锁即锁。
* seal  镜头（自上而下）：先取全链所有已闩主键，再沿外键向下传播出
  盖章闭包，行键落入闭包即锁。

两镜头只产出语义布尔位与拒因类（self/upstream），不产出措辞，
措辞与现行/发绿由 seal_guard 统一补齐，保证「同一主键只一副现行」。
"""
from __future__ import annotations

from typing import Any

from services.seal_guard import (
    CHAIN,
    REASON_SELF_FORMAL,
    REASON_UPSTREAM_FORMAL,
    TRIAL,
    _BY_TABLE,
    _is_latched,
)

# 参与双镜头一致性比对的语义字段（措辞 reason_zh 不参与）
SEMANTIC_FIELDS = (
    "latched", "is_trial", "locked", "self_formal",
    "upstream_formal", "shadow_trial", "reason_code",
)


def _blank_seal(row: dict[str, Any]) -> dict[str, Any]:
    status = str(row.get("status") or "")
    return {
        "latched": _is_latched(row),
        "is_trial": status == TRIAL,
        "locked": False,
        "self_formal": False,
        "upstream_formal": False,
        "shadow_trial": False,
        "reason_code": "",
    }


# ---------------- chain 镜头：自下而上 ----------------

def _chain_locked(conn, table: str, row: dict[str, Any]) -> tuple[bool, bool]:
    """返回 (是否锁定, 是否因上游正式而锁)。沿父链向上回溯。"""
    if _is_latched(row):
        return True, False
    cfg = _BY_TABLE[table]
    guard = 0
    cur_table, cur_row = table, row
    while cfg["parent"] and guard < len(CHAIN) + 1:
        parent_table, parent_key_col, self_fk_col = cfg["parent"]
        fk_value = cur_row.get(self_fk_col)
        if fk_value in (None, ""):
            return False, False
        prow = conn.execute(
            f"SELECT * FROM {parent_table} WHERE {parent_key_col}=? ORDER BY id DESC LIMIT 1",
            (fk_value,),
        ).fetchone()
        if prow is None:
            return False, False
        parent = dict(prow)
        if _is_latched(parent):
            return True, True
        cur_table, cur_row = parent_table, parent
        cfg = _BY_TABLE[parent_table]
        guard += 1
    return False, False


def chain_flags(conn, table: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in rows:
        row = dict(raw)
        seal = _blank_seal(row)
        locked, by_upstream = _chain_locked(conn, table, row)
        if locked:
            seal["locked"] = True
            seal["self_formal"] = not by_upstream
            seal["upstream_formal"] = by_upstream
            seal["reason_code"] = REASON_UPSTREAM_FORMAL if by_upstream else REASON_SELF_FORMAL
            seal["shadow_trial"] = seal["is_trial"]
        row["seal"] = seal
        out.append(row)
    return out


# ---------------- seal 镜头：自上而下盖章闭包 ----------------

def _sealed_closure(conn) -> dict[str, set[Any]]:
    """全链盖章闭包：每个表中处于「已盖章链」上的业务键集合（含自身盖章）。"""
    locked_keys: dict[str, set[Any]] = {c["table"]: set() for c in CHAIN}
    # 1) 种子：所有已闩行的业务键
    latched_self: dict[str, set[Any]] = {c["table"]: set() for c in CHAIN}
    for cfg in CHAIN:
        table, key_col = cfg["table"], cfg["key"]
        for r in conn.execute(f"SELECT {key_col} AS k FROM {table} WHERE COALESCE(seal_latched,0)=1"):
            locked_keys[table].add(r["k"])
            latched_self[table].add(r["k"])
    # 2) 沿链向下传播：父键锁定 -> 引用该父键的子键入闭包
    for cfg in CHAIN:
        if not cfg["parent"]:
            continue
        parent_table, _parent_key_col, self_fk_col = cfg["parent"]
        table, key_col = cfg["table"], cfg["key"]
        if not locked_keys[parent_table]:
            continue
        placeholders = ",".join("?" * len(locked_keys[parent_table]))
        sql = (
            f"SELECT DISTINCT {key_col} AS k FROM {table} "
            f"WHERE {self_fk_col} IN ({placeholders})"
        )
        for r in conn.execute(sql, tuple(locked_keys[parent_table])):
            locked_keys[table].add(r["k"])
    return locked_keys


def seal_flags(conn, table: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    closure = _sealed_closure(conn)
    key_col = _BY_TABLE[table]["key"]
    locked_set = closure[table]
    out: list[dict[str, Any]] = []
    for raw in rows:
        row = dict(raw)
        seal = _blank_seal(row)
        key = row.get(key_col)
        if _is_latched(row):
            seal.update(locked=True, self_formal=True, reason_code=REASON_SELF_FORMAL)
        elif key in locked_set:
            seal.update(locked=True, upstream_formal=True, reason_code=REASON_UPSTREAM_FORMAL)
        if seal["locked"]:
            seal["shadow_trial"] = seal["is_trial"]
        row["seal"] = seal
        out.append(row)
    return out


def base_flags(conn, mode: str, table: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if mode == "seal":
        return seal_flags(conn, table, rows)
    return chain_flags(conn, table, rows)
