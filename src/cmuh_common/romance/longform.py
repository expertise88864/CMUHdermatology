# -*- coding: utf-8 -*-
"""長篇（少數人寫深）共用的寫稿小工具：把一章寫成引擎認得的節點。

節點格式見 script.py 開頭。這裡只是少打一些括號：
  n(旁白)、b(表情, 白芷的話)、me(主角的話)、say(誰, 表情, 話)；cg= 從這一句開始的圖，cg="" 收起；
  f= 主角是女生時改用哪一張（"" 就是不放），給畫面上看得到男生的圖用。
  pick(代號, 選項...)  選項是 (文字, 旗標, 之後的節點[, 出現的條件])
  case(代號, (條件, 節點), ..., (None, 其餘的節點))  由上往下第一個符合的
"""
from __future__ import annotations

from typing import Any, Optional


def _meta(node: tuple, cg: Optional[str], f: Optional[str]) -> tuple:
    if cg is None:
        return node
    return node + ({"cg": cg} if f is None else {"cg": cg, "f": f},)


def n(text: str, cg: Optional[str] = None, f: Optional[str] = None) -> tuple:
    return _meta(("n", text), cg, f)


def say(who: str, expr: str, text: str, cg: Optional[str] = None, f: Optional[str] = None) -> tuple:
    return _meta(("s", who, expr, text), cg, f)


def b(expr: str, text: str, cg: Optional[str] = None, f: Optional[str] = None) -> tuple:
    return say("bai", expr, text, cg, f)


def me(text: str) -> tuple:
    return ("s", "me", "normal", text)


def pick(tag: str, *options: tuple) -> list:
    """一個選擇；每個選項各走各的，再回到同一個地方。"""
    shown, body = [], []
    for k, (text, flags, nodes, *need) in enumerate(options, 1):
        option: dict[str, Any] = {"text": text, "goto": f"{tag}_{k}"}
        if flags:
            option["fx"] = {"flag": flags}
        if need:
            option["need"] = need[0]
        shown.append(option)
        body += [("label", f"{tag}_{k}"), *nodes, ("goto", f"{tag}_end")]
    return [("choice", shown), *body[:-1], ("label", f"{tag}_end")]


def case(tag: str, *cases: tuple) -> list:
    """依先前的選擇走不同的段落。最後一個的條件是 None；沒有的話，都不符合就直接往下。"""
    if cases[-1][0] is not None:
        cases = (*cases, (None, []))
    jumps, body = [], []
    for k, (cond, nodes) in enumerate(cases[:-1], 1):
        jumps.append(("if", cond, f"{tag}_{k}"))
        body += [("goto", f"{tag}_end"), ("label", f"{tag}_{k}"), *nodes]
    return [*jumps, *cases[-1][1], *body, ("label", f"{tag}_end")]
