"""把打卡網頁出的問題寫成使用者看得懂的一句話。"""
from __future__ import annotations

import re

from selenium.common.exceptions import TimeoutException, UnexpectedAlertPresentException

# Chrome 的錯誤代碼：這幾個是這台電腦的網路問題，其他的是網頁那一邊
_OUR_SIDE = {"ERR_INTERNET_DISCONNECTED", "ERR_NAME_NOT_RESOLVED", "ERR_ADDRESS_UNREACHABLE",
             "ERR_NETWORK_CHANGED", "ERR_NETWORK_ACCESS_DENIED", "ERR_PROXY_CONNECTION_FAILED"}


def plain(problem: BaseException | None) -> str:
    """登入失敗時真正的原因在 `__cause__` 裡，所以一層一層往裡面找。"""
    last = "打卡網頁操作失敗"
    while problem is not None:
        found = re.search(r"net::(ERR_\w+)", str(problem))
        if found:
            side = "這台電腦連不到院內網路" if found[1] in _OUR_SIDE else "打卡網頁沒有回應"
            return f"{side}（{found[1]}）"
        if isinstance(problem, UnexpectedAlertPresentException):
            return f"網頁跳出訊息：{(problem.alert_text or '沒有內容')[:60]}"
        if isinstance(problem, TimeoutException):
            return "打卡網頁太慢，等不到畫面"
        last = f"打卡網頁操作失敗（{type(problem).__name__}）"
        problem = problem.__cause__
    return last
