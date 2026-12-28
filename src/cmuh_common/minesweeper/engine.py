# -*- coding: utf-8 -*-
"""踩地雷的盤面與規則(純邏輯,不碰 Tk)。

玩法(2026-12-04 使用者定案:除了基本版,再多幾種變化):
  classic —— 經典:跟 Windows 踩地雷一樣,數字是周圍 8 格的地雷數
  hex     —— 六角形:每格只有 6 個鄰居
  double  —— 雙雷格:一格最多藏 2 顆地雷,數字是周圍地雷「顆數」(可能超過 8);右鍵插 1 支→2 支→拔掉
  knight  —— 騎士:數字是西洋棋「騎士走得到」的 8 格裡的地雷數
  torus   —— 無邊界:上下左右邊緣相連(最左邊的鄰居是最右邊)
規則共通:第一下一定安全(而且會開出一片)、左鍵開格、右鍵插旗、點已開的數字(旗數對了)
展開周圍、開到地雷就輸、所有安全格都開完就贏。
"""
from __future__ import annotations

import hashlib
import random
from collections import deque
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Mode:
    id: str
    name: str
    topo: str          # square / hex / knight / torus
    cap: int           # 一格最多幾顆地雷
    rule: str


MODES: tuple = (
    Mode("classic", "經典", "square", 1, "跟 Windows 踩地雷一樣：數字是周圍 8 格的地雷數。"),
    Mode("hex", "六角形", "hex", 1, "每一格是六角形，只有 6 個鄰居。"),
    Mode("double", "雙雷格", "square", 2,
         "一格最多藏 2 顆地雷，數字是周圍地雷的「顆數」（可能超過 8）。右鍵插 1 支旗→2 支→拔掉。"),
    Mode("knight", "騎士", "knight", 1, "數字是西洋棋騎士走得到的 8 格（日字形）裡的地雷數，不是旁邊 8 格。"),
    Mode("torus", "無邊界", "torus", 1, "上下左右邊緣相連：最左邊那一格的鄰居包含最右邊那一格。"),
)
MODE_BY_ID = {m.id: m for m in MODES}

# 難度:(寬, 高, 地雷數) —— 前三個與 Windows 經典版相同
DIFFICULTIES: tuple = (
    ("beginner", "初級", 9, 9, 10),
    ("intermediate", "中級", 16, 16, 40),
    ("expert", "高級", 30, 16, 99),
)
DIFF_BY_ID = {d[0]: d for d in DIFFICULTIES}


def size_id(mode: str, w: int, h: int, mines: int) -> str:
    """這個大小叫什麼；不是現成的三種就是自訂。"""
    return next((d[0] for d in DIFFICULTIES if mode == "classic" and d[2:] == (w, h, mines)), "custom")


MIN_W, MAX_W = 5, 40
MIN_H, MAX_H = 5, 24


