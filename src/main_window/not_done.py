# -*- coding: utf-8 -*-
"""F8、F9、F10 沒做成時，右下角要說什麼：做到哪一步、有沒有送出、接下來自己做什麼。

熱鍵走到新的一步就呼叫 `at`；失敗時主程式用 `words` 拿到那一步的說明。
只記步驟的名稱，不影響熱鍵做什麼、等多久；也不記任何病人資料。
"""
from __future__ import annotations

import threading

_BY_HAND = "請從 HIS 的「其他」選「同意書」，自己開。"
_WORDS = {
    "F8:空白": ("F8 沒有輸入", "「設定」裡的 F8 文字是空的。"),
    "F8:鍵盤": ("F8 沒有輸入", "鍵盤功能還沒準備好。請等幾秒再按一次。"),
    "F8:輸入": ("F8 沒有打完", "文字可能只進去一部分。請先看一下游標所在的欄位，再決定要不要重打。"),
    "開啟": ("同意書沒有開", "HIS 裡什麼都還沒改。" + _BY_HAND),
    "等視窗": ("等不到同意書視窗", "HIS 可能比較慢。請先看視窗有沒有晚一點才出現；沒有的話，" + _BY_HAND),
    "選項目": ("同意書還沒開好", "視窗已經開了，但沒有選到要的那一種。請自己選好，再按「開立電子」。"),
    "等填寫": ("等不到填寫的視窗", "已經按了「開立電子」，但填寫的視窗沒有出現。請先看 HIS 有沒有跳出要回答的問題。"),
    "填寫": ("同意書還沒送出", "有欄位沒有填好。請檢查所患疾病、手術原因和麻醉方式，再自己按「開立電子」。"),
    "送出": ("不確定同意書有沒有送出", "請先看 HIS 裡的同意書。確定沒有送出再重做，以免開兩份。"),
}
_now = threading.local()


def at(step: str) -> None:
    """熱鍵走到這一步了；`step` 是 `_WORDS` 裡的名稱，空字串表示重新開始。"""
    _now.step = step


def words(hotkey: str) -> tuple[str, str] | None:
    """這個執行緒的熱鍵停在哪一步：（標題, 說明）。沒有記步驟的熱鍵回 None，由它自己提示。"""
    said = _WORDS.get(getattr(_now, "step", ""))
    if said is None:
        return None
    title, text = said
    return (title if title.startswith(hotkey) else f"{hotkey}：{title}"), text
