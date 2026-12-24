"""四種牌的電腦玩家：難度，加上三個牌友各有打法（使用者 2026-12-24）。

簡單會常常隨手出牌；普通照各遊戲的 `suggest`；困難只有大老二有：算出完之後剩下的牌還要幾手才出得完。
撿紅點、牌七、換色接龍運氣成分高：試打、記牌都實測過，勝率沒有比普通高，所以不放「困難」。
電腦都不會偷看別人的牌。
"""
from __future__ import annotations

import random
from typing import Any, NamedTuple

from . import bigtwo, pickred, sevens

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


def _bigtwo(game: bigtwo.Game, p: int, level: str, rng: random.Random, friend: Friend) -> None:
    hand = game.hands[p]
    options = [c for c in bigtwo.combos(hand) if game.legal(p, c)]
    if not options:
        game.pass_turn(p)
        return
    fewest = min(len(h) for i, h in enumerate(game.hands) if i != p)
    if level == "easy" and rng.random() < _CARELESS:
        picks = [*options, None] if game.can_pass(p) else options
        cards = rng.choice(picks)
    elif level == "hard":
        now = _turns(hand)

        def worth(cards: list) -> float:
            rest = [c for c in hand if c not in cards]
            if not rest:
                return 99
            gain = now - _turns(rest)
            strong = max(bigtwo.order(c.rank) for c in cards) / 12
            lead = .35 * strong if len(cards) >= fewest else 0                 # 有人快出完：出得大一點才擋得住
            return gain - .12 * strong + lead * (1 + friend.chases) + friend.eager * .05 * strong + len(cards) * (.06 if game.last is None else 0)

        cards = max(options, key=worth)
        if game.can_pass(p) and fewest > 3 and worth(cards) < .28 - friend.eager * .06:
            cards = None                                                      # 拆牌才壓得過、又沒有人快贏：先過
    else:
        cards = game.suggest(p)
        if cards is None and friend.eager > 0 and len(hand) <= 7:            # 阿急：手牌不多就用 2 搶出牌權
            cards = min(options, key=bigtwo.rank_key)
        elif cards is not None and friend.eager < 0 and game.can_pass(p) and fewest > 5 and any(c.rank == 1 for c in cards):
            cards = None                                                      # 老穩：還早，A 先留著
    if cards is None or not game.play(p, cards):
        if not game.pass_turn(p):
            game.play(p, min(options, key=bigtwo.rank_key))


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
