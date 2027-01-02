# -*- coding: utf-8 -*-
"""台灣十六張麻將(使用者 2026-12-08)。你和 3 位電腦玩家,一輪四局。台數在 mahjong_tai,電腦怎麼打在 mahjong_ai。

規則(畫面上的「規則」按鈕顯示同一份):
  - 144 張:萬、筒、條 1–9 各 4 張,東南西北中發白各 4 張,花牌 8 張(春夏秋冬梅蘭竹菊)。
  - 莊家 17 張、其他人 16 張。摸到花牌要亮出來、從牌尾補一張。
  - 胡牌:5 組(順子或刻子)加 1 對眼,共 17 張。可以自摸,也可以胡別人打出來的牌。
  - 吃:只能吃上家(左家)打的牌湊順子。碰:任何人打的牌湊刻子。槓:明槓、暗槓、加槓,槓完從牌尾補一張。
  - 同一張牌有人要胡、有人要碰,胡優先;碰、槓比吃優先。
  - 牌牆剩 16 張(留給補花補槓)還沒人胡就流局。
  - 計分:底 10 分、每台 5 分。放槍的人付給胡牌的人;自摸三家都付。台數在下面。
  - 一輪四局,分數加起來最高的是第一名。莊家胡牌或流局就繼續當莊,最多連兩次;不然換下一家。
"""
from __future__ import annotations

import random
from collections import Counter
from functools import lru_cache
from typing import Optional

from ..cards.players import FRIENDS

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
PLAYERS = 4
NAMES = ("你", *(friend.name for friend in FRIENDS))         # 你、右家、對家、左家；和撲克牌是同一群牌友
BASE, PER_TAI = 10, 5
# 牌的編號:0–8 萬、9–17 筒、18–26 條、27–33 東南西北中發白、34–41 花(春夏秋冬梅蘭竹菊)
SUIT_NAMES = ("萬", "筒", "條")
HONOR_NAMES = ("東", "南", "西", "北", "中", "發", "白")
FLOWER_NAMES = ("春", "夏", "秋", "冬", "梅", "蘭", "竹", "菊")
NUM_CN = ("一", "二", "三", "四", "五", "六", "七", "八", "九")
WINDS = range(27, 31)
DRAGONS = range(31, 34)
DEAD_WALL = 16


def is_flower(t: int) -> bool:
    return t >= 34


