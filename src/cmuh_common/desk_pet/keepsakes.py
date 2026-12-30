"""擺在小窩裡的小東西：旅行撿回來的，和來作客的朋友送的（使用者 2026-12-27）。純資料，不碰 Tk。

家具要做到一件事才有，小東西是「誰給的、在哪裡撿的」，所以點一下會說來歷。可以放地上，也可以放在桌子、櫃子上（規則在 `nest`）。
"""
from __future__ import annotations

from typing import Any, NamedTuple

from . import dig_book, trip_book


class Gift(NamedTuple):
    id: str
    name: str
    text: str
    rows: tuple[str, ...]                   # 和 `catalog` 的食物同一套字元


#: 每位朋友依序帶來的東西；`guests` 裡的代號 → 禮物
GIFTS: dict[str, tuple[Gift, ...]] = {
    "hasty": (
        Gift("sneaker", "左腳的跑鞋", "牠說右腳的還在跑。",
             ("..........", ".oo.......", "oRRo..oo..", "oRRRooRRo.", "oRWRWRRRRo", "oRRRRRRRRo", "oWWWWWWWWo", ".oooooooo.")),
        Gift("whistle", "小哨子", "比賽開始用的。半夜不要吹。",
             (".oo.......", "oYYo......", ".oo.oooooo", "..oYYYYYYo", ".oYYyYYooo", ".oYyoYYo..", ".oYYYYYo..", "..ooooo...")),
        Gift("hourglass", "三分鐘沙漏", "牠覺得三分鐘太久了，所以送我。",
             ("oooooooo", "onnnnnno", ".oyTTyo.", "..oTTo..", "...oo...", "..oyTo..", ".oyTTTo.", "onnnnnno", "oooooooo")),
        Gift("coil", "門上的彈簧", "從牠家拆下來的。牠家的門現在關不起來。",
             (".oooooo.", "oWMMMNo.", ".ooooooo", "oWMMMNo.", ".ooooooo", "oWMMMNo.", ".ooooooo", "oWMMMNo.", ".oooooo.")),
        Gift("second", "第二名獎牌", "第一名那塊跑得太快，掉了。",
             ("oUUoRRo", "oUUoRRo", ".oUoRo.", "..ooo..", ".oWMMo.", "oWMNMNo", "oMMNNNo", ".oMNNo.", "..ooo..")),
    ),
    "steady": (
        Gift("teacup", "有缺口的茶杯", "牠說這樣才好認。",
             ("...M..M...", "..M..M....", "ooo.oooo..", "oWWoWWWooo", "oWUUUWWo.o", "oWWWWWWooo", ".oWWWMo...", "..oooo....")),
        Gift("teapot", "小茶壺", "泡三分鐘，聊三個小時。",
             ("....oo....", "...oBBo...", "..oooooo..", "ooBcccBooo", "oBBBcccB.o", ".oBBcccBoo", "..oBcccBo.", "..oooooo..")),
        Gift("stonepiece", "少一顆的棋", "牠的棋盤少一顆，在我這裡。牠用瓶蓋代替。",
             ("..oooooo..", ".oyTTTTTo.", "oyTRRRRTTo", "oTTTRRTTTo", "oTTRTTRTBo", "oTTTTTTTBo", ".oBBBBBBo.", "..oooooo..")),
        Gift("oillamp", "小油燈", "點起來很暖，也不會催人。",
             ("...oo...", "..oyWo..", "..oOyo..", ".ooOOoo.", ".oMWMNo.", ".oMMMNo.", "oooooooo", "oBBnnBBo", ".oooooo.")),
        Gift("gourd", "葫蘆", "裡面是空的。牠說空的才好。",
             ("...o....", "...oo...", "..oYTo..", "..oYTo..", "...oo...", "..oRRo..", ".oYYTTo.", "oYyYTTTo", "oYYYTTBo", ".oooooo.")),
    ),
    "clever": (
        Gift("abacus", "小算盤", "本來每一顆都有編號，我擦掉了。",
             ("oooooooooo", "onnnnnnnno", "onRnRRnRno", "onnnnnnnno", "onRRnRnRno", "onRnRRRnno", "onRRRnRRno", "onnnnnnnno", "oooooooooo")),
        Gift("compass", "指南針", "一直指著點心櫃。可能壞了，也可能沒有。",
             ("...oo...", "..oYYo..", ".oooooo.", "oYWWWRYo", "oYWWRWYo", "oYWUWWYo", "oYUWWWYo", ".oYYYYo.", "..oooo..")),
        Gift("trickdie", "歪掉的骰子", "牠算過，六點出現的機會是六分之一，再多一點點。",
             ("...ooo..", ".ooWWWo.", "oWWkWWWo", "oWWWWkWo", ".oWkWWWo", ".oWWWkWo", "..oWWWMo", "...ooooo")),
        Gift("counter", "計算機", "只有等號比較舊。",
             ("oooooooo", "oXXXXXXo", "oXgGGgXo", "oXXXXXXo", "oXWXWXOo", "oXXXXXXo", "oXWXWXOo", "oXXXXXXo", "oooooooo")),
        Gift("prism", "三稜鏡", "放在窗邊，地上會多一條彩虹。",
             ("....oo....", "...oWMo...", "...oWMo...", "..oWMMNo..", "..oWMMNooR", ".oWMMNNoRY", ".oWMMNNoYG", "oWMMMNNNoU", "oooooooooo")),
    ),
    "scalp": (
        Gift("tooth", "一截梳齒", "倒在路邊的。在森林裡是長椅。",
             ("..........", "oooooooooo", "oKKPPKKKKo", "oKoKoKoKoo", "oKoKoKoKo.", "oKoKoKoKo.", "oooooooo..")),
        Gift("pinclip", "黑髮夾", "被它夾住的東西，都不會走丟。",
             ("ooo.......", "okkooo....", ".ookkkoo..", "...oookko.", "..ookkokko", ".okkoo.oo.", "okoo......", ".o........")),
    ),
    "tzone": (
        Gift("mirrorball", "會反光的球", "放在這裡，平原就在你家。",
             ("....o...", "..oooo..", ".oWMNMo.", "oWMNMNMo", "oMNWWNUo", "oNMWWUNo", ".oMNUNo.", "..oooo..")),
        Gift("spare", "備用墨鏡", "牠有七副。中午只夠用一副。",
             ("..........", "oo......oo", "okkkoo.kko", "okWkkkkWkk", "okkkookkko", ".okko.okko", "..oo...oo.")),
    ),
    "lash": (
        Gift("wand", "一枝小刷子", "刷過的東西都會很有精神。",
             ("k.k.k.....", ".kkkk.....", "k.kkkk....", ".kkkkoo...", "k.kkooKo..", "...ooKKKo.", ".....oKKKo", "......oKo.", ".......o..")),
        Gift("lighthouse", "小燈塔", "隱形眼鏡盒改的。底下還寫著 L。",
             ("...oo...", "..oRRo..", "..oyyo..", ".oooooo.", "..oWWo..", "..oRRo..", "..oWWo..", ".oRRRRo.", ".oWWWWo.", "oooooooo")),
    ),
    "ear": (
        Gift("plugs", "一對耳塞", "塞起來以後，聽得到自己在想什麼。",
             (".oo...oo.", "oOOo.oOOo", "oOYo.oOYo", "oOOo.oOOo", "oOOooOOOo", "oooo.oooo")),
        Gift("musicbox", "小音樂盒", "轉三圈，唱主人最近一直哼的那首。",
             ("..k...kk..", "..kk..k...", ".oo..oo...", "oooooooooo", "oBTTTTTTBo", "oBTYYYYTBo", "oBTTTTTTBo", "oBBBBBBBBo", "oooooooooo")),
    ),
    "alar": (
        Gift("pinwheel", "小風車", "插在山洞口的。呼吸一次，轉一圈。",
             ("oo..oo..", "oRRooYo.", ".oRoYYo.", "..oWoo..", ".oUUoGo.", ".oUooGGo", "..oo.ooo", "...n....", "...n....", "...n....")),
        Gift("box", "小面紙盒", "裡面還有三張。省著用。",
             ("...oo...", "..oWWoo.", ".oWWMWo.", "oooooooo", "oNNNNNNo", "oNMMMMNo", "oNNNNNNo", "oooooooo")),
    ),
    "armpit": (
        Gift("bucket", "檜木小桶", "泡湯用的。裝點心也可以。",
             (".oooooo..", "oNNMMNNo.", "ooooooooo", "oTBTTBTTo", "onnnnnnno", "oTBTTBTTo", ".oTBTBTo.", ".ooooooo.")),
        Gift("duck", "黃色小鴨", "整個溫泉只有牠會游泳。",
             ("...ooo...", "..oYYYo..", ".ooYkYo..", "oOOYYYo..", ".ooYYoooo", ".oYYYYYYo", ".oYYyyYYo", ".oYYYYYo.", "..ooooo..")),
    ),
    "hand": (
        Gift("canteen", "小水壺", "沙漠裡最貴的東西。裡面裝的是乳霜。",
             ("...ooo..", "...oko..", "..ooooo.", ".oGGGgo.", "oGGYYGgo", "oGYYYYgo", "oGGYYGgo", ".oGGggo.", "..oooo..")),
        Gift("chart", "手畫的地圖", "三條河谷都畫了。只有感情那條沒有畫完。",
             ("ooo....ooo", "oyyoooTTyo", "oyRyyTTTyo", "oyyRRyTUyo", "oyUUUUUTyo", "oyyTTTRTyo", "oooyyyyooo", "...oooo...")),
    ),
    "nail": (
        Gift("file", "小銼刀", "拿它磨過的東西都圓圓的。",
             ("........oo", "......ooPo", ".....oPPo.", "...ooPPo..", "..oPPoo...", ".oWWo.....", "oWWo......", ".oo.......")),
        Gift("globe", "雪花球", "搖一搖，下的是亮粉。",
             ("..oooo..", ".oMWMMo.", "oMYMMWMo", "oWMGMMMo", "oMMGgYMo", "oMGGggMo", ".oWWWWo.", "oBBBBBBo", "oooooooo")),
    ),
    "navel": (
        Gift("boat", "小木船", "說好划一圈，其實只划了半圈。",
             ("....o.....", "...ooWo...", "...ooWWo..", "...ooWWWo.", "...oooooo.", "oooonooooo", "oBTTTTTTBo", ".oBBBBBBo.", "..oooooo..")),
        Gift("ring", "甜甜圈靠枕", "中間那個洞，跟牠家一樣。",
             ("..oooooo..", ".oPPWPPUo.", "oPYPPPPPPo", "oPPoooPWPo", "oKPPPPPPKo", ".oTTTTTTo.", "..oooooo..")),
    ),
    "sole": (
        Gift("milestone", "里程碑", "上面寫：到家，零公尺。",
             ("..oooo..", ".oWWMMo.", "oWWMMNNo", "oWkkkkNo", "oWWMMNNo", "oWkkkNNo", "oWWMMNNo", "oGoGGoGo", "oooooooo")),
        Gift("sandal", "迷你藍白拖", "只有一隻。另一隻在牠腳上。",
             ("..........", "...oooo...", "..oUUUUoo.", ".oUUooUUWo", "ooUoWWoUWo", "oWWWWWWWWo", "oUUUUUUUUo", ".oooooooo.")),
    ),
}
GIFT = {g.id: g for rows in GIFTS.values() for g in rows}
GIVER = {g.id: who for who, rows in GIFTS.items() for g in rows}


