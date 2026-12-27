# -*- coding: utf-8 -*-
"""推理晚宴:誰偷吃了生日蛋糕?(使用者 2026-12-08;線索推理,不用任何現成桌遊的名字、角色與道具)

規則(畫面上的「規則」按鈕顯示同一份):
  - 6 位嫌疑人、6 樣餐具、9 個房間,各抽一張當「答案」藏起來,其餘的牌發給你和 3 位電腦玩家。
  - 輪到你時提出一個推測(誰、用什麼、在哪裡)。從下一家開始,手上有其中任何一張的人要給你看一張;
    第一個能給的人給了就停。別人提推測時,你也會看到「誰給了牌」(但看不到是哪一張)。
  - 你確定答案時按「指認」:猜對就贏;猜錯就出局(之後只負責給別人看牌)。電腦先猜對就算你輸。
  - 推理筆記會自動記下你手上的牌和別人給你看過的牌,其他的可以自己點格子做記號。
"""
from __future__ import annotations

import random
from typing import Optional

from ..cards.players import FRIENDS

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
SUSPECTS = ("主廚阿德", "園丁小林", "管家老周", "鋼琴老師", "推理小說家", "退休船長")
TOOLS = ("湯匙", "叉子", "筷子", "吸管", "紙盤", "隔熱手套")
ROOMS = ("大廳", "廚房", "書房", "花園", "溫室", "琴房", "餐廳", "閣樓", "地窖")
CATEGORIES = (SUSPECTS, TOOLS, ROOMS)
ALL_CARDS = SUSPECTS + TOOLS + ROOMS
UNITS = ("個人", "樣餐具", "個房間")
PLAYERS = 4
NAMES = ("你", *(friend.name for friend in FRIENDS))         # 你、右家、對家、左家


class Knowledge:
    """一位玩家的推理表:每張牌在誰手上(True/False/None)與「有人給了這三張裡的一張」的線索。"""

    def __init__(self, me: int, hand: list) -> None:
        self.me = me
        self.has: dict = {c: [None] * PLAYERS for c in ALL_CARDS}
        self.clues: list = []                     # (玩家, {三張牌})
        for c in ALL_CARDS:
            self.has[c][me] = c in hand

    def held_by(self, card: str, p: int) -> None:
        for q in range(PLAYERS):
            self.has[card][q] = q == p

    def not_held(self, card: str, p: int) -> None:
        if self.has[card][p] is None:
            self.has[card][p] = False

    def propagate(self) -> None:
        changed = True
        while changed:
            changed = False
            for p, cards in self.clues:
                if any(self.has[c][p] for c in cards):
                    continue
                maybe = [c for c in cards if self.has[c][p] is not False]
                if len(maybe) == 1:
                    self.held_by(maybe[0], p)
                    changed = True

    def possible(self, cat: tuple) -> list:
        """這一類裡還可能是答案的牌(沒有人確定拿著)。"""
        return [c for c in cat if not any(self.has[c])]

    def settled(self, cat: tuple) -> Optional[str]:
        """這一類的答案已經推得出來是哪一張；還不知道是 None。"""
        left = self.possible(cat)
        return next((c for c in left if all(v is False for v in self.has[c])), left[0] if len(left) == 1 else None)

    def solved(self) -> Optional[tuple]:
        out = []
        for cat in CATEGORIES:
            p = self.possible(cat)
            sure = [c for c in p if all(v is False for v in self.has[c])]
            if sure:
                out.append(sure[0])
            elif len(p) == 1:
                out.append(p[0])
            else:
                return None
        return tuple(out)


