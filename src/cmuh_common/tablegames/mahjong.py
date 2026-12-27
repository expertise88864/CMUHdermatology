# -*- coding: utf-8 -*-
"""台灣十六張麻將(使用者 2026-12-08)。你和 3 位電腦玩家,一局一局打。

規則(畫面上的「規則」按鈕顯示同一份):
  - 144 張:萬、筒、條 1–9 各 4 張,東南西北中發白各 4 張,花牌 8 張(春夏秋冬梅蘭竹菊)。
  - 莊家 17 張、其他人 16 張。摸到花牌要亮出來、從牌尾補一張。
  - 胡牌:5 組(順子或刻子)加 1 對眼,共 17 張。可以自摸,也可以胡別人打出來的牌。
  - 吃:只能吃上家(左家)打的牌湊順子。碰:任何人打的牌湊刻子。槓:明槓、暗槓、加槓,槓完從牌尾補一張。
  - 同一張牌有人要胡、有人要碰,胡優先;碰、槓比吃優先。
  - 牌牆剩 16 張(留給補花補槓)還沒人胡就流局。
  - 台數(常見算法,一局最多算到 16 台以上照算):莊家 1、門清 1、自摸 1(門清自摸共 3)、
    風牌刻(圈風、門風各 1)、三元牌刻(中發白各 1)、花牌(自己位置的花各 1)、平胡 2、碰碰胡 4、
    混一色 4、清一色 8、字一色 16、小三元 4、大三元 8、槓上開花 1、海底撈月 1、全求人 2、搶槓 1。
  - 計分:底 10 分、每台 5 分。放槍的人付給胡牌的人;自摸三家都付。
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


@lru_cache(maxsize=500_000)
def _shanten_rec(c: tuple, sets: int, partials: int, pair: int, need: int) -> int:
    i = next((k for k in range(34) if c[k]), -1)
    if i < 0:
        p = min(partials, need - sets)
        return 2 * (need - sets) - p - pair
    best = 99
    lst = list(c)
    if lst[i] >= 3:
        lst[i] -= 3
        best = min(best, _shanten_rec(tuple(lst), sets + 1, partials, pair, need))
        lst[i] += 3
    if i < 27 and i % 9 <= 6 and lst[i + 1] and lst[i + 2]:
        lst[i] -= 1
        lst[i + 1] -= 1
        lst[i + 2] -= 1
        best = min(best, _shanten_rec(tuple(lst), sets + 1, partials, pair, need))
        lst[i] += 1
        lst[i + 1] += 1
        lst[i + 2] += 1
    if lst[i] >= 2:
        lst[i] -= 2
        if not pair:
            best = min(best, _shanten_rec(tuple(lst), sets, partials, 1, need))
        best = min(best, _shanten_rec(tuple(lst), sets, partials + 1, pair, need))
        lst[i] += 2
    if i < 27:
        for d in (1, 2):
            if i % 9 + d <= 8 and lst[i + d]:
                lst[i] -= 1
                lst[i + d] -= 1
                best = min(best, _shanten_rec(tuple(lst), sets, partials + 1, pair, need))
                lst[i] += 1
                lst[i + d] += 1
    lst[i] -= 1
    best = min(best, _shanten_rec(tuple(lst), sets, partials, pair, need))
    return best


def shanten(concealed, melds: int) -> int:
    """向聽數(-1 = 已經胡了)。melds = 已經吃碰槓的組數。"""
    need = 5 - melds
    return _shanten_rec(_counts(concealed), 0, 0, 0, need)


def waits(concealed, melds: int) -> list:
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
    def __init__(self, rng: Optional[random.Random] = None, dealer: int = 0, round_wind: int = 0) -> None:
        self.rng = rng or random.Random()
        self.dealer = dealer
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
        self.last_drawn: Optional[int] = None   # 剛摸到的牌(畫面放在手牌最右邊)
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

    def _replace_flowers(self, p: int) -> None:
        while True:
            fl = [t for t in self.hands[p] if is_flower(t)]
            if not fl:
                return
            for t in fl:
                self.hands[p].remove(t)
                self.flowers[p].append(t)
                if self.wall:
                    self.hands[p].append(self.wall.pop())     # 從牌尾補

    def live(self) -> int:
        return max(0, len(self.wall) - DEAD_WALL)

    def _draw(self, p: int, from_tail: bool = False) -> Optional[int]:
        if not self.wall or (not from_tail and self.live() <= 0):
            return None
        t = self.wall.pop() if from_tail else self.wall.pop(0)
        self.drew = True
        self.hands[p].append(t)
        self._replace_flowers(p)
        self.hands[p].sort()
        self.last_drawn = None if is_flower(t) else t   # 摸到花補上來的那張不特別標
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
        """可以暗槓/加槓的牌。"""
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
        self.winner, self.loser = p, loser
        self.self_drawn = loser is None
        self.phase = "over"
        self.result_tai = self.count_tai(p)
        tai = sum(n for _name, n in self.result_tai)
        pay = BASE + tai * PER_TAI
        if loser is None:
            for q in range(PLAYERS):
                if q != p:
                    self.scores[q] -= pay
                    self.scores[p] += pay
        else:
            self.scores[loser] -= pay
            self.scores[p] += pay
        how = "自摸" if loser is None else f"胡{NAMES[loser]}的牌"
        self.log.append(f"{NAMES[p]}{how}！{tai} 台")

    def count_tai(self, p: int) -> list:
        hand = list(self.hands[p])
        melds = self.melds[p]
        out: list = []
        all_tiles = hand + [t for m in melds for t in m.tiles]
        concealed = all(not m.open for m in melds)
        if p == self.dealer:
            out.append(("莊家", 1))
        if concealed and self.self_drawn:
            out.append(("門清自摸", 3))
        elif concealed:
            out.append(("門清", 1))
        elif self.self_drawn:
            out.append(("自摸", 1))
        c = Counter(all_tiles)
        # 刻子(含槓)
        triplets = {t for t, n in c.items() if n >= 3 and self._is_triplet_in_hand(p, t)}
        rw, sw = 27 + self.round_wind, 27 + self.seat_wind(p)
        if rw in triplets:
            out.append(("圈風", 1))
        if sw in triplets:
            out.append(("門風", 1))
        dragons = [t for t in DRAGONS if t in triplets]
        for t in dragons:
            out.append((tile_name(t), 1))
        pair_dragon = any(c[t] == 2 for t in DRAGONS)
        if len(dragons) == 3:
            out.append(("大三元", 8))
        elif len(dragons) == 2 and pair_dragon:
            out.append(("小三元", 4))
        seat = self.seat_wind(p)
        mine = [f for f in self.flowers[p] if (f - 34) % 4 == seat]
        if mine:
            out.append(("花牌", len(mine)))
        suits = {t // 9 for t in all_tiles if t < 27}
        honors = any(t >= 27 for t in all_tiles)
        if not suits and honors:
            out.append(("字一色", 16))
        elif len(suits) == 1 and not honors:
            out.append(("清一色", 8))
        elif len(suits) == 1 and honors:
            out.append(("混一色", 4))
        if self._all_triplets(p):
            out.append(("碰碰胡", 4))
        elif self._pinghu(p):
            out.append(("平胡", 2))
        if self.after_kong and self.self_drawn:
            out.append(("槓上開花", 1))
        if self.robbing:
            out.append(("搶槓", 1))
        if self.self_drawn and self.live() <= 0:
            out.append(("海底撈月", 1))
        if not self.self_drawn and len(hand) == 2 and all(m.open for m in melds) and len(melds) == 5:
            out.append(("全求人", 2))
        return out

    def _is_triplet_in_hand(self, p: int, t: int) -> bool:
        if any(m.kind in ("pung", "kong") and m.tiles[0] == t for m in self.melds[p]):
            return True
        c = list(_counts(self.hands[p]))
        if c[t] < 3:
            return False
        c[t] -= 3
        for i in range(34):                       # 拿掉這組刻子後,剩下的仍要能胡
            if c[i] >= 2:
                c[i] -= 2
                if _can_sets(tuple(c)):
                    return True
                c[i] += 2
        return False

    def _all_triplets(self, p: int) -> bool:
        if any(m.kind == "chow" for m in self.melds[p]):
            return False
        c = Counter(self.hands[p])
        pairs = [t for t, n in c.items() if n == 2]
        return len(pairs) == 1 and all(n in (2, 3) for n in c.values())

    def _pinghu(self, p: int) -> bool:
        if self.flowers[p] or self.self_drawn:          # 平胡:沒有花、不是自摸、全是順子、沒有字
            return False
        if any(m.kind != "chow" for m in self.melds[p]) or any(t >= 27 for t in self.hands[p]):
            return False
        c = list(_counts(self.hands[p]))
        for i in range(27):
            if c[i] >= 2:
                c[i] -= 2
                if self._all_chows(tuple(c)):
                    return True
                c[i] += 2
        return False

    @staticmethod
    def _all_chows(c: tuple) -> bool:
        lst = list(c)
        for i in range(27):
            while lst[i]:
                if i % 9 > 6 or not lst[i + 1] or not lst[i + 2]:
                    return False
                lst[i] -= 1
                lst[i + 1] -= 1
                lst[i + 2] -= 1
        return True

    # ── 電腦 ──
    def ai_discard(self, p: int) -> int:
        """打出去之後向聽數最小的那張;一樣時先打字牌、孤張、別人打過的。"""
        hand = self.hands[p]
        melds = len(self.melds[p])
        best, best_key = hand[0], None
        seen = Counter(t for d in self.discards for t in d)
        for t in set(hand):
            rest = list(hand)
            rest.remove(t)
            sh = shanten(rest, melds)
            lonely = hand.count(t) == 1 and not any(abs(t - u) <= 2 and u != t and u // 9 == t // 9 and t < 27
                                                    for u in hand)
            key = (sh, -(t >= 27), -lonely, -seen[t], -(abs((t % 9) - 4) if t < 27 else 5))
            if best_key is None or key < best_key:
                best, best_key = t, key
        return best

    def ai_claim(self, p: int) -> Optional[object]:
        opts = self.claim_options(p)
        if "win" in opts:
            return "win"
        who, t = self.last_discard or (0, 0)
        hand, melds = self.hands[p], len(self.melds[p])
        if "kong" in opts and shanten([x for x in hand if x != t], melds + 1) <= shanten(hand, melds):
            return "kong"                        # 槓了不會離胡更遠，才槓(補一張)
        now = shanten(hand, melds) if len(hand) % 3 == 1 else 9
        for o in opts:
            if o in ("pung", "kong"):
                rest = list(hand)
                for _ in range(2):
                    rest.remove(t)
                if o == "pung" and (t in DRAGONS or t == 27 + self.seat_wind(p) or
                                    self._best_after(rest, melds + 1) < now):
                    return o
        for o in opts:
            if isinstance(o, tuple):
                rest = list(hand)
                rest.remove(o[1])
                rest.remove(o[2])
                if self._best_after(rest, melds + 1) < now:
                    return o
        return None

    @staticmethod
    def _best_after(hand: list, melds: int) -> int:
        """吃碰之後還要打一張:打完最好的向聽數。"""
        best = 99
        for t in set(hand):
            rest = list(hand)
            rest.remove(t)
            best = min(best, shanten(rest, melds))
        return best

    def ai_turn_action(self, p: int) -> tuple:
        """輪到 p 打牌(已經摸了):("win",) / ("kong", t) / ("discard", t)。"""
        if self.can_self_win(p):
            return ("win",)
        hand, melds = self.hands[p], len(self.melds[p])
        kongs = self.self_kongs(p) if self.live() > 0 else []
        now = self._best_after(hand, melds) if kongs else 0
        for t in kongs:      # 槓了不會離胡更遠，才槓(補一張、多一次機會)
            rest = [x for x in hand if x != t]
            if shanten(rest, melds + (len(hand) - len(rest) == 4)) <= now:
                return ("kong", t)
        return ("discard", self.ai_discard(p))
