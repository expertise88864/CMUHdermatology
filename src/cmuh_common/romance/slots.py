# -*- coding: utf-8 -*-
"""第二季的兩個存檔槽(使用者 2026-12-09 交接:玩家一、玩家二各自獨立)。純邏輯,不碰 Tk。

每槽一個檔 settings/romance_slot<n>.json,另留最近一次有效備份 <檔名>.bak。寫入走 atomic_write_json
(寫暫存再原子替換),失敗時原檔不動。檔內 seq 每存一次加一:別的視窗存過較新的進度(磁碟上的 seq 比
這個視窗讀到的大)就不覆寫,由畫面提示重新讀取。結局收集與文字速度仍在 romance_save.json(兩槽共用),
舊版故事的進度也還在那個檔的 "save",不會被槽覆蓋。
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Optional

from . import engine

SLOTS = (1, 2)
SLOT_NAMES = {1: "玩家一", 2: "玩家二"}
SLOT_REV = 1


def slot_path(save_path: str, slot: int) -> str:
    """跟 romance_save.json 放在同一個資料夾。"""
    return os.path.join(os.path.dirname(os.path.abspath(save_path)), f"romance_slot{int(slot)}.json")


@dataclass
class SlotInfo:
    """state:empty(沒有進度)/ ok / restored(主檔壞了,從備份讀回)/ broken(壞檔且沒有可用備份,
    壞檔已另存)/ busy(暫時讀不到,不可以覆寫)。"""
    state: str
    story: Optional["engine.Story"] = None
    seq: int = 0
    updated: float = 0.0


def _parse(data) -> Optional[SlotInfo]:
    if not isinstance(data, dict):
        return None
    story = engine.Story.from_dict(data.get("story"))
    if story is None or story.profile.route != engine.SEASON2:
        return None
    try:
        seq = max(0, int(data.get("seq", 0)))
        updated = float(data.get("updated", 0) or 0)
    except (TypeError, ValueError):
        seq, updated = 0, 0.0
    return SlotInfo("ok", story, seq, updated)


def read(path: str) -> SlotInfo:
    from ..atomic_io import safe_load_json_ex
    data, status = safe_load_json_ex(path, None)
    if status == "error":
        return SlotInfo("busy")
    if status == "missing":
        return SlotInfo("empty")
    got = _parse(data) if status == "ok" else None
    if got is not None:
        return got
    # 主檔壞了(JSON 壞掉已被另存成 .corrupt;內容讀不懂的留在原處):改讀最近一次有效備份
    bak, bst = safe_load_json_ex(path + ".bak", None)
    old = _parse(bak) if bst == "ok" else None
    disk_seq = data.get("seq", 0) if isinstance(data, dict) else 0
    try:
        disk_seq = max(0, int(disk_seq))
    except (TypeError, ValueError):
        disk_seq = 0
    if old is not None:
        old.state, old.seq = "restored", max(old.seq, disk_seq)
        return old
    return SlotInfo("broken", seq=disk_seq)


def write(path: str, story: "engine.Story", seq: int) -> tuple:
    """存一槽。回傳 (狀態, 新的 seq):ok / conflict(磁碟上有別的視窗存的較新進度,沒有寫)/
    error(讀不到或寫不進去,原檔不動)。"""
    from ..atomic_io import atomic_write_json, safe_load_json_ex
    try:
        cur, status = safe_load_json_ex(path, None)
        if status == "error":
            return "error", seq
        if status == "ok" and isinstance(cur, dict):
            try:
                disk_seq = int(cur.get("seq", 0))
            except (TypeError, ValueError):
                disk_seq = 0
            if disk_seq > seq:
                return "conflict", seq
            if _parse(cur) is not None:              # 只備份讀得懂的檔
                atomic_write_json(path + ".bak", cur)
            else:                                    # 讀不懂(例如較新版本存的):覆寫前原樣留一份
                atomic_write_json(path + ".unreadable", cur)
        new_seq = seq + 1
        atomic_write_json(path, {"rev": SLOT_REV, "seq": new_seq, "updated": time.time(), "story": story.to_dict()})
        return "ok", new_seq
    except Exception:  # noqa: BLE001 — 沒有寫入權、磁碟滿等:畫面提示重試
        logging.warning("[戀愛遊戲] 存檔槽寫入失敗", exc_info=True)
        return "error", seq


def summary(info: SlotInfo) -> list:
    """存檔槽卡片上的幾行字。"""
    s = info.story
    if s is None:
        return []
    who = f"{s.profile.name}（{'男生' if s.profile.me == 'm' else '女生'}）"
    if s.ending is not None:
        place = f"已完結・{engine.ALL_ENDINGS[s.ending]['name']}"
    else:
        place = s.chapter_title()
    when = time.strftime("%m/%d %H:%M", time.localtime(info.updated)) if info.updated else ""
    return [who, place, f"最後遊玩 {when}" if when else ""]
