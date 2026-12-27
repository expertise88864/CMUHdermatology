"""麻將的電腦和提示（使用者 2026-12-27）。只看自己的手牌和桌上看得到的牌。

- 阿急見牌就吃碰，胡小牌也好；老穩儘量不吃碰，有人快胡就打安全牌；小算會算哪張打出去之後有用的牌最多。
- 困難：三位都會算有用的牌，也都會防守。提示用同樣的算法，說得出理由。
"""
from __future__ import annotations

from collections import Counter
from typing import Any, NamedTuple, Optional

from . import mahjong as mj

LEVELS = {"normal": "普通", "hard": "困難"}


class Style(NamedTuple):
    counts: bool                    # 會算有用的牌還剩幾張
    eager: bool                     # 能碰就碰
    closed: bool                    # 儘量不吃碰
    careful: bool                   # 有人快胡時打安全牌


STYLES = (Style(True, False, False, True), Style(False, True, False, False), Style(True, False, True, True), Style(True, False, False, False))
HARD = Style(True, False, False, True)
ABOUT = ("牌友：阿急見牌就吃碰，老穩儘量不吃碰、有人快胡就打安全牌，小算會算哪張最有用。\n"
         "困難：三位都會算有用的牌還剩幾張，也都會防守。電腦都看不到別人的牌。")


def style(p: int, level: str) -> Style:
    return HARD if level == "hard" else STYLES[p]


# ── 桌上看得到的 ──
def seen(game: Any, p: int) -> Counter:
    """`p` 看得到的牌各有幾張：自己的手牌、大家打出去和吃碰槓的。"""
    return Counter([*game.hands[p], *(t for row in game.discards for t in row), *(t for melds in game.melds for m in melds for t in m.tiles)])


def left(game: Any, p: int, tiles: Any) -> int:
    """這些牌還有幾張沒看到。"""
    known = seen(game, p)
    return sum(4 - known[t] for t in tiles)


