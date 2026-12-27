# -*- coding: utf-8 -*-
"""橋牌(使用者 2026-12-08;簡化叫牌)。你坐南,同伴北家是電腦,東西兩家也是電腦。

規則(畫面上的「規則」按鈕顯示同一份):
  - 每人 13 張。叫牌從發牌的人開始輪流:叫一個比前面大的合約(1♣ < 1♦ < 1♥ < 1♠ < 1NT < 2♣ …),或 pass。
    有人叫了之後連續三家 pass 就結束;四家都 pass 這副重發。
  - 最後的合約由先叫出那個花色(或無王)的一方那個人當莊家;莊家的同伴是夢家,首攻之後夢家的牌攤開,
    由莊家一起打。
  - 打牌:每墩由上一墩贏的人先出。要跟出同花色,沒有才可以墊別的或用王牌吃。最大的王牌贏,沒有王牌就
    是出牌花色裡最大的贏(A 最大)。
  - 莊家一方要拿到「合約數 + 6」墩才算做成。計分採常見算法(沒有身價、沒有加倍):
    ♣♦ 每墩 20、♥♠ 每墩 30、無王第一墩 40 之後 30;成局(100 分以上)再加 300,未成局加 50;
    小滿貫加 500、大滿貫加 1000;超墩照墩數計;做不成每差一墩對方得 50。
  - 你和北家這一隊:做成自己的合約、或讓對方做不成,就算贏這一副。
  - 簡化:叫牌沒有加倍/再加倍與約定叫;電腦依大牌點(A4 K3 Q2 J1)與牌型叫牌。
"""
from __future__ import annotations

import random
from typing import Optional

from ..cards.deck import Card, deal

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
SEATS = ("南", "西", "北", "東")          # 0 南(你) 1 西 2 北(同伴) 3 東;出牌順時針 南→西→北→東
STRAINS = ("♣", "♦", "♥", "♠", "NT")      # 0..3 花色(對應 Card.suit),4 無王
NT = 4


def rank(c: Card) -> int:
    return 14 if c.rank == 1 else c.rank


def hcp(hand) -> int:
    return sum({14: 4, 13: 3, 12: 2, 11: 1}.get(rank(c), 0) for c in hand)


def suit_len(hand, s: int) -> int:
    return sum(1 for c in hand if c.suit == s)


def balanced(hand) -> bool:
    lens = sorted(suit_len(hand, s) for s in range(4))
    return lens[0] >= 2 and lens[-1] <= 5 and lens.count(2) <= 1


def bid_text(bid) -> str:
    return "Pass" if bid is None else f"{bid[0]}{STRAINS[bid[1]]}"


def bid_key(bid) -> int:
    return bid[0] * 5 + bid[1]


def team(p: int) -> int:
    return p % 2                       # 0 南北、1 東西


