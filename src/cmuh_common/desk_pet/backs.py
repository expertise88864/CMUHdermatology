"""背上的東西：新品種的殼、背鰭、大尾巴、翅膀，和衣櫃「背上」那一欄（使用者 2026-12-28）。

整隻畫好以後才加：趴著走的放在背的上面，坐著、站著的靠在背後。`behind` 的只補在空的地方，其他的蓋在身體上，
但都不蓋住臉。背了衣櫃裡的東西就不畫品種自己的（和戴帽子時不畫耳朵一樣）；拿著的雨傘、氣球不影響。純函式。
"""
from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from . import catalog, poses, sprites, traits, traits_new

if TYPE_CHECKING:
    from .sprites import Look, _Grid


class Art(NamedTuple):
    top: tuple[str, ...]                    # 背朝上時：最下面一列中間貼著背
    side: tuple[str, ...]                   # 坐著、站著：右邊中間貼著背
    behind: bool = True
    sink: int = 2                           # 往身體裡面陷幾格
    dx: int = 0                             # 背朝上時往頭那邊移幾格
    dy: int = 0                             # 坐著時往下移幾格
    out: int = 0                            # 坐著時往外移幾格


_SHELL = ("....AAAAA....",
          "..AAHHHAAAA..",
          ".AAHHAAAAAAE.",
          ".AHAAFFFFAAE.",
          "AAHAFAAAAFAAE",
          "AAAFAAFFAAFAE",
          "AAAFAFAAFAFAE",
          "AAAFAFAFFAFAE",
          "AAAAFAAAAFAEE",
          ".AAAAFFFFAEE.",
          ".AEAAAAAAEEE.",
          "...EEEEEEE...")
