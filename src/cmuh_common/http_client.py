# -*- coding: utf-8 -*-
"""共用 requests.Session（連線池）。

打卡程式 / 主程式 / 排班程式都可從這裡拿一個帶 Adapter 的 Session 重用 TCP 連線，
省掉每次任務 ~200ms 的握手時間。

內網 host 列表搬自原主程式 line 306-311 的 INTERNAL_HOSTS（_is_internal()）。
"""
from urllib.parse import urlparse

INTERNAL_HOSTS: set[str] = {
    '10.20.8.47',
    'forward01.cmuh.org.tw',
    'appointment.cmuh.org.tw',
    'administration.cmuh.org.tw',
}


def is_internal(url: str) -> bool:
    """判斷 URL 是否為已知院內主機（用於決定 SSL verify 策略）。"""
    try:
        # [IF-06 2026-07-12] 用 hostname(自動剝 userinfo/port、無 scheme 較穩)取代
        # netloc.split(':')[0] —— 後者會被 userinfo 欺騙(如 https://10.20.8.47:x@evil.com
        # 的 netloc 為 "10.20.8.47:x@evil.com",split(':')[0]="10.20.8.47" 誤判內網→停 SSL verify)。
        host = (urlparse(url).hostname or "").lower()
        return host in INTERNAL_HOSTS
    except Exception:
        return False
