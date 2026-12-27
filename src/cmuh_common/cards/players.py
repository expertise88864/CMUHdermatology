"""四種牌的電腦玩家：難度，加上三個牌友各有打法（使用者 2026-12-24）。

簡單會常常隨手出牌；普通照各遊戲的 `suggest`；困難只有大老二有：算出完之後剩下的牌還要幾手才出得完。
撿紅點、牌七、換色接龍運氣成分高：試打、記牌都實測過，勝率沒有比普通高，所以不放「困難」。
電腦都不會偷看別人的牌。
"""
from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any, NamedTuple

from . import bigtwo, pickred, sevens
from .deck import new_deck
from .match import Match, points

LEVELS = {"easy": "簡單", "normal": "普通", "hard": "困難"}
_CARELESS = 0.45                    # 簡單：這個比例隨手出


def levels(game_id: str) -> dict[str, str]:
    """這個遊戲有哪些難度。"""
    return LEVELS if game_id == "bigtwo" else {k: LEVELS[k] for k in ("easy", "normal")}


def about(game_id: str) -> str:
    """規則最後面的牌友介紹。"""
    lines = "、".join(f"{f.name}{f.note}" for f in FRIENDS)
    more = "困難：會算剩下的牌還要幾手才出得完。\n" if game_id == "bigtwo" else ""
    return f"牌友：{lines}。\n簡單：常常隨手出牌。\n普通：照基本打法。\n{more}電腦都看不到別人的牌。"


class Friend(NamedTuple):
    name: str
    note: str
    eager: float                    # 正的愛搶快、出大牌；負的愛留牌
    chases: float                   # 多在意擋住快贏的人


#: 座位 1～3：右家、對家、左家
FRIENDS = (Friend("阿急", "愛搶快", 1.0, 0.0), Friend("老穩", "愛留大牌", -1.0, .5), Friend("小算", "專擋快贏的人", 0.0, 1.5))


def move(game: Any, p: int, level: str, rng: random.Random) -> None:
    """電腦 `p` 出一手。"""
    from ..tablegames import colorcard
    friend = FRIENDS[(p - 1) % 3]
    if isinstance(game, bigtwo.Game):
        _bigtwo(game, p, level, rng, friend)
    elif isinstance(game, pickred.Game):
        _pickred(game, p, level, rng, friend)
    elif isinstance(game, sevens.Game):
        _sevens(game, p, level, rng, friend)
    elif isinstance(game, colorcard.Game):
        _colorcard(game, p, level, rng, friend)


# ── 大老二 ────────────────────────────────────────────────────────────