def clamp_custom(w: int, h: int, mines: int, cap: int = 1) -> tuple:
    """自訂盤面夾在合理範圍:寬 5–40、高 5–24;地雷至少 1 顆,最多留 9 格給第一下開。"""
    w = max(MIN_W, min(MAX_W, int(w)))
    h = max(MIN_H, min(MAX_H, int(h)))
    most = max(1, (w * h - 9) * cap * 85 // 100)
    return w, h, max(1, min(most, int(mines)))


_SQUARE = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
_KNIGHT = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
_HEX_EVEN = ((-1, 0), (1, 0), (-1, -1), (0, -1), (-1, 1), (0, 1))   # 偶數列(奇數列往右錯半格)
_HEX_ODD = ((-1, 0), (1, 0), (0, -1), (1, -1), (0, 1), (1, 1))


def neighbors(topo: str, w: int, h: int, x: int, y: int) -> list:
    """(x, y) 的鄰居格(index = y*w + x),不含自己、不重複。"""
    if topo == "hex":
        dirs = _HEX_ODD if y % 2 else _HEX_EVEN
    elif topo == "knight":
        dirs = _KNIGHT
    else:
        dirs = _SQUARE
    out: list = []
    for dx, dy in dirs:
        nx, ny = x + dx, y + dy
        if topo == "torus":
            nx, ny = nx % w, ny % h
        elif not (0 <= nx < w and 0 <= ny < h):
            continue
        i = ny * w + nx
        if i != y * w + x and i not in out:
            out.append(i)
    return out


class Board:
    """一盤踩地雷。mine[i] 是第 i 格的地雷顆數;第一下之前還沒佈雷。"""

    def __init__(self, mode_id: str, w: int, h: int, mines: int, seed: Optional[int] = None) -> None:
        self.mode = MODE_BY_ID.get(mode_id, MODES[0])
        self.w, self.h = w, h
        self.n = w * h
        self.mines = mines
        self.cap = self.mode.cap
        self.rng = random.Random(seed)
        self.nb = [neighbors(self.mode.topo, w, h, i % w, i // w) for i in range(self.n)]
        self.mine = [0] * self.n
        self.opened = [False] * self.n
        self.flags = [0] * self.n
        self.placed = False
        self.over = False
        self.won = False
        self.exploded: Optional[int] = None
        self._num: list = [0] * self.n

    # ── 佈雷 ──
    def safe_zone(self, first: int) -> set:
        zone = {first} | set(self.nb[first])
        if self.n - len(zone) < (self.mines + self.cap - 1) // self.cap:
            zone = {first}
        return zone

    def random_layout(self, first: int, rng: Optional[random.Random] = None) -> list:
        rng = rng or self.rng
        zone = self.safe_zone(first)
        cells = [i for i in range(self.n) if i not in zone]
        layout = [0] * self.n
        left = self.mines
        while left > 0:
            room = [i for i in cells if layout[i] < self.cap]
            if not room:
                break
            i = rng.choice(room)
            layout[i] += 1
            left -= 1
        return layout

    def set_layout(self, layout: list) -> None:
        self.mine = list(layout)
        self.mines = sum(self.mine)
        self._num = [sum(self.mine[j] for j in self.nb[i]) for i in range(self.n)]
        self.placed = True

    def number(self, i: int) -> int:
        return self._num[i]

    # ── 玩 ──
    def reveal(self, i: int) -> list:
        """左鍵開格。回傳這次打開的格子(輸了也包含那顆地雷)。"""
        if self.over or self.opened[i] or self.flags[i]:
            return []
        if not self.placed:
            self.set_layout(self.random_layout(i))
        if self.mine[i]:
            self.opened[i] = True
            self.over, self.exploded = True, i
            return [i]
        changed = self._flood(i)
        self._check_win()
        return changed

    def _flood(self, start: int) -> list:
        changed = []
        q = deque([start])
        while q:
            i = q.popleft()
            if self.opened[i] or self.mine[i]:
                continue
            self.opened[i] = True
            self.flags[i] = 0
            changed.append(i)
            if self._num[i] == 0:
                q.extend(j for j in self.nb[i] if not self.opened[j])
        return changed

    def chord(self, i: int) -> list:
        """點已開的數字:周圍插的旗數剛好等於數字 → 把其他沒插旗的鄰居都打開。"""
        if self.over or not self.opened[i] or self._num[i] == 0:
            return []
        if sum(self.flags[j] for j in self.nb[i]) != self._num[i]:
            return []
        changed: list = []
        for j in self.nb[i]:
            if not self.opened[j] and not self.flags[j]:
                if self.mine[j]:
                    self.opened[j] = True
                    self.over, self.exploded = True, j
                    changed.append(j)
                    return changed
                changed += self._flood(j)
        self._check_win()
        return changed

    def toggle_flag(self, i: int) -> bool:
        """右鍵:沒旗 → 1 支 → (雙雷格) 2 支 → 拔掉。"""
        if self.over or self.opened[i]:
            return False
        self.flags[i] = (self.flags[i] + 1) % (self.cap + 1)
        return True

    def flags_left(self) -> int:
        return self.mines - sum(self.flags)

    def safe_cells(self) -> int:
        return sum(1 for m in self.mine if m == 0) if self.placed else self.n - self.mines

    def _check_win(self) -> None:
        if all(self.opened[i] or self.mine[i] for i in range(self.n)):
            self.over, self.won = True, True
            self.flags = list(self.mine)          # 贏了自動把地雷都插上旗


def daily_seed(day: str) -> int:
    """每日挑戰:同一天每台電腦都是同一盤。"""
    return int.from_bytes(hashlib.sha256(f"cmuh-mines|{day}".encode()).digest()[:6], "big")
