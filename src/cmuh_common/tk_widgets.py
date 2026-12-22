# -*- coding: utf-8 -*-
"""Tk 小工具：**只在真的變了才重畫**。
（P2-06 分層第五刀(a) 第二批 2026-08-02，從 `AutomationApp` 搬出）

先比對現況，相同就整個跳過：門診進度常常更新，`widget.config()` 會觸發 Tk 重新排版，
不比對就重設會讓視窗閃爍、也吃 CPU。

【★不 import tkinter★】
只呼叫 widget 的 `cget` / `config`，所以可以用假的 widget 物件測。
"""
from __future__ import annotations


def config_if_changed(widget, **kwargs) -> bool:
    """只有在任何一個選項與現值不同時才 `config()`。回傳有沒有真的重設。

    ★`cget` 失敗一律當成「有變」★ 讀不到現值就無從比較，這時跳過重繪會讓畫面
    停在舊資料上 —— 那比多一次重繪嚴重得多。（實際會拋的情況：該 widget 不支援
    這個選項、或它已經被 destroy。後者接著 `config()` 也會拋，由呼叫端處理。）
    """
    changed = False
    for key, value in kwargs.items():
        try:
            if widget.cget(key) != value:
                changed = True
                break
        except Exception:      # noqa: BLE001  見 docstring：讀不到＝當成有變
            changed = True
            break
    if changed:
        widget.config(**kwargs)
    return changed