def key(kind: str, item: str) -> str:
    """小窩裡的代號：「trip:」是旅行撿的，「gift:」是朋友送的、「dig:」是挖出來拼好的，不會和家具撞名。"""
    return f"{kind}:{item}"


def find(name: str) -> Any:
    """小窩裡的代號 → 那件東西（都有 name、text、rows）；不是小東西就是 None。"""
    kind, _, item = name.partition(":")
    return trip_book.THING.get(item) if kind == "trip" else GIFT.get(item) if kind == "gift" else dig_book.RELIC.get(item) if kind == "dig" else None


ALL = (*(key("trip", t.id) for t in trip_book.THINGS), *(key("gift", g) for g in GIFT), *(key("dig", r.id) for r in dig_book.RELICS))


def have(state: Any) -> dict[str, str]:
    """已經拿到的小東西 → 哪一天。"""
    return {**{key("trip", k): day for k, day in state.trips["things"].items()}, **{key("gift", k): day for k, day in state.trips["gifts"].items()},
            **{key("dig", k): day for k, day in state.life["play"]["dig"]["done"].items()}}


def origin(name: str) -> str:
    """從哪裡來的。"""
    from . import guests
    kind, _, item = name.partition(":")
    if kind == "dig":
        return "毛孔裡挖到的"
    return trip_book.PLACE[trip_book.THING[item].place].name if kind == "trip" else f"{guests.person(GIVER[item]).name}送的"
