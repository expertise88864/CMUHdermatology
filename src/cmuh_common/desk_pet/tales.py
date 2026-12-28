"""小蟎的連載：熟了以後，一天講一小段自己的事，照順序往下講（使用者 2026-12-28）。純規則，不碰 Tk。

每一段單獨聽也要成立：泡泡一下就過去了，常常只看到其中幾段。講過的都留在圖鑑的「故事」。
故事只能一直往後加，不能改順序：存檔只記講到第幾段。
"""
from __future__ import annotations

from datetime import date
from typing import Any, NamedTuple

from . import album

START_DAY = 14                                              # 一起生活第幾天開始講
REST = 3                                                    # 講完一個，隔幾天才開始下一個
PARTS = 10


class Tale(NamedTuple):
    id: str
    title: str
    rows: tuple[str, ...]                                   # 小圖，和 `catalog` 的食物同一套字元
    parts: tuple[str, ...]


TALES = (
    Tale("dust", "小灰", ("..........", "...oooo...", "..oTTBBo..", ".oTWTTBBo.", ".oTTTTBBo.", ".oTTTBBBo.", "..oBBBBo..", "...oooo...", "..........", "oo.oo.oo.o"),
         ("我撿到一粒灰塵，比別的圓。先放著。", "那粒灰塵還在。我叫它小灰，它沒有反對。", "小灰不吃東西，我幫它吃了。", "我教小灰坐下，它早就會了。",
          "小灰今天往左邊移了一點點。我沒有碰它。", "我問小灰想去哪裡，它很沉得住氣。", "風來過，小灰不見了。我找了整張桌子。", "找到小灰了，旁邊多了一粒，比較小。",
          "小灰有朋友了。我把墊子搬過去一點。", "現在有十一粒灰塵。我不數單的了，我數家。")),
    Tale("nextdoor", "隔壁", ("oooooooooo", "oTTTTTTTTo", "oTooooooTo", "oToYYYYoTo", "oToYYYYoTo", "oToYYyYoTo", "oToYYYYoTo", "oToYYYYoTo", "oToYYYYoTo", "oooooooooo"),
         ("隔壁的毛孔空了很久，今天裡面有聲音。", "隔壁搬來一位。我只聽過腳步，很有禮貌。", "我寫了紙條：你好，我住隔壁。還沒有放過去。", "紙條放到隔壁門口了。我走很快回來。",
          "隔壁回了一張紙條，上面畫了一個圓圈。", "我想了一整天，圓圈是什麼意思。", "我也畫了一個圓圈還牠，比較保險。", "今天收到兩個圓圈。事情變大了。",
          "我們在門口碰到了。牠說，圓圈是鬆餅。", "星期天要跟隔壁一起吃鬆餅。我畫了三個圓圈。")),
    Tale("edge", "桌子的邊邊", ("..........", "..........", "...oooo...", "..oMWMNo..", "..oMMNNo..", "oooooooooo", "oTTTTTTTTo", "oooooooooo", "o........o", "o........o"),
         ("我想知道桌子的邊邊有什麼。準備出發。", "行李：一顆石頭、半塊餅乾、另外半塊。", "往邊邊走了一天。回頭看，家還很近。", "路上有一根頭髮。我跨過去，花了一個早上。",
          "餅乾吃完了。行李變輕，心情變重。", "今天看到邊邊了。先坐下來，慢慢看。", "邊邊的外面，是很大的下面。", "我把石頭放在邊邊，表示有人來過。",
          "回家的路比較短，因為知道在哪裡。", "鄰居問我邊邊有什麼。我說，有一顆石頭。")),
    Tale("words", "學寫字", ("oooooooooo", "oWWWWWWWWo", "oWooooooWo", "oWWWWWWWWo", "oWWooooWWo", "oWWWWWWWWo", "oWooooooWo", "oWWWWWWWWo", "oWWWWWWWWo", "oooooooooo"),
         ("我決定學寫字。先從最直的開始：一。", "一寫得很好，可以說是沒有缺點。", "今天學二。就是一，還有它的朋友。", "三也會了。四騙了我。",
          "四為什麼不是四條線，我問了地板。", "我改寫自己的名字。{name}，好多筆。", "名字寫到一半，腳打結了。那一筆算是裝飾。", "名字寫好了。有點歪，可是看得出來是我。",
          "我把名字貼在床邊，早上先認一次自己。", "下一個想學的字是{owner}。筆畫更多，我不怕。")),
    Tale("lamp", "那盞燈", ("..........", "....GG....", ".G..GG..G.", "..........", "GG.oooo.GG", "...oWGo...", "...oGGo...", "oooooooooo", "onnnnnnnno", "oooooooooo"),
         ("晚上有一盞很小的燈，綠色的，在那邊。", "我看了那盞燈一個晚上，它不眨眼。", "燈有時候會閃兩下。我也眨兩下眼睛。", "我覺得那盞燈在跟我說話，內容不多。",
          "我把今天的事講給燈聽，它在好笑的地方閃了一下。", "昨晚燈沒有亮。我坐在那裡等了一會兒。", "燈還是暗的。我留了紙條：沒關係，慢慢來。", "燈亮了！我問它去哪裡了，它閃三下。",
          "我懂了，燈也要休息。", "現在晚上我先跟燈說晚安。它亮著，就是聽到了。")),
    Tale("plan", "很大的計畫", ("..........", "oo......oo", "oTo....oTo", "oTo....oTo", "oTooooooTo", "oTRRRRRRTo", "oooooooooo", ".oo....oo.", "o........o", ".oooooooo."),
         ("我有一個計畫，很大。先不說。", "計畫需要一張紙、一支筆，和大一點的腦袋。", "計畫畫好了。畫得太大，紙放不下。", "計畫的第一步是午睡，已經完成了。",
          "計畫的第二步比較難，我先把第一步再做一次。", "有一隻路過，說牠也有計畫。我們交換看。", "牠的計畫是一張椅子。我的剛好缺椅子。", "椅子做好了，有一點搖。我們說這叫搖椅。",
          "計畫完成了：有一個地方，可以坐兩隻。", "牠問下一個計畫是什麼。我說，先坐。")),
    Tale("sprout", "種東西", ("....oo....", "...oggo...", "..oggGo...", "...oGo.oo.", "....ooggGo", "....oGGoo.", "....oGo...", "..oooooo..", "..oTTTBo..", "...oooo..."),
         ("我種了一顆餅乾屑，每天澆一滴水。", "餅乾屑還沒發芽。我在旁邊唱歌，小聲的。", "餅乾屑有一點軟了，應該是要長了。", "鄰居說餅乾不會發芽。我說，它只是比較害羞。",
          "餅乾屑不見了。土裡有一排小腳印。", "我順著小腳印走，走到自己的床。", "好吧，餅乾屑可能是我半夜吃的。", "我改種一根睫毛。這次先吃飽。",
          "睫毛站得很直。我量了身高，跟昨天一樣。", "睫毛沒有長高，可是有影子了，可以乘涼。")),
    Tale("letter", "一封信", ("..........", "..........", "oooooooooo", "oWoWWWWoWo", "oWWoWWoWWo", "oWWWooWWWo", "oWWWRRWWWo", "oWWWWWWWWo", "oooooooooo", ".........."),
         ("門口有一封信，沒有寫給誰。", "我把信拿起來聽，裡面沒有聲音。", "問了一圈，大家都說信不是牠的。", "信在我這裡放第四天了，我幫它蓋了被子。",
          "信我沒有打開，只是看了一下縫。", "信的縫裡有一個「好」字。我猜是好消息。", "決定打開那封信了。先洗腳。", "信上寫：你好嗎？我很好。沒有別的。",
          "我回信了：我很好。你好嗎？放回門口。", "今天信不見了。有人收到了，真好。")),
)
TOTAL = len(TALES) * PARTS


