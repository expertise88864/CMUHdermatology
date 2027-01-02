# -*- coding: utf-8 -*-
"""更新後用一兩句話說改了什麼（使用者 2026-12-30）。

只寫看得到、用得到的改變，一句話講完，不寫程式內部的事；新的放最上面。
開程式後在右下角說一次，之後在「設定 → 版本與更新」還看得到。
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from cmuh_common.atomic_io import atomic_write_json
from cmuh_common.config_io import load_json_dict

#: 使用者看得到的改變，新的在最上面
NEWS = (
    "F9、F10 開同意書變快；項目沒選到或片語沒帶回時會停下來，不會送出。",
    "照光：同一天寫兩個部位時，第二個部位也照間隔重算。",
    "診斷碼：「家族史：」自己一行、病名後面才寫 r/o，也讀得懂。",
    "排班：月底週五放假、1 日是週六時，週末排給同一個人。",
    "門診動態：「大約幾點看完」算得更準，開診 5 分鐘後就有。",
    "診斷碼：乾癬性關節炎、偏頭痛重積狀態等說法改勾正確的碼，鉛中毒、左側乳癌這類說法也找得到。",
    "排班：照光或治療室漏排、同一人整天切片、假日還有人，會在旁邊提醒。",
    "主程式平常少佔記憶體；沒用過 F6 的電腦，第一次按會多等一下。",
    "剛開程式時電腦比較不忙，關掉主程式也能馬上再打開。",
    "休閒模式：遊戲打開更快，收起來一陣子就少佔記憶體。",
    "小蟎：會交朋友、互相教招式；蛋可以選誰來顧，長得會像牠。",
    "小蟎：多了釣魚和挖寶，釣到、拼好的都能放進小窩。",
    "F2：照光卡號沒有自動帶入的問題已修正，請再試一次並核對。",
    "照光第 2～6 次都按 F2：開過「醫師上次」，卡號和療程 2／3 會自動帶入，請核對。",
    "小蟎：能學的招式變成十二招，會三招就能上台小表演。",
    "F6 視窗的病名改成英文為主，中文小一號放旁邊。",
    "總覽：小螢幕上人多的時段多列幾位，姓名排成一行。",
    "小蟎：每一隻都有自己的記號和小秘密，按右鍵看牠的小檔案。",
    "浮動門診視窗：號碼太久沒更新會變淡，並寫是幾點的。",
    "排班：沒人值班、當天請假直接寫在那一格。",
    "值班定時打卡：可以分好幾段打，也可以同時勾好幾個帳號。",
    "門診動態：號碼旁邊就寫看診中、關診或連不上，也寫大約幾點看完。",
    "縮寫速寫：左邊選一個，右邊就能直接改。",
    "F4、F6 的「帶入」改到左邊、「取消」在右邊；鍵盤用法不變。",
)
AT_ONCE = 3         # 一次最多說幾句


def unseen(last: str) -> tuple[str, ...]:
    """上次說到 `last`，之後又有哪些。第一次（或那一句已經拿掉）只說最新的一句。"""
    return NEWS[:NEWS.index(last)] if last in NEWS else NEWS[:1]


def tell_once(path: str, show: Callable[[str, str], Any]) -> None:
    """有還沒說過的就說，並記下來。記不起來時寧可不說，免得每次開都說。"""
    news = unseen(str(load_json_dict(path, {}).get("newest", "")))
    if not news:
        return
    try:
        atomic_write_json(path, {"newest": NEWS[0]})
    except OSError:
        logging.warning("更新說明的紀錄寫不進去，這次先不顯示", exc_info=True)
        return
    more = ("其他的在「設定 → 版本與更新」。",) if len(news) > AT_ONCE else ()
    show("更新了，這些地方不一樣", "\n".join((*news[:AT_ONCE], *more)))
