# -*- coding: utf-8 -*-
"""畸形字节流对抗编解码台 · 对抗报告。"""
from __future__ import annotations
from typing import Any
from db import audit, connect, now_iso
from services.policy import validate_status


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM fight_report ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM fight_report WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", "草稿")
    data.setdefault("note", "")
    for key in ['rpt_no', 'chk_no', 'score', 'verdict']:
        if data.get(key) in (None, ""):
            raise ValueError(f"{key}不能为空")
    if "score" in data and "score" != "fixture_path":
        try:
            if data["score"] not in ("", None):
                data["score"] = float(data["score"])
        except (TypeError, ValueError):
            pass
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or "system"
    cols = ['rpt_no', 'chk_no', 'score', 'verdict', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO fight_report (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("fight_report", item_id, "create", "对抗报告写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    validate_status("fight_report", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE fight_report SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("fight_report", item_id, "status", str(old.get("status")) + " -> " + status, actor)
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
    return {"title": "对抗报告", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "reports_svc",
        "title": "对抗报告",
        "table": "fight_report",
        "summary": summarize(),
        "note": "对抗报告写口服务本工序；下游联读走 mal_gate。",
        "key_field": "rpt_no",
    }

def rpts_check_01() -> str:
    """值班核对 1：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对1|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_02() -> str:
    """值班核对 2：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对2|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_03() -> str:
    """值班核对 3：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对3|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_04() -> str:
    """值班核对 4：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对4|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_05() -> str:
    """值班核对 5：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对5|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_06() -> str:
    """值班核对 6：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对6|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_07() -> str:
    """值班核对 7：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对7|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_08() -> str:
    """值班核对 8：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对8|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_09() -> str:
    """值班核对 9：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对9|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_10() -> str:
    """值班核对 10：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对10|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_11() -> str:
    """值班核对 11：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对11|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_12() -> str:
    """值班核对 12：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对12|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_13() -> str:
    """值班核对 13：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对13|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_14() -> str:
    """值班核对 14：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对14|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_15() -> str:
    """值班核对 15：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对15|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_16() -> str:
    """值班核对 16：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对16|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_17() -> str:
    """值班核对 17：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对17|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_18() -> str:
    """值班核对 18：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对18|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_19() -> str:
    """值班核对 19：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对19|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_20() -> str:
    """值班核对 20：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对20|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_21() -> str:
    """值班核对 21：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对21|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_22() -> str:
    """值班核对 22：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对22|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_23() -> str:
    """值班核对 23：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对23|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_24() -> str:
    """值班核对 24：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对24|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def rpts_check_25() -> str:
    """值班核对 25：对抗报告与编解码链对照。"""
    s = summarize()
    return "对抗报告|核对25|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))


def rpts_bundle() -> list[str]:
    return [fn() for fn in [rpts_check_01, rpts_check_02, rpts_check_03, rpts_check_04, rpts_check_05, rpts_check_06, rpts_check_07, rpts_check_08, rpts_check_09, rpts_check_10, rpts_check_11, rpts_check_12, rpts_check_13, rpts_check_14, rpts_check_15, rpts_check_16, rpts_check_17, rpts_check_18, rpts_check_19, rpts_check_20, rpts_check_21, rpts_check_22, rpts_check_23, rpts_check_24, rpts_check_25]]

