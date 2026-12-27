"""麻將的台數（使用者 2026-12-27：台數補齊、莊家連莊拉莊）。同一手牌有幾種拆法時，算台數最多的那一種。"""
from __future__ import annotations

import copy
from functools import lru_cache
from typing import Any, NamedTuple, Optional

from . import mahjong as mj


class Kind(NamedTuple):
    name: str
    tai: int
    how: str                        # 怎樣才算，一句話


#: 「胡牌收藏」裡的二十種，由常見到少見
KINDS = (
    Kind("門清自摸", 3, "沒有吃碰，自己摸到"),
    Kind("平胡", 2, "全是順子，沒有字和花"),
    Kind("獨聽", 1, "只等一種牌"),
    Kind("碰碰胡", 4, "全是刻子"),
    Kind("混一色", 4, "一種花色加字牌"),
    Kind("三暗刻", 2, "三組刻子都是自己摸的"),
    Kind("槓上開花", 1, "槓完補到要的牌"),
    Kind("海底撈月", 1, "自摸最後一張"),
    Kind("河底撈魚", 1, "胡最後打出來的那張"),
    Kind("全求人", 2, "五組都是吃碰，只剩一張"),
    Kind("花槓", 2, "春夏秋冬或梅蘭竹菊全到"),
    Kind("搶槓", 1, "胡別人要加槓的牌"),
    Kind("小三元", 4, "中發白兩組刻子、一對眼"),
    Kind("清一色", 8, "全是同一種花色"),
    Kind("四暗刻", 5, "四組刻子都是自己摸的"),
    Kind("大三元", 8, "中發白都是刻子"),
    Kind("小四喜", 8, "東南西北三組刻子、一對眼"),
    Kind("五暗刻", 8, "五組刻子都是自己摸的"),
    Kind("大四喜", 16, "東南西北都是刻子"),
    Kind("字一色", 16, "全是字牌"),
)
TAI = {kind.name: kind.tai for kind in KINDS}
TEXT = """台數：
  - 1 台：莊家、門清、自摸、圈風、門風、中、發、白、自己位置的花（每張）、獨聽、搶槓、槓上開花、海底撈月、河底撈魚。
  - 2 台：平胡、三暗刻、全求人、花槓（春夏秋冬或梅蘭竹菊全到，不再算自己位置的那張）。
  - 3 台：門清自摸（門清和自摸不另外算）。
  - 4 台：碰碰胡、混一色、小三元。5 台：四暗刻。
  - 8 台：清一色、大三元、小四喜、五暗刻。16 台：大四喜、字一色。
  - 大小三元不再加中、發、白；大小四喜不再加圈風、門風。獨聽不算平胡。
  - 連莊：莊家連 1 次多 2 台，連 2 次多 4 台。莊家胡、莊家放槍、別人自摸時莊家那一份，都要算莊家的台。"""


class Split(NamedTuple):
    pair: int                       # 眼；湊不起來時是 -1
    triplets: tuple[int, ...]
    chows: tuple[int, ...]          # 每組順子最小的那張


@lru_cache(maxsize=20_000)
def _sets(c: tuple[int, ...]) -> tuple[tuple[tuple[int, ...], tuple[int, ...]], ...]:
    """全部拆成刻子和順子的每一種拆法。"""
    i = next((k for k, n in enumerate(c) if n), -1)
    if i < 0:
        return (((), ()),)
    out = []
    left = list(c)
    if c[i] >= 3:
        left[i] -= 3
        out += [((i, *triplets), chows) for triplets, chows in _sets(tuple(left))]
        left[i] += 3
    if i < 27 and i % 9 <= 6 and c[i + 1] and c[i + 2]:
        for k in range(3):
            left[i + k] -= 1
        out += [(triplets, (i, *chows)) for triplets, chows in _sets(tuple(left))]
    return tuple(out)


def splits(hand: list[int]) -> list[Split]:
    """手牌（不含吃碰槓）胡牌的每一種拆法。"""
    c = list(mj._counts(hand))
    out = []
    for pair in range(34):
        if c[pair] >= 2:
            c[pair] -= 2
            out += [Split(pair, *one) for one in _sets(tuple(c))]
            c[pair] += 2
    return out


def dealer_tai(game: Any) -> list[tuple[str, int]]:
    """莊家那一份：莊家 1 台，連 n 次再拉 n 台。"""
    return [("莊家", 1)] + ([(f"連{game.again}拉{game.again}", 2 * game.again)] if game.again else [])


