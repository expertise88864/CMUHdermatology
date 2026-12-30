"""陪小蟎玩遊戲時的小東西：猜拳的牌、杯子、氣球吊著的東西、餅乾屑、相機（使用者 2026-12-28）。

和 `catalog` 的食物同一套字元，用 `sprites.render_rows` 上色。純資料。
"""
from __future__ import annotations

# ── 猜拳的牌：剪刀、石頭、布（順序是後一個贏前一個） ──────────────────

_SCISSORS = (".........", ".XN...NX.", ".XN...NX.", "..XN.NX..", "...XNX...", "....k....", "...R.R...", ".RR...RR.", "R..R.R..R", ".RR...RR.", ".........")
_STONE = (".........", ".........", "...ooo...", "..oyTTo..", "..oTTTo..", ".oTTTTBo.", ".oTTTBBo.", ".oTBBBno.", "..ooooo..", ".........", ".........")
_PAPER = (".........", ".ooooooo.", ".oMMMMMo.", ".oMNNNMo.", ".oMMMMMo.", ".oMNNNMo.", ".oMMMMMo.", ".oMNNMoo.", ".oMMMoo..", ".ooooo...", ".........")
_BACK = ("PPPPPPPPP", "PWPPPPPWP", "PPPPPPPPP", "PPPPWPPPP", "PPPWWWPPP", "PPWWKWWPP", "PPPWWWPPP", "PPPPWPPPP", "PPPPPPPPP", "PWPPPPPWP", "PPPPPPPPP")


def _card(face: tuple[str, ...]) -> tuple[str, ...]:
    """外面一圈框，四個角缺一格。"""
    return (".ooooooooo.", *("o" + row.replace(".", "W") + "o" for row in face), ".ooooooooo.")


CARDS = (_card(_SCISSORS), _card(_STONE), _card(_PAPER))
BACK = _card(_BACK)
EDGE = ("ooo", *(("oWo",) * 11), "ooo")                     # 翻面翻到一半，只看到側邊
PIP = (".oo.", "oYyo", "oYYo", ".oo.")                      # 贏一次放一顆

# ── 三個杯子 ──────────────────────────────────────────────────────────

CUP = ("...ooooooo...", "...oUMUUUo...", "..oUUMUUUUo..", "..oUUMUUUUo..", "..oWWWWWWWo..", ".oUUMUUUUUUo.", ".oUUMUUUUUUo.", ".oUUMUUUUUUo.", "oWWWWWWWWWWWo", "oUUUUUUUUUUUo", "ooooooooooooo")

# ── 頭頂疊疊樂：寬寬扁扁，才疊得起來 ──────────────────────────────────

PILE: tuple[tuple[str, ...], ...] = (
    ("ooooooooooooo", "oRRRRRRRRRRRo", "oWWWWWWWWWWDo", "oRRRRRRRRRRRo", "ooooooooooooo"),                   # 書
    (".ooooooooooo.", "oBBnBBBBnBBBo", "oBBBBnBBBBnBo", "onBBBBBnBBBBo", ".ooooooooooo."),                   # 大餅乾
    ("..ooooooooo..", ".oTTyyTTTTTo.", "oTTyTTTTTTTBo", "oTTTTTTTTBBBo", ".ooooooooooo."),                   # 扁石頭
    (".oo.......oo.", "oPPoooooooPPo", "oPKPPPPPPPKPo", "oPPPKPPPKPPPo", ".ooooooooooo."),                   # 坐墊
    ("ooooooooooooo", "oWWoWWWWWoWWo", "oWWWooRooWWWo", "oWWWWWWWWWWWo", "ooooooooooooo"),                   # 信封
    (".ooooooooooo.", "oGGGGGGGGGGGo", "oWWWWWWWWWWWo", "oPPPPPPPPPPPo", "oWWWWWWWWWWWo", ".ooooooooooo."),  # 三層糕
    ("ooooooooooooo", "oUUWUUUUUWUUo", "oUUWUUUUUWUUo", "oUUWUUUUUWUUo", "ooooooooooooo"),                   # 盒子
)
BALLOONS = tuple(tuple(row.replace("R", light).replace("D", dark) for row in (
    ".ooooo.", "oRWRRRo", "oRWRRRo", "oRRRRRo", "oRRRRRo", ".oRRRo.", "..oDo..", "...o...", "...o...", "...o...")) for light, dark in (("R", "D"), ("Y", "Q"), ("G", "g"), ("U", "V")))

# ── 拔河、餅乾屑、相機 ────────────────────────────────────────────────

TOGGLE = (".ooo.", "oBBno", "oBBno", "oBBno", "oRRDo", "oRRDo", "oBBno", "oBBno", "oBBno", ".ooo.")
RIBBON = (".ooo.", "oRRDo", "oRRDo", "oRoDo", "oo.oo")
CRUMB = (".oooo.", "oBBBBo", "oBnBBo", "oBBBno", "oBnBBo", ".oooo.")
CAMERA = ("...oooo......", ".ooXXXXooooo.", "oXXXXXXXXXRXo", "oTToooooTTTTo", "oToMNNNNoTTTo", "oToNWNNNoTTTo", "oToNNNNNoTTTo", "oTToooooTTTTo", ".ooooooooooo.")
PEBBLE = (".oo.", "oMNo", "oNNo", ".oo.")
SMALL_BRUSH = ("......oo.", ".....oBno", "....oBno.", "...oBno..", ".ooRRo...", "oWWRo....", "oWyWo....", ".oooo....")
SPOON = (".oo......", "oMMo.....", "oMNNo....", ".oNNo....", "..ooMo...", "....oMo..", ".....oMo.", "......oo.")
POINT = ("oo...", "oRoo.", "oRRRo", "oRoo.", "oo...")
POINT_DOWN = ("ooooo", "oRRRo", ".oRo.", ".oRo.", "..o..")
BOBBER = (".oo.", "oRRo", "oRRo", "oWWo", ".oo.")
BAIT = (".oo.", "oBno", "oBBo", ".oo.")
ROD = ("........o", ".......oM", "......o.M", ".....o..M", "....o...M", "...o...oo", "..o...oRo", ".oB...oWo", "oBo....o.", ".o.......")
POOF = ("..W.W..", ".WyyyW.", "WyyWyyW", ".yWWWy.", "WyyWyyW", ".WyyyW.", "..W.W..")

#: 看完診挑來找你的時候拿在手上的樣子（`acts.PROPS`）
OFFERED = {"rod": ROD, "spoon": SPOON, "card": BACK, "toggle": TOGGLE, "pile": PILE[5], "cups": CUP, "biscuit": CRUMB, "camera": CAMERA}
