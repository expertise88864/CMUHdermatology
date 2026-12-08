# -*- coding: utf-8 -*-
"""換色接龍(UNO 式的規則,不用它的名字與牌面;使用者 2026-12-08)。4 人各 7 張,先出完的人贏。

規則(畫面上的「規則」按鈕顯示同一份):
  - 牌:紅、黃、綠、藍四色,每色 0 一張、1–9 各兩張、「禁」「轉」「+2」各兩張;另有「換色」與「換色+4」各四張,共 108 張。
  - 出牌:跟桌上最上面那張同顏色、同數字或同符號就能出;「換色」「換色+4」隨時能出,出的人指定下一個顏色。
  - 「禁」:下一家跳過。「轉」:出牌方向反過來。「+2」:下一家抽 2 張並跳過。「換色+4」:下一家抽 4 張並跳過。
  - 沒有牌能出就抽一張;抽到能出的可以馬上出,不能出就換下一家。
  - 剩一張時畫面會提示;先把手牌出完的人贏。牌堆抽完時,把桌上的牌(最上面那張除外)洗回去。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

PLAYERS = 4
COLORS = ("紅", "黃", "綠", "藍")
WILD = -1
SKIP, REVERSE, DRAW2, CHANGE, CHANGE4 = "禁", "轉", "+2", "換色", "換色+4"
RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()


@dataclass(frozen=True, order=True)
class Card:
    color: int          # 0..3;換色牌是 WILD
    face: str           # "0".."9" 或 禁/轉/+2/換色/換色+4
    uid: int = 0        # 同樣的牌有兩張,用來分辨

    @property
    def wild(self) -> bool:
        return self.color == WILD

    @property
    def text(self) -> str:
        return self.face if self.wild else f"{COLORS[self.color]}{self.face}"


def new_deck() -> list:
    out: list = []
    uid = 0
    for c in range(4):
        faces = ["0"] + [str(n) for n in range(1, 10)] * 2 + [SKIP, REVERSE, DRAW2] * 2
        for f in faces:
            out.append(Card(c, f, uid))
            uid += 1
    for f in [CHANGE] * 4 + [CHANGE4] * 4:
        out.append(Card(WILD, f, uid))
        uid += 1
    return out


class Game:
    def __init__(self, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        deck = new_deck()
        self.rng.shuffle(deck)
        self.hands = [sorted(deck[i * 7:(i + 1) * 7]) for i in range(PLAYERS)]
        self.stock = deck[PLAYERS * 7:]
        # 翻第一張:不能是換色牌(翻到就放回去重洗)
        while self.stock[0].wild:
            self.rng.shuffle(self.stock)
        first = self.stock.pop(0)
        self.pile = [first]
        self.color: int = first.color
        self.turn = 0
        self.dir = 1
        self.winner: Optional[int] = None
        self.drawn: Optional[Card] = None        # 這一回合剛抽到、可以馬上出的牌
        self.log: list = []

    @property
    def top(self) -> Card:
        return self.pile[-1]

    @property
    def over(self) -> bool:
        return self.winner is not None

    def can_play(self, c: Card) -> bool:
        return c.wild or c.color == self.color or c.face == self.top.face

    def options(self, p: int) -> list:
        if self.drawn is not None:
            return [self.drawn] if self.can_play(self.drawn) else []
        return [c for c in self.hands[p] if self.can_play(c)]

    def _nxt(self, steps: int = 1) -> int:
        return (self.turn + self.dir * steps) % PLAYERS

    def _draw(self, p: int, n: int) -> list:
        got = []
        for _ in range(n):
            if not self.stock:
                rest = self.pile[:-1]
                if not rest:
                    break
                self.rng.shuffle(rest)
                self.stock, self.pile = rest, [self.pile[-1]]
            got.append(self.stock.pop(0))
        self.hands[p] = sorted(self.hands[p] + got)
        return got

    def play(self, p: int, c: Card, color: Optional[int] = None) -> bool:
        if self.over or p != self.turn or c not in self.hands[p] or not self.can_play(c):
            return False
        if self.drawn is not None and c != self.drawn:
            return False
        if c.wild and color not in range(4):
            return False
        self.hands[p].remove(c)
        self.pile.append(c)
        self.color = color if (c.wild and color is not None) else c.color
        self.drawn = None
        self.log.append((p, c))
        if not self.hands[p]:
            self.winner = p
            return True
        if c.face == REVERSE:
            self.dir = -self.dir
            self.turn = self._nxt()
        elif c.face == SKIP:
            self.turn = self._nxt(2)
        elif c.face in (DRAW2, CHANGE4):
            victim = self._nxt()
            self._draw(victim, 2 if c.face == DRAW2 else 4)
            self.turn = self._nxt(2)
        else:
            self.turn = self._nxt()
        return True

    def draw(self, p: int) -> Optional[Card]:
        """沒牌可出(或不想出)時抽一張;抽到能出的可以馬上出,不出就 pass。"""
        if self.over or p != self.turn or self.drawn is not None:
            return None
        got = self._draw(p, 1)
        if not got:                               # 連桌上都沒牌可洗:直接換下一家
            self.turn = self._nxt()
            return None
        card = got[0]
        self.drawn = card
        if not self.can_play(card):
            self.drawn = None
            self.turn = self._nxt()
        return got[0]

    def pass_drawn(self, p: int) -> bool:
        if self.over or p != self.turn or self.drawn is None:
            return False
        self.drawn = None
        self.turn = self._nxt()
        return True

    # ── 電腦 ──
    def best_color(self, p: int) -> int:
        counts = [0, 0, 0, 0]
        for c in self.hands[p]:
            if not c.wild:
                counts[c.color] += 1
        return max(range(4), key=lambda k: (counts[k], -k))

    def suggest(self, p: int) -> Optional[tuple]:
        """(牌, 指定顏色) 或 None(要抽牌)。先出功能牌壓快贏的人,能不用換色牌就不用。"""
        opts = self.options(p)
        if not opts:
            return None
        nxt_small = len(self.hands[self._nxt()]) <= 2
        def key(c: Card) -> tuple:
            attack = c.face in (DRAW2, SKIP, CHANGE4) and nxt_small
            return (attack, not c.wild, c.face in (DRAW2, SKIP, REVERSE), c.face.isdigit() and int(c.face))
        c = max(opts, key=key)
        return c, (self.best_color(p) if c.wild else None)

    def ai_move(self, p: int) -> None:
        mv = self.suggest(p)
        if mv is None:
            if self.drawn is not None:
                self.pass_drawn(p)
                return
            got = self.draw(p)
            if got is not None and self.drawn is not None:
                mv = self.suggest(p)
                if mv is not None:
                    self.play(p, mv[0], mv[1])
                else:
                    self.pass_drawn(p)
            return
        self.play(p, mv[0], mv[1])
