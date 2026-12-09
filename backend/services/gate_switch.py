# -*- coding: utf-8 -*-
"""在线热切换门闩模式。

两种模式是同一套章后退回规则的两个独立只读实现入口，
页态分类结果必须逐行一致（见 seal_guard.mode_classification_diff）。

* seal  : 盖章主行视角（沿正式章向下锁）。
* chain : 编解码链视角（沿父链向上找正式章）。

切换只改读侧门闩视角，写口拦截规则两模式完全一致、不可关闭。
模式读取走原子快照（mode, version），读者永远拿到一副自洽状态，
不会读到半个切换。
"""
from __future__ import annotations

import threading
from dataclasses import dataclass

MODES = ("seal", "chain")
DEFAULT_MODE = "seal"


@dataclass(frozen=True)
class GateState:
    mode: str
    version: int


class _Switch:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._mode = DEFAULT_MODE
        self._version = 0

    def snapshot(self) -> GateState:
        # 单次持锁读出完整快照，杜绝读半态
        with self._lock:
            return GateState(self._mode, self._version)

    def set_mode(self, mode: str, actor: str = "") -> GateState:
        if mode not in MODES:
            raise ValueError(f"未知门闩模式: {mode}")
        with self._lock:
            if mode == self._mode:
                return GateState(self._mode, self._version)
            self._mode = mode
            self._version += 1
            return GateState(self._mode, self._version)


_switch = _Switch()


def current_mode() -> str:
    return _switch.snapshot().mode


def current_version() -> int:
    return _switch.snapshot().version


def snapshot() -> dict[str, str | int]:
    st = _switch.snapshot()
    return {
        "mode": st.mode,
        "version": st.version,
        "modes": list(MODES),
        "write_guard": "章后退回试解析：全部写口常闭拦截，热切换不改变写口规则",
    }


def switch_mode(mode: str, actor: str = "") -> dict[str, str | int]:
    st = _switch.set_mode(mode, actor)
    return {"mode": st.mode, "version": st.version, "switched": True}
