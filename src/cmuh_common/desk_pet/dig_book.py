"""毛孔裡挖得到的東西：八件拆成碎片的老東西，和一些小零碎（使用者 2026-12-30 同意「挖寶」）。

純資料，圖和 `catalog` 的食物同一套字元。牆上的一格是圖上的 5 點，一件老東西照 `cut`（幾格寬、幾格高）切成碎片。
"""
from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple

CELL = 5                                                    # 牆上一格是幾點
Rows = tuple[str, ...]


class Relic(NamedTuple):
    id: str
    name: str
    text: str                                               # 拼好以後，在小窩點它會說的
    cut: tuple[int, int]                                    # 一片是幾格寬、幾格高
    rows: Rows


RELICS = (
    Relic("cup", "古代的杯子", "杯底還有一圈茶漬。洗不掉，也不想洗。", (1, 1), (
        "..M...M...", "...M.M....", "oooooooo..", "oTnnnnTooo", "oBTTTTBo.o", "oBRBRBBo.o", "oBBRBRBooo", "oBBBBBno..", ".onnnno...", "..oooo....")),
    Relic("record", "老唱片", "放得出聲音，是很久以前的雨聲。", (2, 1), (
        "...oooo...", ".ookkkkoo.", ".okkXXkko.", "okkRRRRkko", "okXRYYRXko", "okXRYYRXko", "okkRRRRkko", ".okkXXkko.", ".ookkkkoo.", "...oooo...")),
    Relic("statue", "小蟎石像", "八隻腳都還在。臉有一點像你認識的誰。", (2, 1), (
        "...oooo...", "..oMMMNo..", ".oMMMMNNo.", ".oMeMMeNo.", ".oMMMMNNo.", "..oMkkNo..", "ooMMMMNNoo", "oNoMMMNoNo", ".ooMMNNoo.", "oNoMMMNoNo", ".ooMMNNoo.", "..oMMMNo..", ".oooooooo.", "oNMMMMMNNo", "oooooooooo")),
    Relic("vase", "有魚的花瓶", "魚是後來才畫上去的，看得出畫的人很開心。", (2, 1), (
        "..oooooo..", ".oWMMMMNo.", "..oWMMNo..", "...oWNo...", "..oWMMNo..", ".oUUUUUUo.", "oWWMMMMMNo", "oWMUMUUMNo", "oWMUUUUUNo", "oWMUMUUMNo", "oWWMMMMMNo", ".oUUUUUUo.", ".oWMMMMNo.", "..oWMMNo..", "..oooooo..")),
    Relic("watch", "停了的懷錶", "停在下診的時間。", (2, 1), (
        "...oooo...", "..oY..Yo..", "...oooo...", "....oo....", "..oooooo..", ".oYYYYYQo.", "oYWWkWWWQo", "oYWWkWWWQo", "oYWWkWWkQo", "oYkWkkWWQo", "oYWWWWWWQo", "oYWWkWWWQo", ".oYWWWWQo.", ".ooQQQQoo.", "...oooo...")),
    Relic("fossil", "小魚化石", "牠在石頭裡游了很久很久。", (1, 2), (
        "...ooooooooo...", ".ooTTTTTTTTToo.", "oTTTTTTTTTTTTTo", "oTWTTWTWTWTWWTo", "oTWWTWTWTWTWeWo", "oTTWWWWWWWWWWWo", "oTWWTWTWTWTWWTo", "oTWTTWTWTWTTTBo", ".oTTTTTTTTTTBo.", "..ooooooooooo..")),
    Relic("crown", "小皇冠", "戴起來有點大。牠說國王都是這樣。", (1, 2), (
        ".o.....o.....o.", "oRo...oUo...oRo", ".oo...ooo...oo.", ".oYo.oYYYo.oYo.", ".oYYooYYYooYYo.", ".oYYYYYYYYYYQo.", ".oYYYYYYYYYYQo.", ".oYRYYYUYYYRQo.", ".oQQQQQQQQQQQo.", ".ooooooooooooo.")),
    Relic("tablet", "刻字的石板", "學者看了三天。上面寫的是：今天公休。", (3, 1), (
        ".oooooooooooo..", "oMMMMMMMMMMMMo.", "oMkkMkMkMkkMNNo", "oMkMMkkkMMkMNNo", "oMkkMkMkMkkMNNo", "oMMMMMMMMMMMNNo", "oMkMkkMkkkMkNNo", "oMkMkMMkMkMkNNo", ".oMMMMMMMMMNNo.", "..ooooooooooo..")),
)
RELIC = {r.id: r for r in RELICS}


class Bit(NamedTuple):
    id: str
    name: str
    rows: Rows


#: 小零碎：不用收集，挖到開心就好；`snack` 是點心，貪吃的聞得特別準
BITS = (
    Bit("snack", "皮脂糖", (".ooo.", "oyyYo", "oyYYo", "oYYQo", ".ooo.")),
    Bit("button", "鈕扣", (".ooo.", "oUUUo", "oWUWo", "oUUUo", ".ooo.")),
    Bit("bead", "亮晶晶的珠子", (".ooo.", "oPWPo", "oPPKo", "oPKKo", ".ooo.")),
    Bit("fluff", "一團棉絮", (".d.Wd..d..", "dWWWWdWWd.", "WWdWWWWWWd", "dWWWWdWWW.", ".d.Wd.dd..")),
    Bit("comb", "一截梳子", ("..........", "oooooooooo", "oKKKKKKKKo", "oKoKoKoKo.", "ooooooooo.")),
)
BIT = {b.id: b for b in BITS}


def pieces(relic: Relic) -> int:
    """一件拆成幾片。"""
    wide, tall = relic.cut
    return len(relic.rows[0]) // (wide * CELL) * (len(relic.rows) // (tall * CELL))


@lru_cache(maxsize=64)
def piece(relic: Relic, n: int) -> Rows:
    """第 n 片的圖：由左到右、由上到下。"""
    wide, tall = relic.cut[0] * CELL, relic.cut[1] * CELL
    across = len(relic.rows[0]) // wide
    x, y = n % across * wide, n // across * tall
    return tuple(row[x:x + wide] for row in relic.rows[y:y + tall])


@lru_cache(maxsize=256)
def so_far(relic: Relic, have: frozenset[int]) -> Rows:
    """拼到一半的樣子：還沒挖到的那幾片是影子。"""
    wide, tall = relic.cut[0] * CELL, relic.cut[1] * CELL
    across = len(relic.rows[0]) // wide
    return tuple("".join(c if c == "." or y // tall * across + x // wide in have else "d" for x, c in enumerate(row)) for y, row in enumerate(relic.rows))
