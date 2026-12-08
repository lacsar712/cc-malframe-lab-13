# -*- coding: utf-8 -*-
"""畸形字节流对抗编解码台 · 魔数与帧解析。"""
from __future__ import annotations
from typing import Any
from db import audit, connect, now_iso
from services.policy import validate_status


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM frame_parse ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM frame_parse WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", "草稿")
    data.setdefault("note", "")
    for key in ['frame_no', 'sample_tag', 'magic_hex', 'payload_len']:
        if data.get(key) in (None, ""):
            raise ValueError(f"{key}不能为空")
    if "magic_hex" in data and "magic_hex" != "fixture_path":
        try:
            if data["magic_hex"] not in ("", None):
                data["magic_hex"] = float(data["magic_hex"])
        except (TypeError, ValueError):
            pass
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or "system"
    cols = ['frame_no', 'sample_tag', 'magic_hex', 'payload_len', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO frame_parse (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("frame_parse", item_id, "create", "魔数与帧解析写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    validate_status("frame_parse", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE frame_parse SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("frame_parse", item_id, "status", str(old.get("status")) + " -> " + status, actor)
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
    return {"title": "魔数与帧解析", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "frames_svc",
        "title": "魔数与帧解析",
        "table": "frame_parse",
        "summary": summarize(),
        "note": "魔数与帧解析写口服务本工序；下游联读走 mal_gate。",
        "key_field": "frame_no",
    }

def fram_check_01() -> str:
    """值班核对 1：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对1|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_02() -> str:
    """值班核对 2：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对2|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_03() -> str:
    """值班核对 3：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对3|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_04() -> str:
    """值班核对 4：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对4|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_05() -> str:
    """值班核对 5：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对5|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_06() -> str:
    """值班核对 6：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对6|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_07() -> str:
    """值班核对 7：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对7|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_08() -> str:
    """值班核对 8：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对8|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_09() -> str:
    """值班核对 9：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对9|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_10() -> str:
    """值班核对 10：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对10|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_11() -> str:
    """值班核对 11：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对11|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_12() -> str:
    """值班核对 12：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对12|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_13() -> str:
    """值班核对 13：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对13|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_14() -> str:
    """值班核对 14：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对14|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_15() -> str:
    """值班核对 15：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对15|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_16() -> str:
    """值班核对 16：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对16|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_17() -> str:
    """值班核对 17：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对17|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_18() -> str:
    """值班核对 18：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对18|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_19() -> str:
    """值班核对 19：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对19|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_20() -> str:
    """值班核对 20：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对20|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_21() -> str:
    """值班核对 21：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对21|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_22() -> str:
    """值班核对 22：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对22|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_23() -> str:
    """值班核对 23：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对23|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_24() -> str:
    """值班核对 24：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对24|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))

def fram_check_25() -> str:
    """值班核对 25：魔数与帧解析与编解码链对照。"""
    s = summarize()
    return "魔数与帧解析|核对25|total=" + str(s.get("total")) + "|by=" + str(s.get("by_status"))


def fram_bundle() -> list[str]:
    return [fn() for fn in [fram_check_01, fram_check_02, fram_check_03, fram_check_04, fram_check_05, fram_check_06, fram_check_07, fram_check_08, fram_check_09, fram_check_10, fram_check_11, fram_check_12, fram_check_13, fram_check_14, fram_check_15, fram_check_16, fram_check_17, fram_check_18, fram_check_19, fram_check_20, fram_check_21, fram_check_22, fram_check_23, fram_check_24, fram_check_25]]

