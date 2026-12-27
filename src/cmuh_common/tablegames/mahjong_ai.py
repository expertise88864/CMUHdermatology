"""麻將的電腦和提示（使用者 2026-12-27）。只看自己的手牌和桌上看得到的牌。

- 阿急見牌就吃碰，胡小牌也好；老穩儘量不吃碰，有人快胡就打安全牌；小算手上一種花色多就追混一色、清一色。
- 個性在普通和困難都看得出來；困難多了：三位都會算有用的牌還剩幾張，阿急和小算也會躲快胡的人。
- 誰快胡了、哪張危險在 `mahjong_read`。提示用同樣的算法，說得出理由。
"""
from __future__ import annotations

from collections import Counter
from typing import Any, NamedTuple, Optional

from . import mahjong as mj, mahjong_read as read

LEVELS = {"normal": "普通", "hard": "困難"}


class Style(NamedTuple):
    counts: bool                    # 會算有用的牌還剩幾張
    eager: bool                     # 能碰就碰
    closed: bool                    # 儘量不吃碰
    careful: bool                   # 有人快胡時打安全牌
    big: bool = False               # 一種花色多就追混一色、清一色


_MANY, _DETOUR = 10, (1, 1, 1, 2, 2)  # 追大牌：至少有幾張是那一門或字；離胡還差幾步時，最多願意多走幾步
_OPENS = 1                          # 老穩：吃碰之後剩這麼多步以內才開門
_WARY = 1.5
_FEAR = 8, 30                       # 差一步、差兩步以上時，多怕放槍
_HINT = Style(True, False, False, True)
STYLES = {"normal": (_HINT, Style(False, True, False, False), Style(True, False, True, True), Style(False, False, False, False, True)),
          "hard": (_HINT, Style(True, True, False, True), Style(True, False, True, True), Style(True, False, False, True, True))}
ABOUT = ("牌友：阿急見牌就吃碰，胡小牌也好，快胡時常常藏不住話；老穩儘量不吃碰，有人快胡就打安全牌；小算一種花色多就追大牌。\n"
         "困難：三位都會算有用的牌還剩幾張，也都會防守。電腦都看不到別人的牌。")


def style(p: int, level: str) -> Style:
    return STYLES[level][p]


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


def _plain(game: Any, p: int, among: Any) -> int:
    """不算剩幾張：離胡最近的，一樣時先打字牌、沒有鄰居的、別人打過的。"""
    hand, melds, known = game.hands[p], len(game.melds[p]), Counter(t for row in game.discards for t in row)
    return min(sorted(among), key=lambda t: (mj.shanten(_without(hand, t), melds), *_keep(hand, t)[:2], -known[t], _keep(hand, t)[2]))


def _flush(game: Any, p: int, now: int) -> Optional[int]:
    """值得追一種花色嗎：吃碰的都是那一門（或字），只用那一門和字牌也沒有慢多少。`now` 是現在差幾步。"""
    hand, melds = game.hands[p], game.melds[p]
    laid = {t // 9 for m in melds for t in m.tiles if t < 27}
    best = None
    for suit in range(3):
        if laid - {suit}:
            continue
        kept = [t for t in hand if t >= 27 or t // 9 == suit]
        far = mj.shanten(kept, len(melds))
        if len(kept) + 3 * len(melds) >= _MANY and far <= now + _DETOUR[min(now, 4)] and (best is None or far < best[0]):
            best = far, suit
    return best[1] if best else None


def _on(suit: int, t: int) -> bool:
    return t >= 27 or t // 9 == suit


def discard(game: Any, p: int, level: str = "normal") -> int:
    how, hand = style(p, level), game.hands[p]
    ways = choices(game, p) if how.counts or how.careful or how.big else []
    if how.big:
        suit = _flush(game, p, ways[0].shanten)
        others = [c for c in ways if suit is not None and not _on(suit, c.tile)]
        ways = others or ways
    best = ways[0].tile if how.counts else _plain(game, p, {c.tile for c in ways} or set(hand))
    if how.careful and ways[0].shanten >= 1:
        return _guarded(game, p, ways, best, how)
    return best


def _guarded(game: Any, p: int, ways: list[Choice], best: int, how: Style) -> int:
    """有人快胡時，拿「離胡更遠」和「放槍」比：自己還差越多步，越寧可打安全的。"""
    known = seen(game, p)
    fear = (_FEAR[0] if ways[0].shanten == 1 else _FEAR[1]) * (_WARY if how.closed else 1)
    if not read.near(game, p, .3 if how.closed else read.NEAR):
        return best
    return min(ways, key=lambda c: (c.shanten + fear * read.risk(game, p, c.tile, 4 - known[c.tile]) - .01 * c.count, c.tile != best)).tile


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
    suit = _flush(game, p, now) if how.big else None
    if suit is not None and not _on(suit, t):
        return None                                             # 小算在追一種花色：別門的不拿
    if "kong" in options and mj.shanten([x for x in hand if x != t], melds + 1) <= now:
        return "kong"                                           # 不會離胡更遠才槓：多補一張
    honour = t in mj.DRAGONS or t in (27 + game.round_wind, 27 + game.seat_wind(p))
    best: tuple[tuple[int, int], Any] | None = None
    for option in options:
        if option == "kong":
            continue
        after = _after(game, p, _without(hand, *((t, t) if option == "pung" else option[1:])), melds + 1)
        closer = after[0] < now
        if how.closed and melds == 0 and after[0] > _OPENS and not (option == "pung" and honour):
            closer = False                                      # 還沒開門：很接近了才開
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
    safe = discard(game, 0, "hard")
    if safe != best.tile:
        return safe, f"{read.warning(game, 0)}你還差 {best.shanten} 步，先打比較安全的「{mj.tile_name(safe)}」。"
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