def _turns(hand: list) -> float:
    """這手牌大約還要幾手才出得完：先拆出五張和對子，剩下的算單張；大牌算半手（出得去又拿回出牌權）。"""
    left, turns = list(hand), 0.0
    while len(left) >= 5:
        fives = [c for c in bigtwo.combos(left) if len(c) == 5]
        if not fives:
            break
        best = min(fives, key=lambda c: (sum(1 for x in c if x.rank == 2), bigtwo.rank_key(c)))
        left = [c for c in left if c not in best]
        turns += .8
    ranks: dict[int, list] = {}
    for c in left:
        ranks.setdefault(c.rank, []).append(c)
    for rank, cards in ranks.items():
        top = bigtwo.order(rank)
        cost = .4 if rank == 2 else .75 if rank == 1 else 1.1 - top * .015
        turns += cost * ((len(cards) + 1) // 2)
    return turns


_NOBODY = Friend("你", "", 0.0, .5)          # 給你的提示：不帶任何牌友的個性


def advice(game: bigtwo.Game, level: str) -> list | None:
    """大老二給你的提示，跟著難度走：選困難就用困難的算法。None = 過。"""
    return _pick(game, 0, "hard" if level == "hard" else "normal", random.Random(0), _NOBODY)


def _bigtwo(game: bigtwo.Game, p: int, level: str, rng: random.Random, friend: Friend) -> None:
    cards = _pick(game, p, level, rng, friend)
    if (cards is None or not game.play(p, cards)) and not game.pass_turn(p):
        game.play(p, min(game.options(p), key=bigtwo.rank_key))


def _top(game: bigtwo.Game, p: int, cards: list) -> bool:
    """看打過的牌就知道，外面沒有人壓得過這張單張或這一對。"""
    gone = {c for _who, played in game.log for c in played or ()} | set(game.hands[p])
    above = [c for c in new_deck() if c not in gone and bigtwo.value(c) > bigtwo.value(cards[-1])]
    return not above if len(cards) == 1 else not any(n >= 2 for n in Counter(c.rank for c in above).values())


def _run_out(game: bigtwo.Game, p: int, options: list) -> list | None:
    """小算記得大牌出過哪些：剩下的牌最多只有一手會被壓過時，先出壓不過的，最後才出那一手。"""
    hand, ranks = game.hands[p], {}
    if len(hand) > 7:
        return None
    for c in hand:
        ranks.setdefault(c.rank, []).append(c)
    groups = [cards[k:k + 2] for cards in ranks.values() for k in range(0, len(cards), 2)]
    sure = [cards for cards in groups if _top(game, p, cards)]
    ready = [cards for cards in sure if cards in options]
    return min(ready, key=bigtwo.rank_key) if ready and len(groups) - len(sure) <= 1 else None


def _patient(game: bigtwo.Game, p: int, options: list) -> list | None:
    """老穩：還沒有人快出完時，五張的牌不拆、A 和 2 先留著；沒有別的就過。"""
    fives = [c for c in bigtwo.combos(game.hands[p]) if len(c) == 5]
    keep = set(min(fives, key=bigtwo.rank_key)) if fives else set()
    spare = [c for c in options if all(x.rank > 2 for x in c) and (len(c) == 5 or not keep & set(c))]
    return min(spare, key=bigtwo.rank_key) if spare else None


def _pick(game: bigtwo.Game, p: int, level: str, rng: random.Random, friend: Friend) -> list | None:
    """這一手出什麼；None = 過。"""
    hand, options = game.hands[p], game.options(p)
    if not options:
        return None
    fewest = min(game.rivals(p))
    if level == "easy" and rng.random() < _CARELESS:
        picks = [*options, None] if game.can_pass(p) else options
        return rng.choice(picks)
    if level == "hard":
        now = _turns(hand)

        def worth(cards: list) -> float:
            rest = [c for c in hand if c not in cards]
            if not rest:
                return 99
            gain = now - _turns(rest)
            strong = max(bigtwo.order(c.rank) for c in cards) / 12
            lead = .35 * strong if len(cards) >= fewest else 0                 # 有人快出完：出得大一點才擋得住
            return gain - .12 * strong + lead * (1 + friend.chases) + max(0, friend.eager) * .18 * strong + len(cards) * (.06 if game.last is None else 0)

        if friend.eager < 0 and fewest > 4 and len(hand) > 6:                  # 老穩：A 和 2 先留著
            options = [c for c in options if all(x.rank > 2 for x in c)] or options
        cards = max(options, key=worth)
        if game.can_pass(p) and fewest > 3 and worth(cards) < .28 - friend.eager * .06:
            cards = None                                                      # 拆牌才壓得過、又沒有人快贏：先過
    else:
        cards = game.suggest(p)
        best = _run_out(game, p, options) if friend.chases > 1 else None
        if best:
            return best
        if cards is None and friend.eager > 0 and len(hand) <= 10:           # 阿急：早早就用 2 搶出牌權
            cards = min(options, key=bigtwo.rank_key)
        elif friend.chases > 1 and game.last is not None and fewest <= len(game.last[0]) < 5:
            cards = max(options, key=bigtwo.rank_key)                         # 小算：這一手被接走就有人出完，出最大的擋
        elif cards is not None and friend.eager < 0 and game.last is not None and fewest > 4:
            cards = _patient(game, p, options)
    return cards


# ── 三局一場：加碼、收手 ──────────────────────────────────────────────

_RAISE = {"阿急": .27, "老穩": .43, "小算": .4}


def chance(game: bigtwo.Game, p: int) -> float:
    """這一局大約有幾成會贏：看自己還要幾手、別家最少剩幾張。算式是用電腦自己打的 420 局、16,394 個牌面定的。"""
    hand = game.hands[p]
    x = -.55 - .354 * _turns(hand) + .0615 * len(hand) + .086 * min(min(game.rivals(p)), 8) + .5 * (game.last is None)
    return 1 / (1 + math.exp(-x))


def stakes(match: Match, game: bigtwo.Game, p: int) -> str:
    """出牌之前先想：`raise` 加碼、`fold` 收手，都不要是空字串。"""
    friend, hand = FRIENDS[(p - 1) % 3], game.hands[p]
    if match.can_fold(game, p):
        won, left = chance(game, p), max(1, len(hand) - min(game.rivals(p)) // 2)
        if won * 14 - (1 - won) * points(left) < -points(len(hand)) / 2:
            return "fold"
    if match.can_raise(game, p) and (friend.eager <= 0 or len(hand) <= 6) and chance(game, p) >= _RAISE[friend.name]:
        return "raise"
    return ""


# ── 運氣成分高的三種：只有簡單、普通 ──────────────────────────────────

def _pickred(game: pickred.Game, p: int, level: str, rng: random.Random, friend: Friend) -> None:
    hand = game.hands[p]
    options = [(c, t) for c in hand for t in (game.targets(c) or [None])]
    card, target = game.suggest(p)
    if level == "easy" and rng.random() < _CARELESS:
        card, target = rng.choice(options)
    elif target is not None and friend.chases > 1:                             # 小算：分數差不多時，撿走別人最想要的
        best = pickred.points(card) + pickred.points(target)
        near = [(c, t) for c, t in options if t is not None and pickred.points(c) + pickred.points(t) >= best - 2]
        card, target = max(near, key=lambda o: pickred.points(o[1]))
    game.play(p, card, target, name=friend.name)


def _sevens(game: sevens.Game, p: int, level: str, rng: random.Random, friend: Friend) -> None:
    options, hand = game.options(p), game.hands[p]
    card, cover = game.suggest(p)
    if level == "easy" and rng.random() < _CARELESS:
        card = rng.choice(options or hand)
    elif options and friend.eager < 0:                                         # 老穩：7 先扣著，不幫別人開路
        rest = [c for c in options if c.rank != 7]
        card = card if card in rest or not rest else max(rest, key=lambda c: abs(c.rank - 7))
    (game.cover if cover else game.play)(p, card)


def _colorcard(game: Any, p: int, level: str, rng: random.Random, friend: Friend) -> None:
    if not game.options(p):
        if game.drawn is None:
            game.draw(p)
        if game.turn != p or game.over:
            return
        if not game.options(p):
            game.pass_drawn(p)
            return
    options = [(c, color) for c in dict.fromkeys(game.options(p)) for color in (range(4) if c.wild else (None,))]
    pick = game.suggest(p)
    if level == "easy" and rng.random() < _CARELESS:
        pick = rng.choice(options)
    elif friend.eager > 0:                                                     # 阿急：功能牌有就出
        pick = next((o for o in options if not o[0].wild and not o[0].face.isdigit()), pick)
    game.play(p, *pick)
