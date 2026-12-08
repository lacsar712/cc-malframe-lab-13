# -*- coding: utf-8 -*-
import struct
import zlib

from services.codec_core import (
    checksum_ok,
    expand_archive,
    inflate_layer,
    parse_frame,
    sniff_magic,
)


def test_good_frame_roundtrip():
    payload = b"probe-bytes"
    frame = b"MF01" + struct.pack(">I", len(payload)) + payload
    assert sniff_magic(frame)["status"] == "成功"
    pf = parse_frame(frame)
    assert pf["status"] == "成功"
    assert pf["payload_len"] == len(payload)


def test_bad_magic_and_truncated():
    assert sniff_magic(b"NOPE1234")["status"] == "失败"
    trunc = b"MF01" + struct.pack(">I", 100)
    assert parse_frame(trunc)["status"] == "失败"


def test_inflate_and_archive_graceful():
    raw = zlib.compress(b"ok-malframe")
    assert inflate_layer(raw)["status"] == "成功"
    nested = b"NB" + struct.pack(">II", 99, 4) + b"xxxx"
    assert expand_archive(nested)["status"] == "失败"


def test_checksum():
    data = b"checksum-me"
    full = checksum_ok(data, None)
    assert full["status"] == "成功"
    bad = checksum_ok(data, "00" * 32)
    assert bad["status"] == "失败"
