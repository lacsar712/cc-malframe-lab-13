# -*- coding: utf-8 -*-
"""畸形字节流对抗编解码台 · 校验和核验。"""
from __future__ import annotations
from typing import Any
from db import audit, connect, now_iso
from services.policy import validate_status


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM checksum_verify ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM checksum_verify WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", "草稿")
    data.setdefault("note", "")
    for key in ['chk_no', 'arc_no', 'algo', 'got_hex']:
        if data.get(key) in (None, ""):
            raise ValueError(f"{key}不能为空")
    if "algo" in data and "algo" != "fixture_path":
        try:
            if data["algo"] not in ("", None):
                data["algo"] = float(data["algo"])
        except (TypeError, ValueError):
            pass
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or "system"
    cols = ['chk_no', 'arc_no', 'algo', 'got_hex', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO checksum_verify (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("checksum_verify", item_id, "create", "校验和核验写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    validate_status("checksum_verify", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE checksum_verify SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("checksum_verify", item_id, "status", str(old.get("status")) + " -> " + status, actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("记录不存在")
    return item


def summarize() -> dict[str, Any]:
    rows = list_items(500)
    by: dict[str, int] = {}
    for r in rows:
        st = str(r.get("status") or "未知")
        by[st] = by.get(st, 0) + 1
    return {"title": "校验和核验", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "checksums_svc",
        "title": "校验和核验",
        "table": "checksum_verify",
        "summary": summarize(),
        "note": "校验和核验写口服务本工序；下游联读走 mal_gate。",
        "key_field": "chk_no",
    }

def chks_check_01() -> str:
    """值班核对 1：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对1|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_02() -> str:
    """值班核对 2：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对2|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_03() -> str:
    """值班核对 3：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对3|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_04() -> str:
    """值班核对 4：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对4|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_05() -> str:
    """值班核对 5：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对5|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_06() -> str:
    """值班核对 6：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对6|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_07() -> str:
    """值班核对 7：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对7|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_08() -> str:
    """值班核对 8：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对8|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_09() -> str:
    """值班核对 9：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对9|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_10() -> str:
    """值班核对 10：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对10|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_11() -> str:
    """值班核对 11：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对11|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_12() -> str:
    """值班核对 12：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对12|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_13() -> str:
    """值班核对 13：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对13|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_14() -> str:
    """值班核对 14：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对14|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_15() -> str:
    """值班核对 15：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对15|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_16() -> str:
    """值班核对 16：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对16|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_17() -> str:
    """值班核对 17：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对17|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_18() -> str:
    """值班核对 18：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对18|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_19() -> str:
    """值班核对 19：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对19|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_20() -> str:
    """值班核对 20：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对20|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_21() -> str:
    """值班核对 21：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对21|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_22() -> str:
    """值班核对 22：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对22|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_23() -> str:
    """值班核对 23：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对23|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_24() -> str:
    """值班核对 24：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对24|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def chks_check_25() -> str:
    """值班核对 25：校验和核验与编解码链对照。"""
    s = summarize()
    return "校验和核验|核对25|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))


def chks_bundle() -> list[str]:
    return [fn() for fn in [chks_check_01, chks_check_02, chks_check_03, chks_check_04, chks_check_05, chks_check_06, chks_check_07, chks_check_08, chks_check_09, chks_check_10, chks_check_11, chks_check_12, chks_check_13, chks_check_14, chks_check_15, chks_check_16, chks_check_17, chks_check_18, chks_check_19, chks_check_20, chks_check_21, chks_check_22, chks_check_23, chks_check_24, chks_check_25]]

