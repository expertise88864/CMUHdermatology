"""大老二一局打完的一句回顧（使用者 2026-12-27）：最後是誰拿到出牌權、你那時擋不擋得住。只說打過的事實，不猜。"""
from __future__ import annotations

from . import bigtwo
from .deck import Card


def _said(cards: list[Card]) -> str:
    """「♠2」「一對 K」「順子」。"""
    if len(cards) == 1:
        return cards[0].text
    if len(cards) == 2:
        return f"一對 {cards[0].rank_text}"
    kind = bigtwo.classify(cards)
    return bigtwo.KIND_NAME[kind[0]] if kind else ""


def _options(hand: list[Card], last: list[Card] | None) -> list[list[Card]]:
    """`hand` 壓得過 `last` 的出法；`last` 是 None 就是自由出牌。"""
    out = []
    old = bigtwo.classify(last) if last else None
    for cards in bigtwo.combos(hand):
        kind = bigtwo.classify(cards)
        if kind and (old is None or last and len(cards) == len(last) and bigtwo.beats(kind, old)):
            out.append(cards)
    return out


def look_back(game: bigtwo.Game, names: tuple[str, ...]) -> str:
    """這一局怎麼分出勝負的；大家都收手、說不出什麼時是空的。"""
    winner, log = game.winner, game.log
    if winner is None or not log or game.hands[winner]:
        return ""
    me, name = 0, names[winner]
    other = max((i for i, (p, cards) in enumerate(log) if p != winner and cards), default=-1)       # 別人最後一次出牌
    run = [i for i in range(other + 1, len(log)) if log[i][1]]                                       # 之後都是贏的人在出
    mine = list(game.hands[me]) + [c for p, cards in log[other + 1:] if p == me and cards for c in cards]
    if len(run) >= 2:
        told = f"{name}用 {_said(log[run[0]][1])} 拿到出牌權，{f'之後連出 {len(run) - 1} 手，沒有人接' if len(run) > 2 else '接著把最後一手出完'}。"
        if winner == me or me in game.out:
            return told
        for i in range(run[0] + 1, len(log)):                                                       # 你有得壓卻過了
            if log[i] == (me, None):
                last = next(log[k][1] for k in range(i - 1, -1, -1) if log[k][1])
                could = _options(mine, last)
                if could:
                    return f"{told}你那時有{_said(min(could, key=bigtwo.rank_key))} 可以壓。"
        return told
    if other < 0 or winner == me:
        return ""
    who, cards = log[other]
    if who != me:
        return f"{names[who]}出{_said(cards)}，{name}剛好接著出完。"
    told = f"你出{_said(cards)}，{name}剛好接著出完。"
    held = sorted([*mine, *cards], key=bigtwo.value)
    led = other == 0 or all(c is None for _p, c in log[max(0, other - 3):other]) and other >= 3
    if led and len(cards) == 1:
        rest = [c for c in _options(held, None) if len(c) > 1]
        if rest:
            return f"{told}那時改出{_said(max(rest, key=lambda c: (len(c), bigtwo.rank_key(c))))}，{name}就接不了。"
    return told