def count(game: Any, p: int) -> list[tuple[str, int]]:
    """`p` 這手牌有哪些台：[(名稱, 台)]，挑台數最多的拆法。"""
    ways = [_one_way(game, p, split) for split in splits(game.hands[p]) or [Split(-1, (), ())]]
    return max(ways, key=lambda way: sum(n for _name, n in way))


def _one_way(game: Any, p: int, split: Split) -> list[tuple[str, int]]:
    hand, melds, drawn = game.hands[p], game.melds[p], game.self_drawn
    tiles = [*hand, *(t for m in melds for t in m.tiles)]
    concealed = not any(m.open for m in melds)
    out: list[tuple[str, int]] = []

    def add(name: str) -> None:
        out.append((name, TAI[name]))
    if p == game.dealer or game.loser == game.dealer:
        out += dealer_tai(game)
    if concealed and drawn:
        add("門清自摸")
    elif concealed or drawn:
        out.append(("門清" if concealed else "自摸", 1))
    laid = [m.tiles[0] for m in melds if m.kind in ("pung", "kong")]
    triplets = {*split.triplets, *laid}
    out += _honours(game, p, split.pair, triplets)
    out += _flowers(game, p)
    suits, honours = {t // 9 for t in tiles if t < 27}, any(t >= 27 for t in tiles)
    if honours and not suits:
        add("字一色")
    elif len(suits) == 1:
        add("混一色" if honours else "清一色")
    begged = not drawn and len(melds) == 5 and all(m.open for m in melds)
    alone = _only_one(game, p) and not begged
    chows = bool(split.chows) or any(m.kind == "chow" for m in melds)
    if split.pair >= 0 and not chows:
        add("碰碰胡")
    elif split.pair >= 0 and not (triplets or honours or game.flowers[p] or drawn or alone or begged):
        add("平胡")
    own = len(split.triplets) + sum(m.kind == "kong" and not m.open for m in melds)
    tile = game.win_tile
    if not drawn and tile in split.triplets and not any(low <= tile <= low + 2 for low in split.chows):
        own -= 1                                            # 第三張是別人打的，不算自己摸的
    if own >= 3:
        add({3: "三暗刻", 4: "四暗刻"}.get(own, "五暗刻"))
    if begged:
        add("全求人")
    if alone:
        add("獨聽")
    if game.after_kong and drawn:
        add("槓上開花")
    if game.robbing:
        add("搶槓")
    elif game.live() <= 0:
        add("海底撈月" if drawn else "河底撈魚")
    return out


def _honours(game: Any, p: int, pair: int, triplets: set[int]) -> list[tuple[str, int]]:
    """風和三元牌的刻子。"""
    out: list[tuple[str, int]] = []
    winds, dragons = [t for t in mj.WINDS if t in triplets], [t for t in mj.DRAGONS if t in triplets]
    if len(winds) == 4 or len(winds) == 3 and pair in mj.WINDS:
        name = "大四喜" if len(winds) == 4 else "小四喜"
        out.append((name, TAI[name]))
    else:
        out += [(name, 1) for name, wind in (("圈風", game.round_wind), ("門風", game.seat_wind(p))) if 27 + wind in winds]
    if len(dragons) == 3 or len(dragons) == 2 and pair in mj.DRAGONS:
        name = "大三元" if len(dragons) == 3 else "小三元"
        out.append((name, TAI[name]))
    else:
        out += [(mj.tile_name(t), 1) for t in dragons]
    return out


def _flowers(game: Any, p: int) -> list[tuple[str, int]]:
    """花：一組四張全到是花槓，不然只算自己位置的那張。"""
    whole = own = 0
    for first in (34, 38):
        have = [t - first for t in game.flowers[p] if first <= t < first + 4]
        if len(have) == 4:
            whole += 1
        elif game.seat_wind(p) in have:
            own += 1
    return ([("花槓", TAI["花槓"] * whole)] if whole else []) + ([("花牌", own)] if own else [])


def _only_one(game: Any, p: int) -> bool:
    """胡之前只等這一種牌。"""
    tile: Optional[int] = game.win_tile
    if tile is None or tile not in game.hands[p]:
        return False
    before = list(game.hands[p])
    before.remove(tile)
    return mj.waits(before) == [tile]


def at_least(game: Any, p: int, hand: list[int], tile: int) -> int:
    """`hand` 等到 `tile`、胡別人打的，至少有幾台。"""
    then = copy.copy(game)
    then.hands = [list(h) for h in game.hands]
    then.hands[p] = [*hand, tile]
    then.win_tile, then.self_drawn, then.loser, then.robbing, then.after_kong = tile, False, None, False, False
    return sum(n for name, n in count(then, p) if name != "河底撈魚")