class Game:
    def __init__(self, rng: Optional[random.Random] = None, dealer: int = 0) -> None:
        self.rng = rng or random.Random()
        self.dealer = dealer
        self._deal()

    def _deal(self) -> None:
        hands, _ = deal(self.rng, 4, 13)
        self.hands = [sorted(h, key=lambda c: (c.suit, rank(c))) for h in hands]
        self.bids: list = []                # (玩家, bid 或 None)
        self.turn: int = self.dealer
        self.phase = "bidding"
        self.contract: Optional[tuple] = None   # (level, strain)
        self.declarer: Optional[int] = None
        self.trick: list = []               # [(玩家, 牌)]
        self.tricks_won = [0, 0]            # 南北、東西
        self.last_trick: list = []
        self.voids: set = set()             # (玩家, 花色):大家都看到他沒有跟
        self.leader: Optional[int] = None
        self.passed_out = False

    # ── 叫牌 ──
    def highest(self) -> Optional[tuple]:
        for _p, b in reversed(self.bids):
            if b is not None:
                return b
        return None

    def legal_bid(self, bid) -> bool:
        if bid is None:
            return True
        lv, st = bid
        if not (1 <= lv <= 7 and 0 <= st <= 4):
            return False
        h = self.highest()
        return h is None or bid_key(bid) > bid_key(h)

    def bid(self, p: int, bid) -> bool:
        if self.phase != "bidding" or p != self.turn or not self.legal_bid(bid):
            return False
        self.bids.append((p, bid))
        self.turn = (p + 1) % 4
        passes = 0
        for _q, b in reversed(self.bids):
            if b is None:
                passes += 1
            else:
                break
        if len(self.bids) >= 4 and passes == 4 and self.highest() is None:
            self.dealer = (self.dealer + 1) % 4
            self._deal()
            self.passed_out = True                       # 四家 pass:重發(要在發牌之後記,發牌會清掉)
            return True
        if self.highest() is not None and passes == 3:
            self._start_play()
        return True

    def _start_play(self) -> None:
        h = self.highest()
        if h is None:
            return
        lv, st = h
        winner_side = next(team(p) for p, b in reversed(self.bids) if b is not None)
        self.contract = (lv, st)
        decl = next(p for p, b in self.bids if b is not None and b[1] == st and team(p) == winner_side)
        self.declarer = decl
        self.phase = "play"
        self.leader = (decl + 1) % 4
        self.turn = (decl + 1) % 4

    @property
    def dummy(self) -> Optional[int]:
        return None if self.declarer is None else (self.declarer + 2) % 4

    @property
    def dummy_visible(self) -> bool:
        return self.phase in ("play", "over") and (len(self.last_trick) > 0 or len(self.trick) > 0 or
                                                   sum(self.tricks_won) > 0)

    def ai_bid(self, p: int):
        return self.think_bid(p)[0]

    def _shown(self, q: int) -> tuple:
        """從 q 叫過的牌推估：(大牌點大約幾點, 每種花色大約幾張)。只看叫牌，不看牌。"""
        pts, lens, said, last = 0, [0] * 4, False, None
        for k, (who, b) in enumerate(self.bids):
            if b is None:
                continue
            if who == q:
                lv, st = b
                mate = [x for w, x in self.bids[:k] if w == (q + 2) % 4 and x is not None]
                jump = lv - (last[0] + (st <= last[1]) if last else 1)
                if not said and not mate:                           # 開叫、爭叫
                    pts = {1: 16, 2: 20}.get(lv, 23) if st == NT else 10 if last else 13
                    if st != NT:
                        lens[st] = 5
                elif st == NT and mate and mate[-1][1] == NT:       # 接同伴的無王：剛好湊到成局
                    pts = max(pts, 26 - {1: 16, 2: 20}.get(mate[0][0], 16) if mate[0][1] == NT else 11)
                elif st == NT:
                    pts = max(pts + 2 * jump, {1: 8, 2: 11, 3: 12}.get(lv, 16))
                elif mate and mate[-1][1] == st:                    # 支持同伴
                    lens[st] = max(lens[st], 4 if jump > 0 else 3)
                    pts = pts + 3 * min(jump, 2) if said else 11 if jump == 1 else 8 if jump <= 0 else 12
                else:
                    pts = pts + 3 * min(max(jump, 0), 2) if said else 8 if lv == 1 else 11
                    lens[st] = 6 if lens[st] else 4 if lv == 1 else 5
                said = True
            last = b
        return pts, lens

    def think_bid(self, p: int) -> tuple:
        """(叫什麼, 為什麼)。電腦叫牌和提示用同一套：兩家大約合起來幾點、合起來哪門最長，夠做幾線才叫幾線。"""
        hand = self.hands[p]
        pts, lens = hcp(hand), [suit_len(hand, s) for s in range(4)]
        high = self.highest()
        ours = high is not None and next(team(q) for q, b in reversed(self.bids) if b is not None) == team(p)
        mate = [b for q, b in self.bids if q == (p + 2) % 4 and b is not None]
        mine = [b for q, b in self.bids if q == p and b is not None]
        longest = max(range(4), key=lambda s: (lens[s], s))
        have, suit = f"大牌點 {pts}", f"{STRAINS[longest]} 有 {lens[longest]} 張"

        def low(st: int) -> int:                                     # 這門現在最低要叫到幾線
            return 1 if high is None else high[0] + (st <= high[1])

        if not mate:
            if mine:
                if not ours and lens[mine[0][1] % 4] >= 6 and mine[0][1] != NT and pts >= 14 and low(mine[0][1]) <= 2:
                    return (low(mine[0][1]), mine[0][1]), f"{have}，{STRAINS[mine[0][1]]} 有 {lens[mine[0][1]]} 張，還可以再叫一次。"
                return None, "你已經叫過了，同伴沒有接，就停在這裡。"
            if high is None:
                if balanced(hand) and (15 <= pts <= 17 or 20 <= pts <= 21):
                    return (1 if pts <= 17 else 2, NT), f"{have}，牌型平均：開叫無王。"
                if pts >= 12 or (pts >= 10 and lens[longest] >= 6):
                    return (1, longest), f"{have}，夠開叫；{suit}，最長。"
                return None, f"{have}，不到 12 點，還不夠開叫。"
            if 15 <= pts <= 18 and balanced(hand) and low(NT) == 1:
                return (1, NT), f"{have}，牌型平均：搶叫無王。"
            level = low(longest)
            if (level == 1 and lens[longest] >= 5 and pts >= 9) or (level == 2 and lens[longest] >= 6 and pts >= 11):
                return (level, longest), f"{suit}，{have}：可以搶叫。"
            return None, f"{have}，{suit}，搶叫要更好的牌。"

        partner, shown = self._shown((p + 2) % 4)
        fits = [s for s in range(4) if lens[s] + shown[s] >= 8]
        fit = max(fits, key=lambda s: (s >= 2, lens[s] + shown[s], s)) if fits else None
        total = pts + partner
        ruff = sum({0: 4, 1: 2}.get(n, 0) for s, n in enumerate(lens) if s != fit) if fit is not None else 0
        about = f"{have}，同伴大約 {partner} 點"
        if fit is None or (fit < 2 and total >= 25 and min(lens) >= 2):      # 低花合得來但點數夠：打無王只要九墩
            st, need = NT, (17, 21, 25, 31, 32, 33, 37)
        else:
            st, need = fit, (0, 17, 22, 25, 28, 32, 36)
        points = total + (ruff if st != NT else 0)
        most = sum(1 for n in need if points >= n)                   # 做得到幾線
        game = 3 if st == NT else 4 if st >= 2 else 5
        name = "無王" if st == NT else f"{STRAINS[st]}（兩家至少 {lens[st] + shown[st]} 張）"
        now = high[0] * (20 if high[1] < 2 else 30) + 10 * (high[1] == NT) if high is not None else 0
        if ours and (now >= 100 or (high is not None and high[1] == st and most <= high[0])) and most < 6:
            return None, f"{about}，叫到這裡剛好。"
        if most >= game:
            level = max(most if most >= 6 else game, low(st))
            if level <= max(most, game):
                return (level, st), f"{about}，夠做成局：叫 {name}。" if level < 6 else f"{about}，牌力很強：叫滿貫。"
            return None, f"{about}，再往上叫就太高了。"
        if not mine and st == NT:                                    # 第一次回答同伴、還沒找到合的花色
            new = [s for s in range(4) if lens[s] >= (4 if low(s) == 1 else 5) and not shown[s]]
            new = [s for s in new if low(s) == 1 and pts >= 6 or low(s) == 2 and pts >= 10]
            if new and mate[-1][1] != NT:
                s = max(new, key=lambda n: (lens[n], -n))
                return (low(s), s), f"{have}，回答同伴：{STRAINS[s]} 有 {lens[s]} 張。"
        if mine and ours and st == NT and lens[mine[0][1] % 4] >= 6 and mine[0][1] != NT and low(mine[0][1]) <= 2:
            return (low(mine[0][1]), mine[0][1]), f"{STRAINS[mine[0][1]]} 有 {lens[mine[0][1]]} 張，再叫一次自己的長花色。"
        if low(st) <= most and pts >= 5 and (not ours or high is None or high[1] != st or most > high[0]):
            if ours and st == NT and high is not None and high[1] == NT and most <= high[0]:
                return None, f"{about}，叫到這裡剛好。"
            level = most if ours and st != NT and most == game - 1 else low(st)
            return (level, st), f"{about}：{'支持同伴，' if shown[st % 4] and st != NT else ''}叫 {name}。"
        return None, f"{about}，同伴叫的已經夠高了。" if pts >= 6 else f"{have}，不到 6 點，幫不上同伴。"

    # ── 打牌 ──
    def controller(self, p: int) -> int:
        """誰在幫 p 出牌(夢家由莊家出)。"""
        return self.declarer if (p == self.dummy and self.declarer is not None) else p

    def legal_cards(self, p: int) -> list:
        hand = self.hands[p]
        if self.trick:
            lead = self.trick[0][1].suit
            same = [c for c in hand if c.suit == lead]
            if same:
                return same
        return list(hand)

    def play(self, p: int, c: Card) -> bool:
        if self.phase != "play" or p != self.turn or c not in self.legal_cards(p):
            return False
        self.hands[p].remove(c)
        if self.trick and c.suit != self.trick[0][1].suit:
            self.voids = {*self.voids, (p, self.trick[0][1].suit)}
        self.trick.append((p, c))
        if len(self.trick) == 4:
            w = self._trick_winner()
            self.tricks_won[team(w)] += 1
            self.last_trick = self.trick
            self.trick = []
            self.leader = self.turn = w
            if not any(self.hands):
                self.phase = "over"
        else:
            self.turn = (p + 1) % 4
        return True

    def _trick_winner(self) -> int:
        trump = self.contract[1] if self.contract and self.contract[1] < 4 else None
        lead = self.trick[0][1].suit

        def power(pc):
            c = pc[1]
            if trump is not None and c.suit == trump:
                return 200 + rank(c)
            return 100 + rank(c) if c.suit == lead else rank(c)
        return max(self.trick, key=power)[0]

    def ai_card(self, p: int) -> Card:
        return self.think_card(p)[0]

    # 想得深一點:把看不到的牌照「可能的樣子」發幾次,每張能出的牌都照基本打法打到底,選平均拿最多墩的
    def _copy(self) -> "Game":
        g = Game.__new__(Game)
        g.__dict__.update(self.__dict__)
        g.hands, g.trick, g.tricks_won = [list(h) for h in self.hands], list(self.trick), list(self.tricks_won)
        return g

    def _guess(self, p: int, rng: random.Random) -> dict:
        """看不到的牌隨機分給看不到的人;已經知道沒有某花色的人不會分到。不看真正的分布。"""
        see = {p}
        if self.dummy is not None and (self.dummy_visible or p == self.declarer):
            see.add(self.dummy)
        if self.declarer is not None and p == self.dummy:
            see.add(self.declarer)
        hidden = [q for q in range(4) if q not in see]
        pool = [c for q in hidden for c in self.hands[q]]
        voids = self.voids
        for tries in range(6):
            rng.shuffle(pool)
            room, dealt = {q: len(self.hands[q]) for q in hidden}, {q: [] for q in hidden}
            for c in sorted(pool, key=lambda c: -sum((q, c.suit) in voids for q in hidden)):
                who = [q for q in hidden if len(dealt[q]) < room[q] and (tries == 5 or (q, c.suit) not in voids)]
                if not who:
                    break
                dealt[rng.choices(who, [room[q] - len(dealt[q]) for q in who])[0]].append(c)
            else:
                return dealt
        return {}

    def clever_card(self, p: int, rng: random.Random, samples: int = 10) -> tuple:
        """(出哪張, 為什麼)。視窗裡的電腦和提示用這個。"""
        plain, why = self.think_card(p)
        cards = self.legal_cards(p)
        if len(cards) == 1:
            return plain, "只有這張能出。"
        got = dict.fromkeys(cards, 0)
        for _ in range(samples):
            dealt = self._guess(p, rng)
            for c in cards:
                g = self._copy()
                for q, hand in dealt.items():
                    g.hands[q] = list(hand)
                g.play(p, c)
                while g.phase != "over":
                    g.play(g.turn, g.ai_card(g.turn))
                got[c] += g.tricks_won[team(p)]
        best = max(cards, key=lambda c: (got[c], c == plain, -rank(c)))
        if best == plain:
            return plain, why
        more = (got[best] - got[plain]) / samples
        return best, f"看不到的牌試排了 {samples} 種，這張平均多拿 {more:.1f} 墩。" if more else "幾種可能都試過，這張一樣好又比較省大牌。"

    def think_card(self, p: int) -> tuple:
        """(出哪張, 為什麼)。只看自己的牌和桌上的牌。"""
        cards = self.legal_cards(p)
        trump = self.contract[1] if self.contract and self.contract[1] < 4 else None
        if not self.trick:                                  # 首攻/領出:最長花色的最大(有連張)或第四大
            by = {}
            for c in cards:
                by.setdefault(c.suit, []).append(c)
            decl = self.declarer if self.declarer is not None else 0
            suit = max(by, key=lambda s: (len(by[s]) - (3 if s == trump and team(p) != team(decl) else 0),
                                          max(rank(c) for c in by[s])))
            cs = sorted(by[suit], key=rank, reverse=True)
            if len(cs) >= 2 and rank(cs[0]) - rank(cs[1]) == 1:
                return cs[0], "最長的花色，上面兩張連著：從最大的出。"
            return cs[min(3, len(cs) - 1)], "從最長的花色出，先留住大牌。"
        partner_winning = False
        cur = self._winner_so_far()
        if cur is not None and team(cur) == team(p):
            partner_winning = True
        lead = self.trick[0][1].suit
        follow = [c for c in cards if c.suit == lead]
        beat = [c for c in cards if self._would_win(p, c)]
        if partner_winning or not beat:
            return (min(cards, key=lambda c: (c.suit == trump, rank(c))),
                    "這一墩同伴會贏，出小的就好。" if partner_winning else "贏不了這一墩，出最小的。")
        if follow and len(self.trick) == 1 and rank(max(follow, key=rank)) < 13:
            return min(follow, key=rank), "第二家先出小，後面還有同伴。"
        best = min(beat, key=lambda c: (c.suit == trump, rank(c)))
        return best, "沒有這個花色，用最小的王牌吃。" if best.suit == trump and lead != trump else "用剛好贏得過的那張拿這一墩。"

    def _winner_so_far(self) -> Optional[int]:
        if not self.trick:
            return None
        saved = self.trick
        w = self._trick_winner()
        self.trick = saved
        return w

    def _would_win(self, p: int, c: Card) -> bool:
        self.trick.append((p, c))
        w = self._trick_winner()
        self.trick.pop()
        return w == p

    # ── 結算 ──
    def score(self) -> tuple:
        """(南北得分, 東西得分, 做成了嗎)。"""
        if self.contract is None or self.declarer is None:
            return 0, 0, False
        lv, st = self.contract
        side = team(self.declarer)
        made = self.tricks_won[side] - 6
        pts = [0, 0]
        if made >= lv:
            per = 20 if st < 2 else 30
            base = per * lv + (10 if st == NT else 0)
            total = base + (made - lv) * per + (300 if base >= 100 else 50)
            if lv == 6:
                total += 500
            elif lv == 7:
                total += 1000
            pts[side] = total
            return pts[0], pts[1], True
        pts[1 - side] = 50 * (lv - made)
        return pts[0], pts[1], False

    def result(self) -> str:
        ns, ew, _made = self.score()
        return "win" if ns > ew else "loss"
