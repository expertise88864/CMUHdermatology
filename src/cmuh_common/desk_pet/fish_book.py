"""毛孔釣魚釣得到的東西：二十四種，四季各四種，一整年都有的八種（使用者 2026-12-30 同意「釣魚」）。

純資料，圖和 `catalog` 的食物同一套字元，頭朝右。大小用微米（一隻小蟎大約 300 微米）。過季的明年還有，不寫「快沒了」。
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Any, NamedTuple

from .trip_seasons import SEASONS, season

SMALL, MIDDLE, BIG = 0, 1, 2
Rows = tuple[str, ...]


class Fish(NamedTuple):
    id: str
    name: str
    when: str                                               # 哪一季；空的是一整年
    size: int                                               # 影子多大；大的要拉一陣子
    least: int                                              # 最小、最大幾微米
    most: int
    line: str                                               # 釣到時、圖鑑裡的一句
    rows: Rows


FISH = (
    # ── 一整年 ──
    Fish("lint", "棉絮魚", "", SMALL, 40, 90, "毛茸茸的，放在手心沒有重量。", (
        "...d.dWd.d...", "o..dWWWWWdd..", "oo.WWWdWWWWd.", ".oodWWWWWoWWd", "..oWWdWWWWWWo", ".oodWWWWWWWd.", "oo.WWWdWWWd..", "o..dWWWWWd...", "...d.dWd.....")),
    Fish("flake", "皮屑鰈", "", SMALL, 50, 110, "扁扁的一片，兩隻眼睛都在同一邊。", (
        "....oooooo....", "o.ooTyTTyToo..", "ooTTTTyTTToeo.", ".oTyTTTTyTTTTo", "ooTTTyTTTToeo.", "o.ooTTTyTToo..", "....oooooo....")),
    Fish("sweat", "汗珠水母", "", SMALL, 60, 130, "跳過舞的地方特別多。", (
        "....ooo....", "..ooMMMoo..", ".oMWWMMMMo.", ".oMWMMMMMo.", "oMMeMMMeMMo", "oNMMMMMMMNo", ".oooooooo..", "..M.M.M.M..", ".M..M..M.M.", "..M..M.M...")),
    Fish("curl", "捲毛海馬", "", MIDDLE, 120, 220, "尾巴勾著毛，叫牠也不走。", (
        "...ooo...", "..oBBBo..", ".oBBeBBoo", ".oBBBBBBo", "onBBBooo.", "onBBBo...", "onByBBo..", ".onByBo..", "..onBBo..", ".ooonBo..", ".oBooBo..", ".onBBo...", "..ooo....")),
    Fish("nail", "指甲貝", "", SMALL, 80, 150, "關起來就是一小片指甲。", (
        "....ooooo....", "..ooPPPPPoo..", ".oPPWPPPPPPo.", "oPPWPPPPPPPPo", "oPPPPPPPPPPPo", "oWWWWWWWWWWWo", ".oooeooooeoo.", "..oWWWWWWWo..", "...ooooooo...")),
    Fish("sock", "一隻襪子", "", MIDDLE, 200, 260, "不是魚。另一隻也還沒找到。", (
        "...ooooooo.", "...oWWWWWo.", "...oRRRRRo.", "...oWWWWWo.", "...oRRRRRo.", "...oWWWWWo.", ".oooWWWWWo.", "oRRWWWWWRo.", "oRRWWWWRRo.", ".oooooooo..")),
    Fish("shark", "角質鯊", "", BIG, 480, 720, "皮膚很粗，自己也知道。", (
        "........oo..........", ".......onTo.........", "oo....onTTo.........", "oTo.oooTTToooooo....", "oTToTTnTTTTnTTTToo..", ".oTTTTTTTTTTTTeTTTo.", "..oTTTWWTTToToTTTTTo", ".oTToWWWWWWWWWWoooo.", "oTTo.ooWWWWWWWWWo...", "oTo....oTToooooo....", "oo......ooo.........")),
    Fish("whale", "毛囊鯨", "", BIG, 700, 990, "整個毛孔都被牠住滿了。噴的是皮脂。", (
        "..............y.y.....", ".............y.y.y....", "...............y......", ".oo.......oooooooooo..", "oUUo....ooUUUUUUUUUUo.", "oUUUo..oUUUUUUUUUUUUUo", ".oUUUooUUUUUUUUUUUeUUo", "..oUUUUUUUUUUUUUUUUUUo", "...oUUUUUWWWWWWWWWWWWo", "....oUUUWWoWWoWWoWWWo.", ".....ooWWWWWWWWWWWoo..", ".......ooooooooooo....")),
    # ── 春天 ──
    Fish("pollen", "花粉蝦", "spring", SMALL, 40, 90, "彈一下，水面就黃一塊。", (
        "..........o..", ".......o.o...", "...oooo.oo...", ".ooYYYYoYYo..", "oYYQYYQYYeYo.", "oYQoYYQYYYYo.", "oYo.o.o.o.o..", "oYYo.........", ".oo..........")),
    Fish("petal", "花瓣魚", "spring", SMALL, 60, 120, "游過去會掉一片，回頭再撿。", (
        "oo...oooo....", "oPooPPPPPoo..", "oKPPPKPPPPPo.", ".oKPPPKPPePPo", "oKPPPKPPPPPo.", "oPooPPPPPoo..", "oo...oooo....")),
    Fish("rain", "雨滴蝌蚪", "spring", SMALL, 40, 80, "下雨天自己掉下來的。", (
        ".......ooo..", ".....ooUUUo.", "oo.ooUUMUUUo", ".oUUUUUUUeUo", "oo.ooUUUUUUo", ".....ooUUUo.", ".......ooo..")),
    Fish("moss", "青苔龜", "spring", MIDDLE, 180, 300, "走得慢，游得更慢。", (
        ".....ooooo.....", "...ooGgGGgoo...", "..oGGGgGGGGGo..", ".oGgGGGGgGGgGoo", ".ogGGGgGGGGGTTo", "oToooooooooTTeo", ".oTTTTTTTTTooo.", "..oTo....oTo...", "..oo......oo...")),
    # ── 夏天 ──
    Fish("sun", "太陽魚", "summer", SMALL, 70, 130, "晚上釣起來還是溫的。", (
        "...Q..Q..Q...", "....oooooo...", "o.QoYYYYYYo.Q", "oooYYYYYYYYo.", "oYoYYYYYeYYoQ", "oooYYYYYYYYo.", "o.QoYYYYYYo.Q", "....oooooo...", "...Q..Q..Q...")),
    Fish("melon", "西瓜魚", "summer", MIDDLE, 150, 260, "拍一拍，聲音很好聽。", (
        ".....oooooo...", "oo.ooGgGGgGoo.", "oGoGgGGgGGgGGo", "ogGGgGGgGGgeGo", "oGGGgGGgGGgGGo", "ogoGgGGgGGgGGo", "oo.oRRRRRRRRo.", "....ooRRkRoo..", "......oooo....")),
    Fish("ice", "冰棒花枝", "summer", MIDDLE, 140, 240, "放太久會剩下一根木棒。", (
        "...ooooo...", "..oPPPPPo..", ".oPWPPPPPo.", ".oPWPPPPPo.", ".oPPPPPPPo.", ".oPePPPePo.", ".oMMMMMMMo.", ".oMMMMMMMo.", "..ooTTTooo.", ".M.oTTTo.M.", "M..oTTTo..M", "....ooo....")),
    Fish("octo", "防曬章魚", "summer", SMALL, 80, 160, "每隔兩小時補擦一次，八隻手剛好。", (
        "...ooooo...", "..oOOOOOo..", ".oOWWOOOOo.", ".oOOOOOOOo.", ".oWeOOOeWo.", ".oOOOOOOOo.", "oOoOOoOOoOo", "oOoOOoOOoOo", ".oOooOooOo.", "..oo.oo.oo.")),
    # ── 秋天 ──
    Fish("leaf", "落葉魚", "autumn", SMALL, 70, 140, "混在葉子裡，牠以為你看不出來。", (
        ".....ooooo....", "...ooOOQOOoo..", "o.oOOOQOOOOOo.", "ooQQQQQQQQQeOo", "o.oOOOQOOOOOo.", "...ooOOQOOoo..", ".....ooooo....")),
    Fish("moon", "月光鰻", "autumn", MIDDLE, 220, 360, "彎起來像月亮，伸直了還是像。", (
        "...oooo.........", ".ooyyyyoo.......", "oyyYYYyyyo......", "oyYoooYyyyo.....", "oyo...ooYyyo..oo", ".o......oYyyooyo", ".........oYyyyyo", "..........oYyeyo", "...........oooo.")),
    Fish("chest", "栗子河豚", "autumn", MIDDLE, 130, 230, "生氣的時候刺會站起來，平常也站著。", (
        "..n..n..n..n..", "...oooooooo.n.", "n.oBBBBBBBBo..", ".oBBBBBBBBBBo.", "ooBBBBBBBeBBon", "ooTTTTTTTTTTo.", ".ooTTTTTTTTo..", "n..oooooooo.n.", "..n..n..n..n..")),
    Fish("acorn", "橡實螺", "autumn", SMALL, 60, 120, "撿到的房子，屋頂很合。", (
        "....o.......", "...ooo......", ".oonnnoo....", "onnBnnBnno..", "ooooooooooo.", ".oBBBBBBBo..", ".oBTBBBBBoo.", "..oBBBBBoeyo", "...oooooyyyo", ".....oooooo.")),
    # ── 冬天 ──
    Fish("snow", "雪花魚", "winter", SMALL, 50, 100, "每一隻的花紋都不一樣。", (
        "......M......", "o..M..W..M...", "oo..MWWWM....", ".oMMWWMWWMMo.", "..oWWMWMWWeWo", ".oMMWWMWWMMo.", "oo..MWWWM....", "o..M..W..M...", "......M......")),
    Fish("scarf", "圍巾鰻", "winter", MIDDLE, 240, 400, "自己就是圍巾，所以不怕冷。", (
        "............ooo.", "oo.oooo....oRRRo", "RWoRRWWooooRReRo", ".oRRWWRRWWRRWWo.", "RWoWWRRWWRRWWo..", "oo.ooooooooooo..")),
    Fish("yam", "地瓜魚", "winter", MIDDLE, 150, 280, "剛起水是冷的，抱一下就熱了。", (
        "......ooooo...", "oo.oooVVVVVoo.", "oVoVVVVVdVVVVo", ".oVVdVVVVVVeVo", "oVoVVVVVVVVVVo", "oo.oYYYYYYYYo.", "....oooooooo..")),
    Fish("warm", "暖暖魟", "winter", BIG, 420, 640, "張開來蓋得住一整隻小蟎。", (
        ".........oooo.......", "......oooDDDDooo....", "....ooDDRRDDRRDDoo..", "..ooDDRRRRDDRRRRDDo.", "ooDDDDDDDDDDDDDDeDDo", "D.ooDDRRRRDDRRRRDDo.", "D...ooDDRRDDRRDDoo..", ".D....oooDDDDooo....", "..DD.....oooo.......")),
)
FISH_BY_ID = {f.id: f for f in FISH}
_PLACE = {f.id: n for n, f in enumerate(FISH)}
TANK = 3                                                    # 魚缸裡看得到最近釣到的幾種


def around(today: date) -> tuple[Fish, ...]:
    """今天釣得到的：一整年都有的，加上這一季的。"""
    now = season(today)
    return tuple(f for f in FISH if f.when in ("", now))


def housed(names: Any) -> list[str]:
    """養在小窩魚缸裡的：最近釣到的三種，新的在後面。"""
    out: list[str] = []
    for name in names if isinstance(names, list) else ():
        if isinstance(name, str) and name in FISH_BY_ID:
            out = [*(n for n in out if n != name), name]
    return out[-TANK:]


def tank_code(names: list[str]) -> int:
    """魚缸裡是哪幾種，寫成一個數字；空的是 0。"""
    code = 0
    for name in names:
        code = code * (len(FISH) + 1) + _PLACE[name] + 1
    return code


def in_tank(code: int) -> list[Fish]:
    """`tank_code` 反過來；最近釣到的在最前面。"""
    out = []
    while code > 0:
        code, n = divmod(code, len(FISH) + 1)
        out.append(FISH[n - 1])
    return out


def colours(fish: Fish) -> tuple[str, str]:
    """縮得很小的時候用的兩個顏色：最多的和第二多的。"""
    seen = Counter(c for row in fish.rows for c in row if c not in ".oe").most_common(2)
    return seen[0][0], seen[-1][0]


def season_words(fish: Fish) -> str:
    return SEASONS[fish.when] if fish.when else "一整年"