class Game:
    def __init__(self, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        self.answer = tuple(self.rng.choice(cat) for cat in CATEGORIES)
        rest = [c for c in ALL_CARDS if c not in self.answer]
        self.rng.shuffle(rest)
        self.hands = [sorted(rest[i::PLAYERS], key=ALL_CARDS.index) for i in range(PLAYERS)]
        self.know = [Knowledge(p, self.hands[p]) for p in range(PLAYERS)]
        self.out = [False] * PLAYERS
        self.turn = 0
        self.winner: Optional[int] = None
        self.log: list = []                       # 給畫面看的文字
        self.shown_to_me: list = []               # (誰, 哪張) 別人給你看的
        self.notes: dict = {}                     # 你在筆記上點的記號:(牌, 玩家) → "✕" / "?" / "✓"

    @property
    def over(self) -> bool:
        return self.winner is not None or all(self.out)

    # ── 推測與給牌 ──
    def yours_to_show(self, p: int, trio: tuple) -> list:
        """p 這樣推測會輪到你給牌、而且你有得選時：可以給的牌。"""
        for k in range(1, PLAYERS):
            q = (p + k) % PLAYERS
            have = [c for c in trio if c in self.hands[q]]
            if have:
                return have if q == 0 and len(have) > 1 else []
        return []

    def suggest(self, p: int, trio: tuple, mine: str = "") -> tuple:
        """p 提出推測 → (給牌的人 或 None, 給的牌 或 None)。所有人的推理表都會更新。`mine` 是你選要給的牌。"""
        if self.over or p != self.turn or self.out[p]:
            return None, None
        if not (trio[0] in SUSPECTS and trio[1] in TOOLS and trio[2] in ROOMS):
            return None, None
        shower, card = None, None
        for k in range(1, PLAYERS):
            q = (p + k) % PLAYERS
            have = [c for c in trio if c in self.hands[q]]
            if have:
                shower = q
                card = mine if q == 0 and mine in have else self._choose_show(q, p, have)
                break
            for kn in self.know:                   # 大家都看到 q 沒有這三張
                for c in trio:
                    kn.not_held(c, q)
        for i, kn in enumerate(self.know):
            if shower is None or card is None:
                continue
            if i == p:
                kn.held_by(card, shower)
            elif i != shower:
                kn.clues.append((shower, set(trio)))
            kn.propagate()
        if p == 0 and shower is not None:
            self.shown_to_me.append((shower, card))
        who = NAMES[shower] if shower is not None else "沒有人"
        gave = f"給你看「{card}」" if p == 0 and card else "給了牌"
        self.log.append(f"{NAMES[p]}推測：{trio[0]}用{trio[1]}在{trio[2]}。{who}{gave}" if shower is not None
                        else f"{NAMES[p]}推測：{trio[0]}用{trio[1]}在{trio[2]}。沒有人能給牌！")
        return shower, card

    def _choose_show(self, q: int, to: int, have: list) -> str:
        """先給已經給過這個人看的,免得透露更多。你只有一張能給時也走這裡。"""
        shown = [c for c in have if self.know[to].has[c][q]]
        return shown[0] if shown else self.rng.choice(have)

    def accuse(self, p: int, trio: tuple) -> bool:
        if self.over or self.out[p]:
            return False
        ok = tuple(trio) == self.answer
        if ok:
            self.winner = p
            self.log.append(f"{NAMES[p]}指認：{'、'.join(trio)}——答對了！")
        else:
            self.out[p] = True
            self.log.append(f"{NAMES[p]}指認：{'、'.join(trio)}——猜錯，出局。")
        return ok

    def end_turn(self) -> None:
        for _ in range(PLAYERS):
            self.turn = (self.turn + 1) % PLAYERS
            if not self.out[self.turn]:
                return

    def advise(self) -> tuple:
        """給你的建議：（三張牌, 為什麼, 是不是可以指認了）。只用你自己知道的線索。"""
        known = self.know[0]
        known.propagate()
        if (sure := known.solved()) is not None:
            return sure, "線索已經夠了，答案就是這三張：按「指認」。", True
        trio, own = [], ""
        for cat in CATEGORIES:
            left = known.possible(cat)
            mine = [c for c in cat if c in self.hands[0]]
            if known.settled(cat) and mine:                         # 這一類已經知道答案：拿自己的牌陪問，別人給的一定是另外兩類
                own = mine[0]
                trio.append(own)
            else:
                trio.append(max(left, key=lambda c: (known.has[c].count(None), -cat.index(c))))
        counts = "、".join(f"{1 if known.settled(cat) else len(known.possible(cat))} {unit}" for cat, unit in zip(CATEGORIES, UNITS, strict=True))
        why = f"「{own}」在你手上，別人給你看的一定是另外的牌。" if own else "這三張的線索最少，問了收穫最大。"
        return tuple(trio), f"{why}還剩 {counts}。", False

    # ── 電腦 ──
    def ai_move(self, p: int, trio: Optional[tuple] = None, mine: str = "") -> None:
        """電腦的一回合。`trio`、`mine`：剛才 `ai_asks` 的推測，和你選要給的牌。"""
        kn = self.know[p]
        kn.propagate()
        sol = kn.solved()
        if sol is not None:
            self.accuse(p, sol)
            if not self.over:
                self.end_turn()
            return
        self.suggest(p, trio or self.ai_asks(p), mine)
        sol = kn.solved()
        if sol is not None:                       # 剛好問出來了:這一回合就指認
            self.accuse(p, sol)
        if not self.over:
            self.end_turn()

    def ai_asks(self, p: int) -> tuple:
        """電腦這次要推測的三張。"""
        return tuple(self.rng.choice(self.know[p].possible(cat) or cat) for cat in CATEGORIES)

    def result(self) -> str:
        return "win" if self.winner == 0 else "loss"