OWN = {
    "snail": Art(_SHELL, _SHELL, False, 5, 0, 1),
    "dino": Art((".......A......",
                 ".A....AAA...A.",
                 "AAA..AAAEE.AAA",
                 "AAEE.AAEEE.AAE",
                 "AEEEEAEEEEEAEE"),
                ("...A", ".AAA", "AAEE", ".AEE", "..EE", "..AA", "AAAE", ".AEE", "..EE", "...A", ".AAE", "..EE"), dy=-1, out=1),
    "squirrel": Art(("..AAAAAA....",
                     ".AHHHAAAAA..",
                     "AHHAAAAAAAE.",
                     "AHAAAEEAAAE.",
                     "AHAAE..EAAAE",
                     "AAAAE...EAAE",
                     "AAAAE....EE.",
                     "AAAAAE......",
                     ".AAAAAE.....",
                     ".AAAAAAE....",
                     "..AAAAAEE...",
                     "...AAAAAEE.."),
                    ("..AAAAA...",
                     ".AHHAAAA..",
                     "AHHAAAAAE.",
                     "AHAAEEAAE.",
                     "AHAAE.EAAE",
                     "AAAAE..EE.",
                     "AAAAAE....",
                     "AAAAAEE...",
                     ".AAAAAEE..",
                     ".AAAAAAEE.",
                     "..AAAAAEEE",
                     "...AAAAEEE"), sink=4, dx=-5, dy=-4, out=3),
    "cactus": Art(("..bb......",
                   ".bhbs.....",
                   ".bbxs..bb.",
                   ".bbbs.bhbs",
                   ".xbbs.bbbs",
                   ".bbbbsbxbs",
                   "..bxbbbbs.",
                   "...sbbbs..",
                   "....bbs..."),
                  (".bb....", "bhbs...", "bbxs...", "bbbs...", "xbbs...", "bbbbs..", ".bxbbbb", "..sbbbb", "...ssss")),
    "butterfly": Art((".FFFF...........",
                     "FAAAAFF...FFF...",
                     "FAHHAAAF.FAAAF..",
                     "FAHAAAAAFAHAAAF.",
                     ".FAAAAAAAFAAAAF.",
                     ".FAAAEEAAAFAAAF.",
                     "..FAAEEAAAFAEAF.",
                     "..FFAAAAAAFAEF..",
                     ".FAAAFAAAAFAAF..",
                     ".FAHEEFAAAFAF...",
                     ".FAEEEEFAAFAF...",
                     "..FFFFFFFAFF....",
                     ".........FF....."),
                     ("..FFFF.....",
                     ".FAAAAFF...",
                     "FAHHAAAAF..",
                     "FAHAAAAAAF.",
                     "FAAAEEAAAAF",
                     ".FAAEEAAAAF",
                     "..FAAAAAAAF",
                     "..FFFFAAAAF",
                     ".FAAAAFAAAF",
                     "FAHEEEAFAAF",
                     "FAEEEEEAFF.",
                     ".FEEEAFF...",
                     "..FFFF....."), sink=3, dx=-2, dy=-4, out=1),
    "robot": Art((".FF..FF.",
                 "FHHFFHHF",
                 "F..FF..F",
                 "FHHFFHHF",
                 ".FF..FF.",
                 "...HH...",
                 "...HH...",
                 "...HH..."),
                 (".FF.....",
                 "FHHF....",
                 "FHHF....",
                 ".FFFHHH.",
                 ".FFFHHH.",
                 "FHHF....",
                 "FHHF....",
                 ".FF....."), dx=-2, out=1),
    "mushroom": Art((".AAA.", "AAHAE", "EEEEE", ".bb..", ".bs.."), (".AAA.", "AAHAE", "EEEEE", ".bbbb"), dx=-3, dy=4),
}
PUT_DOWN = "-"                                              # 蓋被子睡覺時背上的先放下，被子才蓋得平
HELD = frozenset({"balloon", "umbrella"})   # 拿著的：不佔背
_BALLOON = ("..III..", ".ILIII.", "ILLIIIJ", "ILIIIIJ", "IIIIIIJ", "IIIIIJJ", ".IIIJJ.", "..JJJ..", "...J...", "...d...", "...d...", "....d..", "....d..", "...d...", "...d...", "....d..", "....d..")
WORN = {
    "backpack": Art((".IIIIII.", "ISSSIIIJ", "ISIIIIIJ", "JJJJJJJJ", "IILLLIIJ", "IILLLIIJ", "IIIIIIJJ", ".JJJJJJ."),
                    (".IIIII", "ISSIIJ", "ISIIIJ", "JJJJJJ", "ILLIIJ", "ILLIIJ", "IIIIIJ", "IIIIJJ", ".JJJJ."), False, 2, -1),
    "wings": Art((".LL......LL..",
                 "LILL....LILL.",
                 "LIILL..LIILL.",
                 ".LIIJL.LIIJL.",
                 ".LIIIJLLIIIJL",
                 "..LIIIJLIIIJL",
                 "..JIIIIJIIIIJ",
                 "...JJIIIJIIIJ",
                 ".....JJJJJJJ."),
                 (".LL......", "LLLLL....", "LLJLLLL..", ".LLLJLLLJ", ".LLLLJLLJ", "..LLLLJLJ", "..JLLLLLJ", "...JJLLLJ", ".....JJJJ"), False, 1, 0, -2),
    "cape": Art(("................SS",
                ".............IIISS",
                "..........IIIIIJIJ",
                ".......IIIJIIIIJIJ",
                "....IIIIIIJIIIIJIJ",
                ".IIIIJIIIIIJIIIIJJ",
                "LIIIIJIIIIIJIIIIJJ",
                "LIIIJIIIIIJIIIIIJ.",
                "LIIIJIIIIIJIIIIJJ.",
                ".IIJJ.IIIJJ.IIIJ..",
                "..J.....J.....J..."),
                ("........SS",
                ".......IIS",
                "......IIIJ",
                ".....IIJIJ",
                "....IIIJIJ",
                "....IIJIIJ",
                "...IIIJIIJ",
                "..IIIJIIIJ",
                "..LIIJIIIJ",
                ".LIIJIIIJJ",
                "LIIIJIIIJJ",
                "LIIJIIIIJJ",
                ".IJJ.IIJJ.",
                "..J...J..."), False, 8, -3, 2),
    "balloon": Art(_BALLOON, _BALLOON, sink=1, dx=-6, dy=-9, out=4),
}
_DOME = ("......I......",
         "...IIILJJJ...",
         "..IIILLLJJJ..",
         ".IIIILLLJJJJ.",
         "IIIIILLLJJJJJ",
         "IIIIILLLJJJJJ",
         "I..II.L.JJ..J")
_LEANT = (".....IIII.....", "...IIILLJJJ...", "..IIIILLJJJJ..", ".LIIIILLJJJJL.", ".LLIIILLJJJLL.", "IILLIILLJJLLJJ", "IIILLILLJLLJJJ", "IIIILLLLLLJJJJ", "IIIILLLLLLJJJJ", "IIILLILLJLLJJJ", "IILLIILLJJLLJJ",
          ".LLIIILLJJJLL.", ".LIIIILLJJJJL.", "..IIIILLJJJJ..", "...IIILLJJJ...", ".....IIII.....")

_UPRIGHT = {poses.STAND: (14.5, 21.5), poses.HOLD: (14.5, 21.5), "sit": (12.8, 21.5), "wash": (12.8, 21.5), "shy": (12.8, 21.5), "dangle": (15.5, 20.5), "limp": (15.5, 20.5),
            "up": (12.8, 21.5), "pull": (10.5, 22.5)}
_ON_TOP = {poses.CURL: (15.5, 14.2), "stretch": (12.0, 15.2), "sniff": (13.0, 17.8)}