def tile_name(t: int) -> str:
    if t < 27:
        return NUM_CN[t % 9] + SUIT_NAMES[t // 9]
    if t < 34:
        return HONOR_NAMES[t - 27]
    return FLOWER_NAMES[t - 34]


def new_wall(rng: random.Random) -> list:
    wall = [t for t in range(34) for _ in range(4)] + list(range(34, 42))
    rng.shuffle(wall)
    return wall


# ── 胡牌判斷與向聽數(用 34 種牌的張數 tuple) ──
def _counts(tiles) -> tuple:
    c = [0] * 34
    for t in tiles:
        c[t] += 1
    return tuple(c)


@lru_cache(maxsize=300_000)
def _can_sets(c: tuple) -> bool:
    """c 能不能完全拆成刻子與順子。"""
    i = next((k for k in range(34) if c[k]), -1)
    if i < 0:
        return True
    lst = list(c)
    if lst[i] >= 3:
        lst[i] -= 3
        if _can_sets(tuple(lst)):
            return True
        lst[i] += 3
    if i < 27 and i % 9 <= 6 and lst[i + 1] and lst[i + 2]:
        lst[i] -= 1
        lst[i + 1] -= 1
        lst[i + 2] -= 1
        if _can_sets(tuple(lst)):
            return True
    return False


def is_win(concealed) -> bool:
    """手牌(不含已吃碰槓的)能不能湊成 n 組 + 1 對。"""
    c = list(_counts(concealed))
    if sum(c) % 3 != 2:
        return False
    for i in range(34):
        if c[i] >= 2:
            c[i] -= 2
            if _can_sets(tuple(c)):
                return True
            c[i] += 2
    return False


@lru_cache(maxsize=200_000)
def _parts(c: tuple) -> frozenset:
    """一種花色（或字牌）的每一種拆法：{(幾組, 幾個搭子, 有沒有留一對當眼)}。"""
    i = next((k for k, n in enumerate(c) if n), -1)
    if i < 0:
        return frozenset({(0, 0, 0)})
    out: set = set()
    left = list(c)

    def take(tiles: tuple, sets: int, partials: int, pair: int) -> None:
        for t in tiles:
            left[t] -= 1
        out.update((a + sets, b + partials, e or pair) for a, b, e in _parts(tuple(left)))
        for t in tiles:
            left[t] += 1
    take((i,), 0, 0, 0)
    if c[i] >= 3:
        take((i, i, i), 1, 0, 0)
    if c[i] >= 2:
        take((i, i), 0, 1, 0)
        take((i, i), 0, 0, 1)
    if len(c) == 9:                                                         # 字牌沒有順子
        if i <= 6 and c[i + 1] and c[i + 2]:
            take((i, i + 1, i + 2), 1, 0, 0)
        for d in (1, 2):
            if i + d <= 8 and c[i + d]:
                take((i, i + d), 0, 1, 0)
    return frozenset(one for one in out                                     # 別種拆法每一項都不輸的，不用留
                     if not any(o != one and o[0] >= one[0] and o[1] >= one[1] and o[2] >= one[2] for o in out))


def shanten(concealed, melds: int) -> int:
    """向聽數(-1 = 已經胡了)。melds = 已經吃碰槓的組數。"""
    need = 5 - melds
    c = _counts(concealed)
    ways = {(0, 0, 0)}
    for part in (c[:9], c[9:18], c[18:27], c[27:]):
        ways = {(a + x, b + y, e or z) for a, b, e in ways for x, y, z in _parts(part)}
    return min(2 * (need - min(a, need)) - min(b, need - min(a, need)) - e for a, b, e in ways)


def waits(concealed) -> list:
    """聽哪些牌(手牌 3n+1 張時)。"""
    out = []
    c = _counts(concealed)
    for t in range(34):
        if c[t] < 4 and is_win(list(concealed) + [t]):
            out.append(t)
    return out


class Meld:
    def __init__(self, kind: str, tiles: list, open_: bool = True, src: int = -1) -> None:
        self.kind = kind            # chow / pung / kong
        self.tiles = tiles
        self.open = open_
        self.src = src              # 從誰那裡拿的(-1 = 自己,暗槓)


class Game:
    def __init__(self, rng: Optional[random.Random] = None, dealer: int = 0, round_wind: int = 0, again: int = 0) -> None:
        self.rng = rng or random.Random()
        self.dealer = dealer
        self.again = again                      # 莊家已經連了幾次
        self.round_wind = round_wind            # 0 東 1 南 2 西 3 北
        self.wall = new_wall(self.rng)
        self.hands: list = [[] for _ in range(PLAYERS)]
        self.melds: list = [[] for _ in range(PLAYERS)]
        self.flowers: list = [[] for _ in range(PLAYERS)]
        self.discards: list = [[] for _ in range(PLAYERS)]
        self.turn = dealer
        self.last_discard: Optional[tuple] = None   # (誰, 牌)
        self.winner: Optional[int] = None
        self.loser: Optional[int] = None        # 放槍的人(None = 自摸)
        self.self_drawn = False
        self.exhausted = False
        self.result_tai: list = []              # [(名稱, 台)]
        self.scores = [0] * PLAYERS             # 這一局的得失分
        self.after_kong = False
        self.robbing = False
        self.win_tile: Optional[int] = None     # 胡的那一張
        self.last_drawn: Optional[int] = None   # 剛摸到的牌(畫面放在手牌最右邊);摸到花就是最後補到的那張
        self.drew = True                        # 這一手是摸牌開始的(開局、摸牌、槓後補牌);吃碰後不是 → 不能自摸
        self.log: list = []
        for _ in range(16):
            for p in range(PLAYERS):
                self.hands[p].append(self.wall.pop(0))
        self.hands[dealer].append(self.wall.pop(0))
        for p in range(PLAYERS):
            self._replace_flowers(p)
            self.hands[p].sort()
        self.phase = "discard"                  # discard(輪到 turn 打牌) / claim(等大家決定要不要這張)

    @property
    def over(self) -> bool:
        return self.winner is not None or self.exhausted

    def seat_wind(self, p: int) -> int:
        return (p - self.dealer) % PLAYERS

    def _replace_flowers(self, p: int) -> Optional[int]:
        """花亮出來、從牌尾補;回最後補到的那張(沒有花就是 None)。"""
        got: Optional[int] = None
        while True:
            fl = [t for t in self.hands[p] if is_flower(t)]
            if not fl:
                return got
            for t in fl:
                self.hands[p].remove(t)
                self.flowers[p].append(t)
                got = self.wall.pop() if self.wall else None
                if got is not None:
                    self.hands[p].append(got)

    def live(self) -> int:
        return max(0, len(self.wall) - DEAD_WALL)

    def _draw(self, p: int, from_tail: bool = False) -> Optional[int]:
        if not self.wall or (not from_tail and self.live() <= 0):
            return None
        t = self.wall.pop() if from_tail else self.wall.pop(0)
        self.drew = True
        self.hands[p].append(t)
        got = self._replace_flowers(p)
        self.hands[p].sort()
        self.last_drawn = got if is_flower(t) else t
        return t

    # ── 輪到某人:摸牌 ──
    def draw_for_turn(self) -> Optional[int]:
        """輪到 self.turn 摸牌;牌摸完就流局。回摸到的牌。"""
        t = self._draw(self.turn)
        if t is None:
            self.exhausted = True
            self.log.append("流局")
            return None
        self.after_kong = False
        return t

    def can_self_win(self, p: int) -> bool:
        """自摸:要是摸牌(或槓後補牌、開局)開始的這一手;吃碰別人的牌之後不能算自摸(外審第 1 輪)。"""
        return p == self.turn and self.phase == "discard" and self.drew and is_win(self.hands[p])

    def self_kongs(self, p: int) -> list:
        """可以暗槓/加槓的牌。沒有牌可以補了就不能槓（和電腦、大明槓同一個規則）。"""
        if self.live() <= 0:
            return []
        c = Counter(self.hands[p])
        out = [t for t, n in c.items() if n == 4]
        out += [m.tiles[0] for m in self.melds[p] if m.kind == "pung" and m.tiles[0] in c]
        return out

    def declare_self_win(self, p: int) -> bool:
        if not self.can_self_win(p):
            return False
        self._finish(p, None)
        return True

    def self_kong(self, p: int, t: int) -> bool:
        if p != self.turn or self.phase != "discard" or t not in self.self_kongs(p):
            return False
        pung = next((m for m in self.melds[p] if m.kind == "pung" and m.tiles[0] == t), None)
        if pung is not None:                      # 加槓
            self.hands[p].remove(t)
            pung.kind, pung.tiles = "kong", [t] * 4
            if any(is_win(self.hands[q] + [t]) for q in range(PLAYERS) if q != p):     # 搶槓：有人就等這一張
                self.log.append(f"{NAMES[p]}加槓 {tile_name(t)}")
                self.last_discard, self.robbing, self.phase = (p, t), True, "claim"
                return True
        else:                                     # 暗槓
            for _ in range(4):
                self.hands[p].remove(t)
            self.melds[p].append(Meld("kong", [t] * 4, open_=False))
        self._kong_draw(p, t)
        return True

    def _kong_draw(self, p: int, t: int) -> None:
        self.log.append(f"{NAMES[p]}槓 {tile_name(t)}")
        if self._draw(p, from_tail=True) is None:
            self.exhausted = True
        else:
            self.after_kong = True

    def discard(self, p: int, t: int) -> bool:
        if self.over or p != self.turn or self.phase != "discard" or t not in self.hands[p]:
            return False
        self.hands[p].remove(t)
        self.discards[p].append(t)
        self.last_discard = (p, t)
        self.last_drawn = None
        self.phase = "claim"
        self.after_kong = False
        self.log.append(f"{NAMES[p]}打 {tile_name(t)}")
        return True

    # ── 別人打出來的牌:誰要 ──
    def claim_options(self, p: int) -> list:
        """p 對剛打出的牌可以做的事:win / kong / pung / chow:(a,b)。"""
        if self.phase != "claim" or self.last_discard is None:
            return []
        who, t = self.last_discard
        if p == who:
            return []
        out = []
        if is_win(self.hands[p] + [t]):
            out.append("win")
        if self.robbing:                          # 搶槓只能胡，不能碰、不能吃
            return out
        n = self.hands[p].count(t)
        if n == 3 and self.live() > 0:
            out.append("kong")
        if n >= 2:
            out.append("pung")
        if p == (who + 1) % PLAYERS and t < 27:
            for a, b in ((-2, -1), (-1, 1), (1, 2)):
                x, y = t + a, t + b
                if x // 9 == t // 9 == y // 9 and 0 <= x and y < 27 and x in self.hands[p] and y in self.hands[p]:
                    out.append(("chow", x, y))
        return out

    def resolve_claims(self, choices: dict) -> Optional[int]:
        """choices:{玩家: "win"/"kong"/"pung"/("chow",a,b)/None}。依優先順序處理;回接手的人(None = 沒人要)。"""
        if self.last_discard is None:
            return None
        who, t = self.last_discard
        order = [(who + k) % PLAYERS for k in range(1, PLAYERS)]
        for p in order:                           # 胡:從下家起第一個
            if choices.get(p) == "win" and "win" in self.claim_options(p):
                self.hands[p].append(t)
                self.win_tile = t
                if self.robbing:                  # 槓沒有成：退回碰，第四張給胡的人
                    pung = next(m for m in self.melds[who] if m.kind == "kong" and m.tiles[0] == t)
                    pung.kind, pung.tiles = "pung", [t] * 3
                else:
                    self.discards[who].pop()
                self._finish(p, who)
                return p
        if self.robbing:                          # 沒有人搶：槓的人照樣補牌
            self.robbing, self.last_discard, self.phase = False, None, "discard"
            self._kong_draw(who, t)
            return None
        for p in order:
            ch = choices.get(p)
            if ch in ("kong", "pung") and ch in self.claim_options(p):
                self.discards[who].pop()
                k = 3 if ch == "kong" else 2
                for _ in range(k):
                    self.hands[p].remove(t)
                self.melds[p].append(Meld(ch, [t] * (k + 1), src=who))
                self.log.append(f"{NAMES[p]}{'槓' if ch == 'kong' else '碰'} {tile_name(t)}")
                self.turn, self.phase, self.last_discard = p, "discard", None
                self.drew = False
                if ch == "kong":
                    if self._draw(p, from_tail=True) is None:
                        self.exhausted = True
                    self.after_kong = True
                return p
        for p in order:
            ch = choices.get(p)
            if isinstance(ch, tuple) and ch in self.claim_options(p):
                _c, a, b = ch
                self.discards[who].pop()
                self.hands[p].remove(a)
                self.hands[p].remove(b)
                self.melds[p].append(Meld("chow", sorted([a, b, t]), src=who))
                self.log.append(f"{NAMES[p]}吃 {tile_name(t)}")
                self.turn, self.phase, self.last_discard = p, "discard", None
                self.drew = False
                return p
        # 沒人要:下家摸牌
        self.turn = (who + 1) % PLAYERS
        self.phase = "discard"
        self.last_discard = None
        self.draw_for_turn()
        return None

    # ── 結算 ──
    def _finish(self, p: int, loser: Optional[int]) -> None:
        from . import mahjong_tai
        self.winner, self.loser = p, loser
        self.self_drawn = loser is None
        if self.self_drawn:
            self.win_tile = self.last_drawn
        self.phase = "over"
        self.result_tai = mahjong_tai.count(self, p)
        tai = sum(n for _name, n in self.result_tai)
        for q in range(PLAYERS) if loser is None else (loser,):
            if q != p:
                pay = BASE + (tai + self.dealer_pays(q)) * PER_TAI
                self.scores[q] -= pay
                self.scores[p] += pay
        how = "自摸" if loser is None else f"胡{NAMES[loser]}的牌"
        self.log.append(f"{NAMES[p]}{how}！{tai} 台")

    def dealer_pays(self, q: int) -> int:
        """別人自摸時,莊家 `q` 要多付的台(放槍的已經算在台數裡)。"""
        from . import mahjong_tai
        return sum(n for _name, n in mahjong_tai.dealer_tai(self)) if self.self_drawn and q == self.dealer != self.winner else 0