def fresh() -> dict[str, Any]:
    return {"n": 0, "day": ""}


def teller(state: Any) -> Any:
    """講故事的是最早養的那一隻；還是蛋就沒有。"""
    return next((p for p in state.pets if p.stage), None)


def due(state: Any, today: date) -> bool:
    """今天有沒有下一段：一天一段，講完一個，中間空三天。"""
    n, last = state.life["tale"]["n"], state.life["tale"]["day"]
    if n >= TOTAL or album.together(state, today) < START_DAY or teller(state) is None:
        return False
    return not last or not 0 <= (today - date.fromisoformat(last)).days < (1 if n % PARTS else REST + 1)


def tell(state: Any, pet: Any, today: date) -> str:
    """講下一段，記到第幾段了。"""
    tale = state.life["tale"]
    line = part(state, pet, tale["n"])
    tale["n"], tale["day"] = tale["n"] + 1, today.isoformat()
    return line


def part(state: Any, pet: Any, n: int) -> str:
    return TALES[n // PARTS].parts[n % PARTS].format(owner=state.owner or "醫師", name=pet.name)


def told(state: Any, index: int) -> int:
    """這個故事講到第幾段。"""
    return max(0, min(PARTS, state.life["tale"]["n"] - index * PARTS))


def clean(data: Any) -> dict[str, Any]:
    n, day = data["n"], str(data["day"])
    if type(n) is not int or not 0 <= n <= TOTAL:                                 # 壞掉的數字：重新開始，不要當成全部講完
        return fresh()
    return {"n": n, "day": date.fromisoformat(day).isoformat() if day else ""}