def _stamp(g: _Grid, rows: tuple[str, ...], left: int, top: int, behind: bool) -> None:
    """先描邊再疊上去：臉一律不蓋。"""
    layer = sprites._Grid(g.w, g.h)
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c not in ".d" and 0 < left + i < g.w - 1 and 0 < top + j <= sprites.YB + 2:
                layer.set(left + i, top + j, c)
    sprites._outline(layer)
    for j, row in enumerate(rows):                              # 線和傘柄細細的，不描邊
        for i, c in enumerate(row):
            if c == "d" and 0 < top + j and not layer.get(left + i, top + j):
                layer.set(left + i, top + j, c)
    head = {i for i, part in enumerate(g.part) if part == 1}
    near = head | {i + d for i in head for d in (1, -1, g.w, -g.w)}
    for i, c in enumerate(layer.a):
        if c and (g.a[i] is None or not behind and i not in near):
            g.a[i] = c


def _place(g: _Grid, look: Look, art: Art) -> None:
    body = poses._Body(look)
    if look.pose == "turn":                                     # 臉朝著你：從旁邊露出來一點
        wide = max(map(len, art.side))
        _stamp(g, art.side, max(1, body.at(20 - 3.5, 0)[0] - wide), sprites.YB - 1 - len(art.side) + min(0, art.dy), True)
        return
    if look.pose in _UPRIGHT:
        x, y = _UPRIGHT[look.pose]
        if look.pose in ("dangle", "limp"):
            x += (min(4, max(0, look.frame)) - 2) * 1.3
        elif look.pose == "pull" and look.frame & 1:            # 換氣時身體往前直起來
            x += 2.5
        at, wide = body.at(x, y), max(map(len, art.side))
        _stamp(g, art.side, max(1, at[0] + 2 - wide - art.out), at[1] + art.dy - len(art.side) // 2, art.behind)
        return
    if look.pose in _ON_TOP:
        at = body.at(*_ON_TOP[look.pose])
        if look.pose == poses.CURL:
            at = at[0], at[1] - (look.frame & 1)
    elif look.pose in ("", poses.LOAF):
        at = _middle(look)
    else:
        return                                                  # 翻肚子、滾成一顆球：壓在下面，看不到
    wide = max(map(len, art.top))
    _stamp(g, art.top, max(1, at[0] + art.dx - wide // 2), max(1, at[1] + art.sink - len(art.top)), art.behind)


def _middle(look: Look) -> tuple[int, int]:
    """平常站著時，背的中間在哪一格（和 `sprites._body` 的身體同一條線）。"""
    st, short = catalog.STAGES[look.stage], catalog.VARIETY_BY_ID.get(look.variety, catalog.VARIETIES[0]).short
    r, long = (st.R + .5, max(3, sprites._r(st.Lt * .5))) if short else (st.R, st.Lt)
    left = sprites._r((sprites.GW - long - 2 * r) / 2) - 1
    t = .42
    half = (2.3 + (r * .84 - 2.3) * .61) * (look.sy or 1)
    return sprites._r(left + (long + r) * t), sprites._r(sprites.YB + 1 - 2 * half - (1 - t) * 1.4)


def _umbrella(g: _Grid, look: Look) -> None:
    """走路時撐在頭上；坐著、站著時張開靠在背後。"""
    body = poses._Body(look)
    if look.pose in _UPRIGHT:
        x, y = body.at(*_UPRIGHT[look.pose])
        _stamp(g, _LEANT, max(1, x - 11), max(1, y - 13), True)
    elif look.pose in ("", poses.LOAF) and look.hat:            # 戴著帽子：上面沒有位置，斜斜靠在背上
        x, y = _middle(look)
        _stamp(g, _LEANT, max(1, x - 9), max(1, y - 12), True)
    elif look.pose in ("", poses.LOAF):
        tops = [i // g.w for i, part in enumerate(g.part) if part == 1]
        xs = [i % g.w for i, part in enumerate(g.part) if part == 1]
        if tops:
            x, top = (min(xs) + max(xs)) // 2 - 3, min(tops)
            up = max(1, top - 12)
            _stamp(g, (*_DOME, *("......d......" for _ in range(top - up - len(_DOME) + 4))), x - 6, up, True)


def wear(g: _Grid, look: Look) -> None:
    """`sprites.render` 畫完一隻以後叫這裡。"""
    if not look.stage or look.pose == poses.PILLOW:
        return
    if traits.grown(look.stage):
        if look.variety == "icecream":
            traits_new.waffle(g)
        if look.variety in OWN and (not look.back or look.back in HELD):
            _place(g, look, OWN[look.variety])
    if look.back == "umbrella":
        _umbrella(g, look)
    elif look.back in WORN:
        _place(g, look, WORN[look.back])
