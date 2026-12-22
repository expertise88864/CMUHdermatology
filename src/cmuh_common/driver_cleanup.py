# -*- coding: utf-8 -*-
"""結束一個 chromedriver 與它底下的 Chrome。

只負責「砍」。「這個 chromedriver 是不是我們的、可不可以砍」由呼叫端先判斷好 ——
本模組不掃描行程，也不會自己挑對象。
"""
from __future__ import annotations

import logging


def _is_gone(exc: BaseException) -> bool:
    """行程本來就已經結束(不是失敗，不必寫 warning)。"""
    try:
        import psutil  # noqa: PLC0415 — 選用相依，缺了也不可以讓模組 import 不起來
    except ImportError:
        return False
    return isinstance(exc, psutil.NoSuchProcess)


def _log_failure(exc: BaseException, message: str, pid) -> None:
    level = logging.DEBUG if _is_gone(exc) else logging.WARNING
    logging.log(level, message, pid, exc_info=True)


def kill_driver_tree(proc) -> bool:
    """結束 `proc`(chromedriver)與它的子孫行程 → 主行程有沒有被我們砍掉。

    [2026-12-22] 原本各處都把「列舉子行程」和「砍主行程」放在同一個 try：列舉一出
    例外就整段跳過，chromedriver 與 Chrome 全部留著，而且沒有紀錄。這裡每一步各自
    處理，子行程列不出來或砍不掉，主行程仍一定要試；不拋例外，所以一個砍不掉也
    不會讓呼叫端跳過其他的。
    """
    try:
        children = proc.children(recursive=True)   # 要先列：主行程死後就查不到子行程
    except Exception as exc:
        _log_failure(exc, "列舉 chromedriver pid=%s 的子行程失敗，只結束主行程", proc.pid)
        children = []
    for child in children:
        try:
            child.kill()
        except Exception as exc:
            _log_failure(exc, "結束 chromedriver 的子行程 pid=%s 失敗", child.pid)
    try:
        proc.kill()
    except Exception as exc:
        _log_failure(exc, "結束 chromedriver pid=%s 失敗", proc.pid)
        return False
    return True
