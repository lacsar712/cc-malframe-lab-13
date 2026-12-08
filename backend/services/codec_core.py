# -*- coding: utf-8 -*-
"""畸形字节流编解码内核：魔数/帧/压缩/归档/校验。"""
from __future__ import annotations

import hashlib
import struct
import zlib
from typing import Any

MAGIC_MF = b"MF01"
ZIP_SIG = b"PK\x03\x04"
ZLIB_SIGS = (b"\x78\x9c", b"\x78\x01", b"\x78\xda")
BOMB_CHUNK = 16
BOMB_REPEAT_LIMIT = 48
MAX_ARCHIVE_DEPTH = 6
MAX_INNER_OFFSET = 1_000_000


def _fail(reason: str) -> dict[str, Any]:
    return {"status": "失败", "reason": reason}


def _ok(**kw: Any) -> dict[str, Any]:
    out = {"status": "成功"}
    out.update(kw)
    return out


def sniff_magic(data: bytes) -> dict[str, Any]:
    try:
        if not data:
            return _fail("空输入无法嗅探魔数")
        head = data[:8]
        if data.startswith(MAGIC_MF):
            return _ok(magic="MF01", kind="malframe帧", detail="识别为台内标准帧头")
        if data.startswith(ZIP_SIG):
            return _ok(magic="PK0304", kind="zip归档", detail="识别为ZIP本地头")
        for sig in ZLIB_SIGS:
            if data.startswith(sig):
                return _ok(magic=sig.hex(), kind="zlib流", detail="识别为zlib压缩头")
        if data[:2] == b"NB":
            return _ok(magic="NB", kind="嵌套标记", detail="识别为嵌套归档探针")
        return _fail("未知或损坏魔数：" + head.hex())
    except Exception as exc:
        return _fail("嗅探异常：" + str(exc))


def parse_frame(data: bytes) -> dict[str, Any]:
    try:
        if len(data) < 8:
            return _fail("截断：长度不足8字节帧头")
        if not data.startswith(MAGIC_MF):
            sniff = sniff_magic(data)
            return _fail("非MF01帧：" + str(sniff.get("reason") or sniff.get("magic")))
        payload_len = struct.unpack(">I", data[4:8])[0]
        need = 8 + payload_len
        if len(data) < need:
            return _fail(f"截断：声明负载{payload_len}字节但仅收到{len(data)-8}")
        if payload_len > 2_000_000:
            return _fail("帧长过大，拒绝解析")
        payload = data[8:need]
        return _ok(payload_len=payload_len, payload_hex=payload[:64].hex(), rest=len(data) - need)
    except struct.error:
        return _fail("帧头长度字段损坏")
    except Exception as exc:
        return _fail("帧解析异常：" + str(exc))


def _bomb_score(blob: bytes) -> int:
    if len(blob) < BOMB_CHUNK * 2:
        return 0
    first = blob[:BOMB_CHUNK]
    reps = 0
    for i in range(0, len(blob) - BOMB_CHUNK, BOMB_CHUNK):
        if blob[i : i + BOMB_CHUNK] == first:
            reps += 1
    return reps


def inflate_layer(data: bytes) -> dict[str, Any]:
    try:
        if not data:
            return _fail("空输入无法解压")
        if data.startswith(MAGIC_MF):
            inner = parse_frame(data)
            if inner.get("status") != "成功":
                return inner
            body = data[8 : 8 + int(inner["payload_len"])]
            data = body
        try:
            out = zlib.decompress(data)
        except zlib.error as exc:
            return _fail("zlib解压失败：" + str(exc))
        reps = _bomb_score(out)
        if reps >= BOMB_REPEAT_LIMIT:
            return _fail(f"疑似zip炸弹：重复块{reps}次超阈值{BOMB_REPEAT_LIMIT}")
        ratio = (len(out) / max(len(data), 1)) if data else 0
        return _ok(out_len=len(out), ratio=round(ratio, 3), preview=out[:32].hex())
    except Exception as exc:
        return _fail("解压异常：" + str(exc))


def expand_archive(data: bytes, depth: int = 0) -> dict[str, Any]:
    try:
        if depth > MAX_ARCHIVE_DEPTH:
            return _fail(f"嵌套过深：超过{MAX_ARCHIVE_DEPTH}层")
        if not data:
            return _fail("空归档无法展开")
        if data.startswith(b"NB"):
            if len(data) < 12:
                return _fail("嵌套头截断")
            inner_off = struct.unpack(">I", data[4:8])[0]
            inner_len = struct.unpack(">I", data[8:12])[0]
            if inner_off < 0 or inner_len < 0:
                return _fail("内层偏移为负")
            if inner_off > MAX_INNER_OFFSET:
                return _fail("内层偏移越界")
            end = inner_off + inner_len
            if end > len(data):
                return _fail("内层切片越界出界")
            inner = data[inner_off:end]
            child = expand_archive(inner, depth + 1)
            if child.get("status") != "成功":
                return child
            return _ok(depth=depth + 1, inner_len=inner_len, child=child)
        if data.startswith(ZIP_SIG):
            return _ok(depth=depth, kind="zip", note="基线仅标记zip载荷，不执行写盘展开")
        sniff = sniff_magic(data)
        if sniff.get("status") == "成功" and sniff.get("kind") == "malframe帧":
            pf = parse_frame(data)
            return _ok(depth=depth, kind="frame", frame=pf)
        return _fail("不支持的归档形态")
    except Exception as exc:
        return _fail("归档展开异常：" + str(exc))


def checksum_ok(data: bytes, expect: str | None) -> dict[str, Any]:
    try:
        if data is None:
            return _fail("无数据可校验")
        digest = hashlib.sha256(data).hexdigest()
        if expect:
            exp = expect.strip().lower().replace("sha256:", "")
            if digest != exp:
                return _fail(f"校验不匹配：期望{exp[:16]}…实际{digest[:16]}…")
        return _ok(algo="sha256", digest=digest)
    except Exception as exc:
        return _fail("校验异常：" + str(exc))


def load_fixture(path: str) -> dict[str, Any]:
    """从试档路径读取字节并做首轮嗅探（供服务层联调）。"""
    try:
        from pathlib import Path

        fp = Path(path)
        if not fp.is_file():
            return _fail("试档不存在：" + str(fp))
        blob = fp.read_bytes()
        sniff = sniff_magic(blob)
        return _ok(bytes_len=len(blob), sniff=sniff, path=str(fp))
    except Exception as exc:
        return _fail("读试档失败：" + str(exc))


def probe_chain(data: bytes, expect: str | None = None) -> dict[str, Any]:
    """联调：嗅探→帧→解压→归档→校验，逐步累积结果。"""
    trace: list[dict[str, Any]] = []
    for step, fn, args in (
        ("sniff", sniff_magic, (data,)),
        ("frame", parse_frame, (data,)),
        ("inflate", inflate_layer, (data,)),
        ("archive", expand_archive, (data,)),
        ("checksum", checksum_ok, (data, expect)),
    ):
        res = fn(*args)
        trace.append({"step": step, "result": res})
        if res.get("status") == "失败" and step in ("sniff", "frame"):
            break
    return {"trace": trace}
