# -*- coding: utf-8 -*-
from __future__ import annotations
from pathlib import Path
from db import connect, ensure_db, now_iso
from auth import ensure_users

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def ensure_fixtures() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    for name in ("good_frame.bin", "bad_magic.bin", "truncated.bin", "nested_probe.bin", "zlib_bombish.bin"):
        if not (FIXTURES / name).is_file():
            (FIXTURES / name).write_bytes(b"")


def seed_data() -> None:
    ensure_users()
    ensure_db()
    ensure_fixtures()
    with connect() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM sample_inbound").fetchone()["c"]
        if n:
            return
        ts = now_iso()
        conn.execute(
            "INSERT INTO sample_inbound(sample_tag, blob_kind, size_bytes, fixture_path, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["SMP-DRAFT", "原始流", 128.0, str(FIXTURES / "good_frame.bin"), "草稿", "seed-good", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO sample_inbound(sample_tag, blob_kind, size_bytes, fixture_path, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["SMP-BADMAG", "畸形流", 24.0, str(FIXTURES / "bad_magic.bin"), "坏魔数", "seed-bad-magic", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO sample_inbound(sample_tag, blob_kind, size_bytes, fixture_path, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["SMP-TRUNC", "截断帧", 8.0, str(FIXTURES / "truncated.bin"), "截断", "seed-truncated", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO sample_inbound(sample_tag, blob_kind, size_bytes, fixture_path, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["SMP-TRIAL", "试用包", 256.0, str(FIXTURES / "nested_probe.bin"), "试解", "seed-trial", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO sample_inbound(sample_tag, blob_kind, size_bytes, fixture_path, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["SMP-FAIL", "炸弹样", 512.0, str(FIXTURES / "zlib_bombish.bin"), "失败", "seed-bomb", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO frame_parse(frame_no, sample_tag, magic_hex, payload_len, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["FRM-01", "SMP-DRAFT", "4d463031", 18.0, "正式", "seed-frame", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO inflate_job(job_no, frame_no, algo, ratio, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["INF-01", "FRM-01", "zlib", 2.5, "试解", "seed-inflate", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO archive_expand(arc_no, job_no, inner_count, depth, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["ARC-01", "INF-01", 1.0, 2.0, "待展", "seed-archive", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO checksum_verify(chk_no, arc_no, algo, expect_hex, got_hex, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ["CHK-01", "ARC-01", "sha256", "ab" * 32, "cd" * 32, "待验", "seed-chk", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO fight_report(rpt_no, chk_no, score, verdict, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["RPT-01", "CHK-01", 88.0, "部分通过", "草稿", "seed-rpt", "seeder", ts, ts],
        )
        conn.execute(
            "INSERT INTO release_sign(rel_no, rpt_no, signer, seal, status, note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ["REL-01", "RPT-01", "值班员", "未签", "草稿", "seed-rel", "seeder", ts, ts],
        )
        conn.commit()
