# -*- coding: utf-8 -*-
from __future__ import annotations

ALLOWED = {
    'sample_inbound': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界'],
    'frame_parse': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界'],
    'inflate_job': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界'],
    'archive_expand': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界'],
    'checksum_verify': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界'],
    'fight_report': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界'],
    'release_sign': ['草稿', '试解', '试用', '失败', '已完成', '已封', '已签发', '待开', '待验', '待展', '正式', '进行中', '截断', '坏魔数', '越界']
}


def validate_status(table: str, status: str) -> None:
    allowed = ALLOWED.get(table)
    if allowed is None:
        return
    if status not in allowed:
        raise ValueError(f"状态不允许: {status}")


def transition_note(table: str, old: str, new: str) -> str:
    return f"{table} {old} -> {new}"


def policy_bundle() -> dict:
    return {
        "product": "cc-malframe-lab",
        "title": "畸形字节流对抗编解码台",
        "chain": "样本入库 → 魔数帧解析 → 压缩解压 → 归档展开 → 校验核验 → 对抗报告 → 放行签发",
        "forbid": "电芯化成/硫化Tc90/捻距/雕版镀铬",
        "tables": list(ALLOWED.keys()),
    }
