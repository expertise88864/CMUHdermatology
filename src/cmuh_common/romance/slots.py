# -*- coding: utf-8 -*-
"""第二季的兩個存檔槽(使用者 2026-12-09 交接:玩家一、玩家二各自獨立)。純邏輯,不碰 Tk。

每槽一個檔 settings/romance_slot<n>.json,另留最近一次有效備份 <檔名>.bak。寫入走 atomic_write_json
(寫暫存再原子替換),失敗時原檔不動。檔內 seq 每存一次加一:別的視窗存過較新的進度(磁碟上的 seq 比
這個視窗讀到的大)就不覆寫,由畫面提示重新讀取。結局收集與文字速度仍在 romance_save.json(兩槽共用),
舊版故事的進度也還在那個檔的 "save",不會被槽覆蓋。
外審第 1 輪:「讀 seq → 比對 → 備份 → 替換」整段持有跨行程檔案鎖,兩個程式同時存同一槽不會都回報成功;
共用檔(save_shared)也在鎖內先讀磁碟上的內容再合併。外審第 2 輪:鎖拿不到(含鎖檔打不開)一律當作失敗,
不照常寫(fail closed);讀檔也在鎖內(讀到壞檔會把它另存走,不能跟寫入交錯);備份暫時讀不到時回 busy。
"""
from __future__ import annotations

import logging
import os
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional

from . import engine


@contextmanager
def _lock(path: str, deadline_sec: float = 3.0):
    """<path>.lock 的跨行程獨佔鎖 → yield 拿到沒有。行程死掉時作業系統自動放鎖。
    跟 cross_process_claim 的打卡鎖不同:這裡拿不到(逾時、鎖檔打不開)就回 False,呼叫端不寫、提示重試。"""
    from ..cross_process_claim import _lock_fd, _unlock_fd
    fd, locked = None, False
    try:
        try:
            fd = os.open(path + ".lock", os.O_CREAT | os.O_RDWR)
            deadline = time.monotonic() + deadline_sec
            while True:
                try:
                    _lock_fd(fd)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(.05)
        except Exception:  # noqa: BLE001 — 鎖檔打不開:不能確定沒有別人在寫,當作拿不到
            logging.warning("[戀愛遊戲] 存檔鎖無法使用", exc_info=True)
        yield locked
    finally:
        if fd is not None:
            try:
                if locked:
                    _unlock_fd(fd)
            finally:
                try:
                    os.close(fd)
                except OSError:
                    pass

SLOTS = (1, 2)
LONG_SLOT = 3                                    # 長篇從第 3 格開始，一篇一格：3《先欠著》、4《黃線》、5《換我》
LONG_SLOTS = {LONG_SLOT + k: route for k, route in enumerate(engine.LONG_ROUTES)}
SLOT_NAMES = {1: "玩家一", 2: "玩家二", **{s: engine.ROUTES[r].TITLE for s, r in LONG_SLOTS.items()}}
SLOT_ROUTES = {1: engine.SEASON2, 2: engine.SEASON2, **LONG_SLOTS}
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
    if story is None or story.profile.route not in SLOT_ROUTES.values():
        return None
    try:
        seq = max(0, int(data.get("seq", 0)))
        updated = float(data.get("updated", 0) or 0)
    except (TypeError, ValueError):
        seq, updated = 0, 0.0
    return SlotInfo("ok", story, seq, updated)


def read(path: str) -> SlotInfo:
    try:
        with _lock(path) as ok:
            if not ok:
                return SlotInfo("busy")
            return _read_locked(path)
    except Exception:  # noqa: BLE001
        logging.warning("[戀愛遊戲] 存檔槽讀取失敗", exc_info=True)
        return SlotInfo("busy")


def _read_locked(path: str) -> SlotInfo:
    from ..atomic_io import safe_load_json_ex
    data, status = safe_load_json_ex(path, None)
    if status == "error":
        return SlotInfo("busy")
    got = _parse(data) if status == "ok" else None
    if got is not None:
        return got
    # 主檔壞了(JSON 壞掉已被另存成 .corrupt;內容讀不懂的留在原處):改讀最近一次有效備份
    bak, bst = safe_load_json_ex(path + ".bak", None)
    if bst == "error":                               # 備份可能是唯一還在的進度:讀不到就先別讓人開新遊戲
        return SlotInfo("busy")
    old = _parse(bak) if bst == "ok" else None
    disk_seq = data.get("seq", 0) if isinstance(data, dict) else 0
    try:
        disk_seq = max(0, int(disk_seq))
    except (TypeError, ValueError):
        disk_seq = 0
    if old is not None:
        old.state, old.seq = "restored", max(old.seq, disk_seq)
        return old
    if status == "missing":                          # 主檔不在、也沒有可用備份(壞檔已被另存走時會先讀到備份)
        return SlotInfo("empty")
    return SlotInfo("broken", seq=disk_seq)


def write(path: str, story: "engine.Story", seq: int) -> tuple:
    """存一槽。回傳 (狀態, 新的 seq):ok / conflict(磁碟上有別的視窗存的較新進度,沒有寫)/
    error(讀不到或寫不進去,原檔不動)。"""
    try:
        with _lock(path) as ok:
            if not ok:
                return "error", seq
            return _write_locked(path, story, seq)
    except Exception:  # noqa: BLE001 — 沒有寫入權、磁碟滿等:畫面提示重試
        logging.warning("[戀愛遊戲] 存檔槽寫入失敗", exc_info=True)
        return "error", seq


def _write_locked(path: str, story: "engine.Story", seq: int) -> tuple:
    from ..atomic_io import atomic_write_json, safe_load_json_ex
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


def save_shared(save_path: str, data: dict, *, legacy: bool) -> bool:
    """寫共用檔 romance_save.json:在鎖內讀磁碟上的最新內容合併——結局取聯集;舊版故事的進度
    只有舊版故事的視窗(legacy=True)可以改,第二季的視窗沿用磁碟上的。合併結果寫回 data。成功回 True。"""
    from ..atomic_io import safe_load_json_ex
    try:
        with _lock(save_path) as ok:
            if not ok:
                return False
            disk, status = safe_load_json_ex(save_path, None)
            if status == "error":
                return False
            disk = disk if isinstance(disk, dict) else {}
            raw = disk.get("endings")
            theirs = [e for e in (raw if isinstance(raw, list) else []) if isinstance(e, str) and e in engine.ALL_ENDINGS]
            data["endings"] = sorted(set(data.get("endings") or []) | set(theirs))
            if not legacy:
                data["save"] = disk.get("save")
            return engine.save_file(save_path, data)
    except Exception:  # noqa: BLE001
        logging.warning("[戀愛遊戲] 共用存檔寫入失敗", exc_info=True)
        return False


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
