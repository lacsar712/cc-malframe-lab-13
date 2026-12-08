# -*- coding: utf-8 -*-
from pathlib import Path


def test_seed_nonempty(tmp_path, monkeypatch):
    monkeypatch.setenv("MALFRAME_DATA", str(tmp_path))
    monkeypatch.setenv("LAB_FRONTEND", str(Path(__file__).resolve().parents[1] / "frontend"))
    from seed import seed_data
    from db import connect

    seed_data()
    with connect() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM sample_inbound").fetchone()["c"]
    assert n >= 5
