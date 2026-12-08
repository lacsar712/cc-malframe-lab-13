# -*- coding: utf-8 -*-
"""联读门闩 · 畸形字节流对抗编解码台。"""
from __future__ import annotations
from typing import Any
from db import connect
from services.codec_core import probe_chain


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "samples": conn.execute("SELECT * FROM sample_inbound ORDER BY id DESC LIMIT 8").fetchall(),
        "frames": conn.execute("SELECT * FROM frame_parse ORDER BY id DESC LIMIT 8").fetchall(),
        "inflate": conn.execute("SELECT * FROM inflate_job ORDER BY id DESC LIMIT 8").fetchall(),
        "archives": conn.execute("SELECT * FROM archive_expand ORDER BY id DESC LIMIT 8").fetchall(),
        "checksums": conn.execute("SELECT * FROM checksum_verify ORDER BY id DESC LIMIT 8").fetchall(),
        "reports": conn.execute("SELECT * FROM fight_report ORDER BY id DESC LIMIT 8").fetchall(),
        "releases": conn.execute("SELECT * FROM release_sign ORDER BY id DESC LIMIT 8").fetchall(),
        }
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        "readiness": {
            "summary_zh": "编解码链齐套概览",
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    for slug, _, table, title, *_ in [('samples', 'samples_svc', 'sample_inbound', '样本入库', 'sample_tag', 'blob_kind', 'size_bytes', ['sample_tag', 'blob_kind', 'size_bytes', 'fixture_path']), ('frames', 'frames_svc', 'frame_parse', '魔数与帧解析', 'frame_no', 'sample_tag', 'magic_hex', ['frame_no', 'sample_tag', 'magic_hex', 'payload_len']), ('inflate', 'inflate_svc', 'inflate_job', '压缩层解压', 'job_no', 'frame_no', 'algo', ['job_no', 'frame_no', 'algo', 'ratio']), ('archives', 'archives_svc', 'archive_expand', '归档展开', 'arc_no', 'job_no', 'inner_count', ['arc_no', 'job_no', 'inner_count', 'depth']), ('checksums', 'checksums_svc', 'checksum_verify', '校验和核验', 'chk_no', 'arc_no', 'algo', ['chk_no', 'arc_no', 'expect_hex', 'got_hex']), ('reports', 'reports_svc', 'fight_report', '对抗报告', 'rpt_no', 'chk_no', 'score', ['rpt_no', 'chk_no', 'score', 'verdict']), ('releases', 'releases_svc', 'release_sign', '放行签发', 'rel_no', 'rpt_no', 'signer', ['rel_no', 'rpt_no', 'signer', 'seal'])]:
        with connect() as conn:
            bad = conn.execute(
                f"SELECT count(*) AS c FROM {table} WHERE status IN ('失败','坏魔数','截断','越界')"
            ).fetchone()["c"]
        if bad:
            items.append({"kind": "对抗未闭", "ref": title, "text": f"有{bad}条失败或畸形态"})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试解", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {
        "title": "畸形字节流对抗编解码台",
        "triage": t,
        "chain": "样本入库 → 魔数帧解析 → 压缩解压 → 归档展开 → 校验核验 → 对抗报告 → 放行签发",
        "rules": rules_bundle(),
    }


def run_probe(hex_payload: str, expect: str = "") -> dict[str, Any]:
    data = bytes.fromhex(hex_payload.replace(" ", "")) if hex_payload else b""
    return probe_chain(data, expect or None)