def useful(hand: list[int], melds: int) -> tuple[int, list[int]]:
    """(向聽數, 摸到哪些牌會更近一步)。"""
    now = mj.shanten(hand, melds)
    near = {t + d for t in hand if t < 27 for d in (-2, -1, 0, 1, 2) if (t + d) // 9 == t // 9 and t + d >= 0} | {t for t in hand if t >= 27}
    wants = [t for t in sorted(near) if hand.count(t) < 4 and mj.shanten([*hand, t], melds) < now]
    return (now, wants) if now or wants else (1, [])         # 等的牌四張都在自己手上：不算聽牌


def _without(hand: list[int], *tiles: int) -> list[int]:
    rest = list(hand)
    for t in tiles:
        rest.remove(t)
    return rest


# ── 打哪一張 ──
class Choice(NamedTuple):
    tile: int
    shanten: int                    # 打出去之後還差幾步；0 是聽牌
    wants: list[int]                # 之後哪些牌有用
    count: int                      # 那些牌還有幾張沒看到


def choices(game: Any, p: int) -> list[Choice]:
    """每一張打出去會怎樣，最好的在前面。"""
    hand, melds, known = game.hands[p], len(game.melds[p]), seen(game, p)
    out = []
    for t in sorted(set(hand)):
        now, wants = useful(_without(hand, t), melds)
        out.append(Choice(t, now, wants, sum(4 - known[w] for w in wants)))
    return sorted(out, key=lambda c: (c.shanten, -c.count, _keep(hand, c.tile)))


def _keep(hand: list[int], t: int) -> tuple:
    """一樣好的時候先打哪張：字牌、沒有鄰居的、靠邊的先走。"""
    lonely = hand.count(t) == 1 and not any(u != t and abs(t - u) <= 2 and u // 9 == t // 9 for u in hand if t < 27)
    return t < 27, not lonely, -abs(t % 9 - 4) if t < 27 else 0


def _plain(game: Any, p: int) -> int:
    """不算剩幾張：離胡最近的，一樣時先打字牌、沒有鄰居的、別人打過的。"""
    hand, melds, known = game.hands[p], len(game.melds[p]), Counter(t for row in game.discards for t in row)
    return min(sorted(set(hand)), key=lambda t: (mj.shanten(_without(hand, t), melds), *_keep(hand, t)[:2], -known[t], _keep(hand, t)[2]))


def danger(game: Any, p: int) -> list[int]:
    """看起來快胡的人：吃碰三組以上。"""
    return [q for q in range(mj.PLAYERS) if q != p and sum(m.open for m in game.melds[q]) >= 3]


def _risk(game: Any, p: int, t: int, near: list[int]) -> float:
    """打這張有多危險：那個人自己打過的最安全，桌上看得到越多張越安全，字牌比中間的牌安全。"""
    known = seen(game, p)[t]
    middle = 1.0 if t >= 27 else 2.0 + (4 - abs(t % 9 - 4)) * .5
    return sum(0.0 if t in game.discards[q] else middle * (4 - known) / 3 for q in near)


def discard(game: Any, p: int, level: str = "normal") -> int:
    how = style(p, level)
    ways = choices(game, p) if how.counts or how.careful else []
    best = ways[0].tile if how.counts else _plain(game, p)
    if how.careful and ways[0].shanten >= 2:                    # 自己還很遠：有人快胡就不要送牌
        near = danger(game, p)
        if near:
            return min(game.hands[p], key=lambda t: (_risk(game, p, t, near), t))
    return best


# ── 別人打的牌要不要 ──
def claim(game: Any, p: int, level: str = "normal") -> Optional[Any]:
    options = game.claim_options(p)
    if "win" in options:
        return "win"
    if not options:
        return None
    how, (_who, t) = style(p, level), game.last_discard
    hand, melds = game.hands[p], len(game.melds[p])
    now = mj.shanten(hand, melds)
    if "kong" in options and mj.shanten([x for x in hand if x != t], melds + 1) <= now:
        return "kong"                                           # 不會離胡更遠才槓：多補一張
    honour = t in mj.DRAGONS or t in (27 + game.round_wind, 27 + game.seat_wind(p))
    best: tuple[tuple[int, int], Any] | None = None
    for option in options:
        if option == "kong":
            continue
        after = _after(game, p, _without(hand, *((t, t) if option == "pung" else option[1:])), melds + 1)
        closer = after[0] < now
        if how.closed and melds == 0 and after[0] > 0 and not (option == "pung" and honour):
            closer = False                                      # 還沒開門：能聽牌才開
        if closer or option == "pung" and after[0] <= now and (honour or how.eager and now >= 2):
            if best is None or after < best[0]:
                best = after, option
    return best[1] if best else None


def _after(game: Any, p: int, hand: list[int], melds: int) -> tuple[int, int]:
    """吃碰之後還要打一張：打完最好是 (差幾步, −有用的牌剩幾張)。"""
    known = seen(game, p)
    ways = ((now, -sum(max(0, 4 - known[w]) for w in wants)) for now, wants in (useful(_without(hand, x), melds) for x in set(hand)))
    return min(ways)


# ── 輪到自己 ──
def turn(game: Any, p: int, level: str = "normal") -> tuple:
    """已經摸了牌：("win",)、("kong", 牌) 或 ("discard", 牌)。"""
    if game.can_self_win(p):
        return ("win",)
    tile = kong(game, p)
    return ("kong", tile) if tile is not None else ("discard", discard(game, p, level))


def kong(game: Any, p: int) -> Optional[int]:
    """值得槓的那張：不會離胡更遠。"""
    hand, melds = game.hands[p], len(game.melds[p])
    options = game.self_kongs(p) if game.live() > 0 else []
    now = min(mj.shanten(_without(hand, x), melds) for x in set(hand)) if options else 0
    for t in options:
        rest = [x for x in hand if x != t]
        if mj.shanten(rest, melds + (len(hand) - len(rest) == 4)) <= now:
            return int(t)
    return None


# ── 給你的提示 ──
def names(tiles: list[int], most: int = 4) -> str:
    return "、".join(mj.tile_name(t) for t in tiles[:most]) + (f"等 {len(tiles)} 種" if len(tiles) > most else "")


def advice(game: Any) -> tuple[Optional[int], str]:
    """輪到你：(建議打哪張, 為什麼)。"""
    if game.can_self_win(0):
        return None, "已經可以胡了，按「自摸」。"
    tile = kong(game, 0)
    if tile is not None:
        return None, f"可以槓「{mj.tile_name(tile)}」：不影響手牌，又多補一張。"
    best = choices(game, 0)[0]
    near = danger(game, 0)
    if best.shanten >= 2 and near:
        safe = discard(game, 0, "hard")
        return safe, f"{mj.NAMES[near[0]]}吃碰了很多組，可能快胡了；你還差 {best.shanten} 步，先打比較安全的「{mj.tile_name(safe)}」。"
    if best.shanten == 0:
        return best.tile, f"打「{mj.tile_name(best.tile)}」就聽牌：等{names(best.wants)}，還有 {best.count} 張沒看到。"
    if not best.wants:
        return best.tile, f"先打「{mj.tile_name(best.tile)}」，換一種等法。"
    return best.tile, f"打「{mj.tile_name(best.tile)}」：之後摸到{names(best.wants)}都更近一步，還有 {best.count} 張沒看到。"


def claim_advice(game: Any) -> str:
    """別人打的牌要不要。"""
    want = claim(game, 0, "hard")
    if want == "win":
        return "可以胡了。"
    if want is None:
        return "建議按「過」：拿了也不會更快。"
    return f"建議{'槓' if want == 'kong' else '碰' if want == 'pung' else '吃'}：拿了就更近一步。"


def goal(game: Any) -> str:
    """剛拿到牌：這手牌適合追什麼大牌；普通的牌就不說。"""
    hand = game.hands[0]
    honours = sum(t >= 27 for t in hand)
    suit = max(range(3), key=lambda s: sum(t // 9 == s for t in hand))
    have = sum(t // 9 == suit for t in hand)
    if have + honours >= 11 and have >= 7:
        return f"{mj.SUIT_NAMES[suit]}子和字牌有 {have + honours} 張，可以試試混一色（4 台）。"
    if sum(n >= 2 for n in Counter(hand).values()) >= 6:
        return "對子很多，可以試試碰碰胡（4 台）。"
    return ""
