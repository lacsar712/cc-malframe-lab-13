# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

def _data_dir() -> Path:
    # 调用时动态解析，使测试可用环境变量隔离数据目录（导入期绑定会让 monkeypatch 失效）
    return Path(os.environ.get("MALFRAME_DATA") or "/data")


def _db_path() -> Path:
    return _data_dir() / "malframe.sqlite3"


# 兼容模块级常量：始终反映当前环境变量
def __getattr__(name: str):  # PEP 562
    if name == "DATA":
        return _data_dir()
    if name == "DB_PATH":
        return _db_path()
    raise AttributeError(name)


SCHEMA = """

CREATE TABLE IF NOT EXISTS sample_inbound(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sample_tag TEXT NOT NULL,
  blob_kind TEXT NOT NULL,
  size_bytes REAL NOT NULL,
  fixture_path TEXT,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS frame_parse(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  frame_no TEXT NOT NULL,
  sample_tag TEXT NOT NULL,
  magic_hex TEXT NOT NULL,
  payload_len REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inflate_job(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_no TEXT NOT NULL,
  frame_no TEXT NOT NULL,
  algo TEXT NOT NULL,
  ratio REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS archive_expand(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  arc_no TEXT NOT NULL,
  job_no TEXT NOT NULL,
  inner_count REAL NOT NULL,
  depth REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS checksum_verify(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chk_no TEXT NOT NULL,
  arc_no TEXT NOT NULL,
  algo TEXT NOT NULL,
  expect_hex TEXT NOT NULL,
  got_hex TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fight_report(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  rpt_no TEXT NOT NULL,
  chk_no TEXT NOT NULL,
  score REAL NOT NULL,
  verdict TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS release_sign(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  rel_no TEXT NOT NULL,
  rpt_no TEXT NOT NULL,
  signer TEXT NOT NULL,
  seal TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  seal_latched INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  table_name TEXT, row_id INTEGER, action TEXT, detail TEXT, actor TEXT, created_at TEXT
);
"""

CHAIN_TABLES = (
    "sample_inbound",
    "frame_parse",
    "inflate_job",
    "archive_expand",
    "checksum_verify",
    "fight_report",
    "release_sign",
)
_FORMAL = ("正式", "已封", "已签发")


def _trigger_sql() -> list[str]:
    """数据库级硬不变量：正式即落闩、闩不可清，覆盖任意写入口（含 seed/直写）。"""
    in_formal = ",".join("'" + s + "'" for s in _FORMAL)
    stmts: list[str] = []
    for table in CHAIN_TABLES:
        # 插入即正式 -> 回写闩锁（AFTER 时 rowid 已稳定）
        stmts.append(
            f"CREATE TRIGGER IF NOT EXISTS trg_{table}_ins_latch "
            f"AFTER INSERT ON {table} WHEN NEW.status IN ({in_formal}) "
            f"BEGIN UPDATE {table} SET seal_latched=1 WHERE id=NEW.id AND COALESCE(seal_latched,0)=0; END"
        )
        # 状态被改成正式 -> 落闩
        stmts.append(
            f"CREATE TRIGGER IF NOT EXISTS trg_{table}_upd_latch "
            f"AFTER UPDATE OF status ON {table} WHEN NEW.status IN ({in_formal}) "
            f"BEGIN UPDATE {table} SET seal_latched=1 WHERE id=NEW.id AND COALESCE(seal_latched,0)=0; END"
        )
        # 闩锁不可逆：已落闩的行不允许被清回 0
        stmts.append(
            f"CREATE TRIGGER IF NOT EXISTS trg_{table}_keep_latch "
            f"BEFORE UPDATE OF seal_latched ON {table} "
            f"WHEN OLD.seal_latched=1 AND NEW.seal_latched=0 "
            "BEGIN SELECT RAISE(ABORT, 'seal latch is irreversible'); END"
        )
    return stmts


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    data_dir = _data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_db_path(), timeout=30.0)
    conn.row_factory = sqlite3.Row
    # 热切换压测下多线程并发写：等待锁而非立即抛 locked
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    # 存量库补齐不可逆盖章闩锁列，并回填历史正式章
    for table in CHAIN_TABLES:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if "seal_latched" not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN seal_latched INTEGER NOT NULL DEFAULT 0")
        conn.execute(
            f"UPDATE {table} SET seal_latched=1 WHERE status IN ({','.join('?' * len(_FORMAL))})",
            _FORMAL,
        )


def ensure_db() -> None:
    with connect() as conn:
        # journal_mode 是库级持久属性，须在任何写事务前设置
        conn.execute("PRAGMA journal_mode=WAL")
        # 关闭递归触发，AFTER UPDATE 触发器内部回写不再自激
        conn.execute("PRAGMA recursive_triggers=OFF")
        conn.executescript(SCHEMA)
        conn.commit()
        _migrate(conn)
        conn.commit()
        for stmt in _trigger_sql():
            conn.execute(stmt)
        conn.commit()


def audit(table: str, row_id: int, action: str, detail: str, actor: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_log(table_name, row_id, action, detail, actor, created_at) VALUES (?,?,?,?,?,?)",
            (table, row_id, action, detail, actor, now_iso()),
        )
        conn.commit()
