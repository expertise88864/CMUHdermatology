"""熱鍵做到一半要醫師勾選時：在主執行緒開視窗，熱鍵那條執行緒等答案。F4、F6 共用。"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol, TypeVar

from cmuh_common.desk_pet.overlay import GUARD
from cmuh_common.his_diagnosis import Stopped
from cmuh_common.hotkey_state import SubsystemInterrupted, _hotkey_awaiting_user_scope, check_stop


class Window(Protocol):
    closed: threading.Event

    def show(self) -> None: ...
    def close(self) -> None: ...


W = TypeVar("W", bound=Window)


def ask(run_on_ui: Callable[[Callable[[], Any]], bool], make: Callable[[], W]) -> W | None:
    """開視窗並等它關掉，回那個視窗；程式正在關閉、開不了時回 None。按 F12 會關掉視窗並中止。

    等醫師勾選時不碰 HIS，桌面寵物可以先出來；關掉視窗後要確定牠又躲好了才往下做。"""
    shown: list[W] = []
    failed, stopped = threading.Event(), threading.Event()

    def open_window() -> None:
        if stopped.is_set():                # 還沒輪到開視窗就按了 F12
            return
        try:
            shown.append(make())
            shown[0].show()
        except Exception:
            logging.exception("[熱鍵] 勾選視窗開不起來")
            failed.set()

    if not run_on_ui(open_window):
        return None
    with _hotkey_awaiting_user_scope(), GUARD.shown() as away:
        try:
            while not (shown and shown[0].closed.wait(0.02)):
                if failed.is_set():
                    raise Stopped("勾選視窗開不起來，沒有輸入。")
                check_stop()
                if not shown:
                    time.sleep(0.01)
        except (SubsystemInterrupted, Stopped):
            stopped.set()
            run_on_ui(lambda: [window.close() for window in shown] and None)       # 排在開視窗的後面，正在開的也關得到
            raise
    if not away():
        raise Stopped("桌面寵物沒能及時躲起來，沒有輸入。請再按一次。")
    return shown[0]
