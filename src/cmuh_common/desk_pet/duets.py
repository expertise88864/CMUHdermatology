"""兩隻碰面的時候一起演的（`friends.SCENES` 的內容，使用者 2026-12-30）。

每一種是一對 `acts.Act`，兩邊的時間對得起來；站多近、面向哪裡也寫在這裡，演出來在 `pair_view`。
追著跑和賽跑要真的跑，不在這裡。
"""
from __future__ import annotations

import random
from typing import NamedTuple

from . import play_tricks
from .acts import CURIOUS, CURL, FRONT, HOLD, LID, LOAF, PROUD, SIT, STAND, WASH, Act, Step

NEAR, BESIDE = .55, 1.15                                    # 靠在一起、站在旁邊：兩隻半身寬的幾倍
IN, OUT, SAME = "in", "out", "same"                         # 面對面、背對背、看同一邊


class Duet(NamedTuple):
    first: Act
    second: Act
    apart: float = BESIDE
    facing: str = IN


# 台詞：前一句是主動的那一隻，後一句是另一隻；空的是不說話
GIFT = (("這個給你", "我會收好"), ("我撿到的，給你", "剛好我沒有"), ("幫我拿一下", "拿好了，然後呢"), ("看，圓圓的", "我也是圓圓的"), ("借你一天", "明天我記得還"),
        ("放你那邊比較配", "你怎麼知道"), ("給你，不用謝", "那我不謝"), ("猜哪一隻腳", "全部"), ("這個有點重", "我們一起拿"), ("我有兩個", "你明明只有一個"))
WHISPER = (("（說悄悄話）", "真的嗎！"), ("（小小聲）", "再說一次，這次聽"), ("跟你說喔", "我不會說出去"), ("（壓低聲音）", "哪一隻腳？"), ("這是祕密", "好，我現在就忘記"),
           ("你靠近一點", "再近就撞到了"), ("（看看左右）", "沒有人，說吧"), ("只跟你說", "我只跟我自己說"), ("昨天地板有聲音", "是我"), ("（講了很久）", "你剛剛說什麼"))
STARE = (("看誰先眨眼", "來"), ("不准笑", "我沒有笑"), ("開始了喔", "早就開始了"), ("我不會眨的", "我也沒有在眨"), ("看著我", "看著呢"), ("這次算真的", "上次也是真的"))
STARE_END = (("你眨了！", "有東西飛過去"), ("我贏了", "你有兩隻眼睛，不公平"), ("看到了，你眨了", "我是在想事情"), ("眼睛好酸", "我早就酸了"), ("（得意）", "再一次"), ("承認吧", "我那是點頭"))
COPY = (("不要學我", "不要學我"), ("我在做體操", "我在做體操"), ("你好奇怪", "你好奇怪"), ("（揮腳）", "（也揮腳）"), ("一、二", "一、二"), ("我是鏡子", "我才是鏡子"))
WASH_WORDS = (("這邊有灰塵", "那是我的斑"), ("不要動", "癢"), ("後面我幫你", "我看不到後面"), ("好了，亮亮的", "你剛剛舔了嗎"), ("左邊一點", "那是右邊"), ("你今天睡哪裡", "地上，怎麼了"))
BACK = (("（背靠著背）", ""), ("我看這邊", "我看那邊"), ("後面交給你", "沒有東西，很安全"), ("（一起聽外面）", ""), ("你的背好暖", "那是我的午餐"), ("這樣就不會倒了", "你先不要走開"))
NAP = (("（靠著睡）", ""), ("五分鐘就好", "（已經睡著了）"), ("你先閉眼睛", "閉了"), ("（一起打呼）", ""), ("這邊比較軟", "那是我"), ("醒了叫我", "你醒了叫我"))
TEACH = ("看好喔，{trick}", "{trick}，像這樣", "慢慢來，先看我做", "腳先放好，然後{trick}")
TRIED = ("是這樣嗎", "咦，哪裡不一樣", "我的腳不聽話", "剛剛那個不算", "再一次")
GOOD = ("對！就是這樣", "比我第一次好", "你學得很快", "（用力點頭）")
DONE = ("我會了！", "原來這麼簡單", "再做一次給你看")
WARM = ("這顆我顧", "（繞著蛋坐好）", "裡面有在聽", "暖暖的，再等一下", "今天換我說故事", "不要急，我在這裡", "（把蛋轉一圈）", "它剛剛動了一下")
RACE = ("預備，跑！", "到那邊就算贏", "這次不讓你", "我數到三，三！", "輸的講笑話", "跑道借過")
WON = ("第一名！", "我先到的", "（舉起四隻腳）", "剛剛風幫我", "再比也是我")
LOST = ("（喘）", "我在看風景", "鞋子鬆了，我沒有鞋子", "差一步，真的", "我讓你的")

_THINGS = ("star", "yarn", "leaf", "cup", "book", "balloon")


def _act(name: str, *steps: Step) -> Act:
    return Act(name, steps)


