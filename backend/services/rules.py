# -*- coding: utf-8 -*-
from __future__ import annotations

RULES = [{'slug': 'samples', 'table': 'sample_inbound', 'title': '样本入库', 'hint': '样本入库工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}, {'slug': 'frames', 'table': 'frame_parse', 'title': '魔数与帧解析', 'hint': '魔数与帧解析工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}, {'slug': 'inflate', 'table': 'inflate_job', 'title': '压缩层解压', 'hint': '压缩层解压工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}, {'slug': 'archives', 'table': 'archive_expand', 'title': '归档展开', 'hint': '归档展开工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}, {'slug': 'checksums', 'table': 'checksum_verify', 'title': '校验和核验', 'hint': '校验和核验工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}, {'slug': 'reports', 'table': 'fight_report', 'title': '对抗报告', 'hint': '对抗报告工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}, {'slug': 'releases', 'table': 'release_sign', 'title': '放行签发', 'hint': '放行签发工序须先完成上游魔数/帧/压缩校验', 'status': '草稿'}]


def rules_bundle() -> dict:
    return {"count": len(RULES), "items": RULES}


def all_rule_entries() -> list[dict]:
    return list(RULES)