def build(scene: str, words: tuple[str, str], after: tuple[str, str], trick: str, rng: random.Random) -> Duet:
    """`words`：一開始說的；`after`：最後說的（有的才用得到）。`first` 是主動的那一隻，教招式的時候是老師。"""
    one, two = words
    end, reply = after
    if scene == "whisper":
        return Duet(_act("whisper", Step(.6, STAND, CURIOUS), Step(2.2, STAND, "chomp", one, beat=.24), Step(2.4, SIT, "happy", mark="heart")),
                    _act("listen", Step(1.0, SIT, CURIOUS), Step(1.8, SIT, CURIOUS, frame=1), Step(2.4, SIT, "wow", two, kick=.12)), .8)
    if scene == "gift":
        thing = rng.choice(_THINGS)
        return Duet(_act("give", Step(2.0, HOLD, "happy", one, thing), Step(.7, HOLD, "happy", prop=thing, at=(29, 22), to=(44, 24)), Step(2.6, SIT, "happy", mark="heart")),
                    _act("take", Step(2.7, SIT, CURIOUS), Step(2.6, HOLD, "happy", two, thing, kick=.1)))
    if scene == "copy":
        def moves(late: float, say: str) -> tuple[Step, ...]:
            return (*([Step(late, SIT, CURIOUS)] if late else []), Step(1.3, STAND, "happy", say, beat=.22), Step(1.2, SIT, CURIOUS, frame=1), Step(1.0, "", "happy", hop=2), Step(.8, LOAF, "happy"))
        return Duet(_act("lead", *moves(0, one), Step(1.4, SIT, "wow", gaze="front")), _act("copy", *moves(.7, two), Step(.7, SIT, "happy", mark="note")))
    if scene == "nap":
        return Duet(_act("nap1", Step(1.4, LOAF, "sleep", one), Step(8.0, CURL, "sleep", mark="z", beat=2.0), Step(.7, LOAF, LID), Step(.9, SIT, "happy")),
                    _act("nap2", Step(1.5, LOAF, LID), Step(1.6, LOAF, "sleep", two), Step(6.3, CURL, "sleep", beat=2.0, frame=1), Step(1.0, LOAF, LID), Step(.6, SIT, "happy", mark="heart")), NEAR)
    if scene == "back":
        return Duet(_act("back1", Step(2.2, SIT, "happy", one), Step(2.8, SIT, "sleep"), Step(1.2, SIT, "happy", mark="note")),
                    _act("back2", Step(2.3, SIT, "happy"), Step(2.2, SIT, "happy", two), Step(1.7, SIT, "sleep", frame=1)), .95, OUT)
    if scene == "wash":
        return Duet(_act("wash1", Step(1.9, WASH, "happy", one, beat=.28), Step(1.9, WASH, "happy", beat=.28), Step(1.4, SIT, PROUD)),
                    _act("wash2", Step(2.0, LOAF, "sleep"), Step(1.9, LOAF, "sleep", two, kick=.05), Step(1.3, SIT, "happy", mark="spark")), .75)
    if scene == "stare":
        return Duet(_act("stare1", Step(1.8, SIT, "wow", one), Step(3.0, SIT, "wow"), Step(2.2, SIT, PROUD, end, hop=1)),
                    _act("stare2", Step(.6, SIT, "wow"), Step(1.8, SIT, "wow", two), Step(1.9, SIT, "wow"), Step(.5, SIT, "sleep"), Step(2.2, SIT, "sad", reply)))
    if scene == "teach":
        pose, mood, moving, hop = play_tricks.SHAPE[trick]
        beat = .24 if moving else 0.0
        shown = Step(1.8, pose, mood, one, beat=beat, hop=1 if hop else 0)
        return Duet(_act("teacher", shown, Step(2.4, SIT, CURIOUS), Step(1.0, pose, mood, beat=beat, hop=1 if hop else 0), Step(2.4, SIT, "happy", end)),
                    _act("pupil", Step(1.8, SIT, CURIOUS, frame=1), Step(1.6, "", "wow", two, kick=-.2), Step(1.8, SIT, CURIOUS), Step(1.6, pose, "happy", beat=beat, hop=1 if hop else 0, mark="spark"), Step(.8, SIT, "happy")))
    if scene == "cuddle":
        return Duet(_act("cuddle1", Step(1.8, LOAF, "happy", mark="heart", n=2), Step(1.6, LOAF, "sleep")), _act("cuddle2", Step(2.0, SIT, "happy", one, mark="heart", n=2), Step(1.4, SIT, "sleep", frame=1)), NEAR)
    return Duet(_act("greet1", Step(1.8, "", "happy", one, mark="heart")), _act("greet2", Step(.7, "", "happy"), Step(1.6, "", "happy", two)))


WORDS: dict[str, tuple[tuple[str, str], ...]] = {"gift": GIFT, "whisper": WHISPER, "stare": STARE, "copy": COPY, "wash": WASH_WORDS, "back": BACK, "nap": NAP}


def warm(line: str) -> Act:
    """窩在蛋旁邊顧著。"""
    return _act("warm", Step(1.0, SIT, "happy", gaze="front"), Step(4.2, LOAF, "happy", line), Step(1.4, LOAF, "sleep"), Step(1.0, FRONT, "happy", mark="heart"))


def lines() -> list[str]:
    """全部的台詞（檢查字數用）。"""
    pairs = [line for rows in (*WORDS.values(), STARE_END) for pair in rows for line in pair if line]
    return [*pairs, *TEACH, *TRIED, *GOOD, *DONE, *WARM, *RACE, *WON, *LOST]
