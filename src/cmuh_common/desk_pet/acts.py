"""小蟎自己會做的小動作和偶爾才有的小事。只有內容和怎麼挑，演出來在 `life_view`。

- `GESTURES`：平常的小動作（打呵欠、洗臉、歪頭…），愛做哪些看性格。
- `MOMENTS`：幾個月才會再看到一次的小事，一天最多一件，看診中不演。寫到「你」或紀錄的，沒有資料就不演。
都在原地演，不會走來走去；中途點牠、抱牠或開診就停。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from datetime import date, datetime
from typing import Any, NamedTuple

from . import catalog, faces, guests, life, play_art, poses, poses_play, poses_turn, trip_book

SIT, WASH, SHY, STRETCH, BELLY, ROLL = poses_play.SIT, poses_play.WASH, poses_play.SHY, poses_play.STRETCH, poses_play.BELLY, poses_play.ROLL
STAND, HOLD, LOAF, CURL = poses.STAND, poses.HOLD, poses.LOAF, poses.CURL
CURIOUS, PROUD, SULKY, MOVED, LID = faces.CURIOUS, faces.PROUD, faces.SULKY, faces.MOVED, faces.LID
FRONT = poses_turn.TURN                                     # 臉朝著你：轉身的那一格，也是撒嬌的坐相


class Step(NamedTuple):
    secs: float
    pose: str = ""
    mood: str = "normal"
    say: str = ""
    prop: str = ""                                          # `PROPS` 的小東西；"thing" 是旅行撿回來的那一樣
    at: tuple[float, float] = (0, 0)                        # 小東西的下緣中間在哪一格（(0, 0) 是拿在手上）
    to: tuple[float, float] | None = None                   # 這一步裡移到哪一格
    beat: float = 0.0                                       # 每幾秒換一格（0 是不動）
    frame: int = 0
    gaze: str = ""
    kick: float = 0.0                                       # 身體的彈性（`feel.Spring`）
    hop: int = 0                                            # 原地跳幾下
    turn: bool = False
    mark: str = ""                                          # 冒出來的小符號
    n: int = 1


class Scene(NamedTuple):
    state: Any
    pet: Any
    now: datetime
    others: int = 0                                         # 桌面上還有幾隻長大的
    eggs: int = 0


def _any(_scene: Scene) -> dict[str, str] | None:
    """隨時都能演。"""
    return {}


class Act(NamedTuple):
    id: str
    steps: tuple[Step, ...]
    love: dict[str, float] = {}                             # 小動作：各性格多愛做（沒寫的是 `base`）
    base: float = 1.0
    when: Callable[[Scene], dict[str, str] | None] = _any   # 小事：現在能不能演；回傳要填進台詞的字

    @property
    def secs(self) -> float:
        return sum(s.secs for s in self.steps)


# ── 小東西的圖（和 `catalog` 的食物同一套字元） ──────────────────────

PROPS: dict[str, tuple[str, ...]] = {
    "dust": (".o.oo.", "oXXXXo", "XeXXeX", "oXXXXo", ".o..o."),
    "butterfly": ("oo...oo", "oVoeoVo", "oVVeVVo", ".oVeVo.", "..o.o.."),
    "butterfly2": (".oo.oo.", ".oVeVo.", ".oVeVo.", "..oeo..", "..o.o.."),
    "cup": (".Z..Z..", "..Z.Z..", "ooooooo.", "oWWWWWoo", "oWWWWWoo", ".oWWWo..", "..ooo..."),
    "book": ("ooooooooo", "oWWWoWWWo", "oWXWoWXWo", "oWWWoWWWo", "oRRRoRRRo", "ooooooooo"),
    "plane": ("oo.......", "oWoooo...", ".oWWWWooo", "..oWWWWNo", "...oooooo"),
    "umbrella": ("......o......", "....ooooo....", "..ooRRDRRoo..", ".oRRRRDRRRRo.", "oRRRRRDRRRRRo", "oDRRDRRRDRRDo", ".oo.oo.oo.oo.", "......o......", "......o......", "......o......", "......o......", "......o......", ".....oo......"),
    "snowflake": (".Z.Z.", "ZZWZZ", ".WZW.", "ZZWZZ", ".Z.Z."),
    "star": ("...o...", "..oYo..", "ooYYYoo", "oYYyYYo", ".oYYYo.", "oYYoYYo", "oo...oo"),
    "mirror": (".oooo.", "oMMMMo", "oMWMMo", "oMMMMo", ".oooo.", "..oo..", "..oo.."),
    "yarn": ("..oooo..", ".oPPKPo.", "oPKPPKPo", "oKPPKPPo", "oPPKPPKo", "oPKPPKPo", ".oKPKPo.", "..oooooo"),
    "balloon": (".ooooo.", "oRWRRRo", "oRWRRRo", "oRRRRRo", "oRRRRRo", ".oRRRo.", "..oDo..", "...o...", "...o...", "....o..", "....o..", "...o..."),
    "pebble": (".oooo..", "oWTTTo.", "oTTTTyo", "oTTTyyo", ".ooooo."),
    "flower": ("..oo..", ".oPPo.", "oPYYPo", ".oPPo.", "..Go..", ".gGo..", "..Go.."),
    "leaf": ("...ooo", ".ooQQo", "oQOQo.", "oQQo..", "nooo.."),
    "moon": (".ooo.", "oyyo.", "oyo..", "oyyo.", ".oyyo", "..ooo"),
    "case": ("..ooo...", "..o.o...", "oooooooo", "oBBYYBBo", "oBBBBBBo", "oooooooo"),
    "letter": ("oooooooo", "oWoWWoWo", "oWWooWWo", "oWWWWWWo", "oooooooo"),
    "candle": ("..Y..", "..O..", "..o..", ".oWo.", ".oPo.", "ooooo", "oWWWo", "oPPPo", "ooooo"),
    "page": (".oooooo.", "oRRRRRRo", "oWWWWWWo", "oWXWXWWo", "oWWXWXWo", "oWWWWWWo", "oooooooo"),
    "picture": ("ooooooo", "oWWWWWo", "oWYYWWo", "oWYYYWo", "oWWWWWo", "ooooooo"),
    "blocks": ("..oooo..", "..oGGo..", "..oGGo..", "oooooooo", "oRRooUUo", "oRRooUUo", "oooooooo"),
    "bell": ("..oo..", ".oYYo.", "oYyYYo", "oYYYYo", "oooooo", "..oo.."),
    "ball": ("..oooo..", ".oWRRRo.", "oWWRRRRo", "oRRRRRRo", "oRRRRRDo", "oRRRRDDo", ".oRDDDo.", "..oooo.."),
    "disc": ("..oooooo..", "oUUWWWWUUo", "oUUUUUUUUo", "..oooooo.."),
    "ring": (".ooo...", "oZWZo..", "oWZZo..", "oZZZo..", ".ooo...", "..on...", "...on..", "....on."),
    "feather": ("..PP..", ".PKPV.", ".PPVV.", "..PV..", "..n...", "..n...", ".n....", ".n...."),
    **play_art.OFFERED,
}

#: `catalog.PARTICLES` 之外的小符號
MARKS: dict[str, tuple[str, ...]] = {
    "puff": (".TT.", "TyyT", "TyyT", ".TT."),
    "drop": (".M.", "MNM", ".M."),
    "crumb": ("TB", "B."),
    "ask": (".oo.", "o..o", "..o.", "....", "..o."),
}

# ── 平常的小動作 ──────────────────────────────────────────────────────

GESTURES = (
    Act("look", (Step(1.4, SIT, CURIOUS, gaze="back"), Step(1.2, SIT, CURIOUS, gaze="upfront"), Step(1.2, SIT)), {"curious": 4, "shy": 2}),
    Act("tilt", (Step(.6, SIT), Step(1.8, SIT, CURIOUS, frame=1, gaze="front"), Step(.6, SIT)), {"curious": 5, "cuddly": 2}),
    Act("yawn", (Step(.4, LOAF, LID), Step(.2, LOAF, "chomp", kick=.06), Step(1.3, LOAF, "yawn", kick=.08), Step(.2, LOAF, "chomp", kick=-.08), Step(.5, LOAF, "sleep"), Step(.7, LOAF, LID)), {"sleepy": 5, "lively": .4}),
    Act("stretch", (Step(.7, STRETCH, "sleep"), Step(1.5, STRETCH, "yawn", frame=1), Step(.6, "", "happy", kick=.16)), {"lively": 3, "sleepy": 3}),
    Act("wash", (Step(2.8, WASH, "sleep", beat=.28), Step(.8, SIT, "happy")), {"shy": 2, "glutton": 1.5}, 1.2),
    Act("nod", (Step(1.6, SIT), Step(1.4, SIT, "sleep"), Step(.7, SIT, "sleep", kick=-.2), Step(1.0, SIT, "wow", kick=.22), Step(.8, SIT)), {"sleepy": 6}, .4),
    Act("hop", (Step(1.1, "", "happy", hop=2), Step(.5, "", "happy", kick=-.1)), {"lively": 6}, .4),
    Act("tail", (*(Step(.24, "", "happy", turn=True) for _ in range(6)), Step(1.3, SIT, "wow", mark="spark")), {"lively": 4, "curious": 2}, .3),
    Act("tumble", (Step(.96, ROLL, beat=.12), Step(.8, SIT, "wow", kick=-.16), Step(.6, SIT, "happy")), {"lively": 4, "glutton": 1.5}, .3),
    Act("blush", (Step(2.0, SHY, "happy"), Step(1.4, SHY, frame=1), Step(.8, SHY, "happy")), {"shy": 6, "cuddly": 1}, .1),
    Act("hide", (Step(.4, LOAF, turn=True), Step(2.6, LOAF, gaze="back"), Step(.8, LOAF, turn=True)), {"shy": 4}, .1),
    Act("belly", (Step(3.0, BELLY, "happy", beat=.4), Step(1.0, LOAF, "happy", kick=.1)), {"cuddly": 3, "glutton": 4, "lively": 1}, .3),
    Act("sniff", (Step(.5, "", CURIOUS, gaze="upfront", kick=.06), Step(.5, "", CURIOUS, gaze="upfront", kick=.06), Step(1.0, "", "chomp"), Step(.7, "", "happy")), {"glutton": 6, "curious": 2}, .3),
    Act("reach", (Step(1.6, STAND, CURIOUS, gaze="up"), Step(.9, STAND, frame=1, gaze="up"), Step(.6, SIT)), {"curious": 3, "cuddly": 1.5}, .5),
    Act("wink", (Step(1.0, SIT), Step(.5, FRONT, "sleep"), Step(.9, FRONT), Step(.5, FRONT, "sleep"), Step(1.0, FRONT, "happy", mark="heart")), {"cuddly": 5, "shy": 2}, .6),
    Act("hum", (Step(1.3, SIT, "happy", mark="note"), Step(1.3, SIT, "happy", frame=1, mark="note"), Step(.8, SIT)), {"lively": 2, "cuddly": 2}, .5),
)
ASLEEP = {"curl": CURL, "loaf": LOAF, "belly": BELLY, "sit": SIT}      # 睡相（`quirks`）
GESTURE = {a.id: a for a in GESTURES}
WAVE = Act("wave", (Step(1.5, STAND, "happy", beat=.22), Step(.5, SIT, "happy")))


def gesture(nature: str, last: str, rng: random.Random) -> Act:
    """下一個小動作；不連著做一樣的。"""
    rows = [a for a in GESTURES if a.id != last]
    return rng.choices(rows, [a.love.get(nature, a.base) for a in rows])[0]


def startled(prop: str, line: str) -> Act:
    """遇到怕的東西：跳一下、縮起來，等它走掉。"""
    at = (47.0, 30.0)
    return Act("startled", (Step(1.2, SIT, CURIOUS, prop=prop, at=at, gaze="front"), Step(.5, SIT, "wow", prop=prop, at=at, kick=.3, hop=1), Step(2.4, SHY, "wow", line, prop, at),
                            Step(1.6, SHY, "normal", prop=prop, at=at, to=(62.0, 30.0)), Step(1.4, SIT, "normal", "走了嗎", gaze="front")))


# 發呆的時候怎麼待著：看性格（"" 是四隻腳站著）
RESTS: dict[str, tuple[tuple[str, float], ...]] = {
    "cuddly": ((FRONT, 6), (SIT, 3), (LOAF, 2)), "glutton": ((BELLY, 4), (LOAF, 4), (SIT, 2)), "lively": (("", 6), (SIT, 1)),
    "sleepy": ((LOAF, 4), (CURL, 4), (SIT, 1)), "shy": ((SHY, 4), (LOAF, 4), ("", 1)), "curious": ((SIT, 6), (STAND, 1), ("", 2)),
}
# 走路多快、要休息多久才換姿勢
WALK = {"cuddly": 1.0, "glutton": .8, "lively": 1.3, "sleepy": .6, "shy": .8, "curious": 1.0}


def rest(nature: str, rng: random.Random) -> str:
    return rng.choices([p for p, _w in RESTS[nature]], [w for _p, w in RESTS[nature]])[0]


# ── 幾個月才會再看到一次的小事 ────────────────────────────────────────

def _months(*months: int) -> Callable[[Scene], dict[str, str] | None]:
    return lambda s: {} if s.now.month in months else None


def _weekday(day: int, after: int = 0) -> Callable[[Scene], dict[str, str] | None]:
    return lambda s: {} if s.now.weekday() == day and s.now.hour >= after else None


def _found(s: Scene) -> dict[str, str] | None:
    """旅行撿回來的一樣，拿出來看。"""
    have = [k for k in s.state.trips["things"] if k in trip_book.THING]
    if not have:
        return None
    thing = trip_book.THING[have[s.now.toordinal() % len(have)]]
    return {"thing": thing.name, "place": trip_book.PLACE[thing.place].name, "id": thing.id}


def _recall(s: Scene) -> dict[str, str] | None:
    """看著明信片想起上一次去那裡。"""
    have = [(k, d) for k, d in s.state.trips["cards"].items() if k in trip_book.CARD and d != s.now.date().isoformat()]
    if not have:
        return None
    card_id, day = have[s.now.toordinal() % len(have)]
    return {"title": trip_book.CARD[card_id].title, "month": str(int(day[5:7])), "day": str(int(day[8:10]))}


def _monthly(s: Scene) -> dict[str, str] | None:
    try:
        born = date.fromisoformat(s.pet.hatched_on)
    except ValueError:
        return None
    months = (s.now.year - born.year) * 12 + s.now.month - born.month
    return {"n": str(months)} if born.day == s.now.day and 0 < months < 12 else None


def _guest(s: Scene) -> dict[str, str] | None:
    guest = guests.visiting(s.state, s.now.date())
    return {"guest": guest.name} if guest else None


def _spot(s: Scene) -> dict[str, str] | None:
    side = max(range(3), key=s.state.life["sides"].__getitem__)
    return {"side": life.SIDES[side] + ("" if side == 1 else "邊")} if s.state.trips["recall"] and s.state.life["sides"][side] >= 4 else None


def _plenty(s: Scene) -> dict[str, str] | None:
    n = s.state.stats.get("meals_total", 0)
    return {"n": str(n)} if n >= 20 else None


MOMENTS = (
    Act("butterfly", (Step(2.6, SIT, CURIOUS, gaze="upfront", prop="butterfly", at=(52, -8), to=(23, 7)), Step(1.6, SIT, "wow", prop="butterfly2", at=(23, 7)),
                      Step(1.8, SIT, "wow", "（不敢動）", "butterfly", (23, 7)), Step(1.8, SIT, prop="butterfly", at=(23, 7), to=(-6, -10), gaze="back"), Step(1.2, SIT, "happy")), when=_months(3, 4, 5, 9, 10)),
    Act("dust", (Step(1.6, "", prop="dust", at=(45, 30), gaze="front"), Step(1.2, "", "chomp", "你好？", "dust", (45, 30)), Step(1.4, "", "wow", prop="dust", at=(45, 30), to=(56, 30), kick=.1),
                 Step(1.8, SIT, "wow", "…牠自己會走"))),
    Act("sneeze", (Step(.8, "", "sad", "哈…"), Step(.8, "", "sad", "哈…哈…", kick=.1), Step(.5, "", "chomp", "啾！", kick=-.3, mark="puff", n=3), Step(1.2, "", "wow"), Step(2.0, SIT, SULKY, gaze="back", say="沒有人看到吧"))),
    Act("tea", (Step(1.6, HOLD, prop="cup"), Step(1.0, HOLD, "chomp", "呼～呼～", "cup"), Step(1.4, HOLD, "sleep", prop="cup"), Step(1.8, HOLD, "happy", "還是有點燙", "cup"))),
    Act("book", (Step(2.2, SIT, prop="book", at=(35, 29)), Step(1.6, SIT, prop="book", at=(35, 29), gaze="front", kick=.05), Step(1.4, SIT, "sleep", prop="book", at=(35, 29)),
                 Step(2.4, LOAF, "sleep", "看到第二頁了…", "book", (42, 30), mark="z"))),
    Act("plane", (Step(1.2, HOLD, prop="plane"), Step(1.4, STAND, "happy", "飛！", "plane", (30, 12), (58, -10), gaze="upfront"), Step(1.2, SIT, prop="plane", at=(-12, -12), to=(21, 7), gaze="up"),
                  Step(1.8, SIT, CURIOUS, "自己回來了", "plane", (21, 7), kick=-.15))),
    Act("bow", (Step(1.0, STAND), Step(.8, STAND, "sleep", kick=-.25), Step(1.0, STAND, PROUD, "您好，我是{name}"), Step(.8, STAND, "sleep", kick=-.25), Step(1.6, SHY, "happy", "（練習而已）"))),
    Act("legs", (Step(2.4, BELLY, "normal", "一、二、三…"), Step(2.0, BELLY, "normal", "…{legs}！都在", beat=.3), Step(1.2, LOAF, "happy", kick=.1))),
    Act("hiccup", (Step(1.4, SIT, "wow", "嗝", kick=.3), Step(1.8, SIT), Step(1.2, SIT, "wow", "嗝", kick=.3), Step(2.0, SIT, "sleep", "（憋氣）"), Step(1.0, SIT, "wow", "嗝", kick=.35), Step(1.0, SHY, "happy"))),
    Act("umbrella", (Step(1.6, HOLD, prop="umbrella"), Step(2.0, HOLD, prop="umbrella", gaze="up"), Step(1.8, HOLD, PROUD, "先撐著，以防萬一", "umbrella")), when=_months(5, 6, 7, 8)),
    Act("snowflake", (Step(2.4, STAND, gaze="up", prop="snowflake", at=(30, -12), to=(30, 16)), Step(1.4, STAND, "wow", prop="snowflake", at=(30, 16)), Step(1.8, SIT, "normal", "化掉了", mark="drop"),
                      Step(1.2, SIT, "happy")), when=_months(12, 1, 2)),
    Act("star", (Step(.8, LOAF, "sleep"), Step(.7, LOAF, "wow", prop="star", at=(44, -12), to=(44, 30)), Step(1.4, "", "wow", prop="star", at=(44, 30), gaze="front", kick=.1), Step(1.8, HOLD, "happy", "掉了一顆", "star"),
                 Step(1.6, SIT, "happy", "晚上再放回去"))),
    Act("mirror", (Step(1.4, HOLD, prop="mirror"), Step(1.0, HOLD, "wow", "誰！", "mirror", kick=.2), Step(1.6, HOLD, prop="mirror", gaze="front"), Step(1.8, HOLD, PROUD, "是我，還不錯", "mirror"))),
    Act("yarn", (Step(1.4, "", "happy", prop="yarn", at=(44, 30), to=(50, 30)), Step(1.2, "", "happy", prop="yarn", at=(50, 30), to=(42, 30), hop=1), Step(.96, ROLL, prop="yarn", at=(42, 30), beat=.12),
                 Step(2.2, BELLY, SULKY, "解不開了", "yarn", (17, 20), beat=.35), Step(1.0, SIT, "happy"))),
    Act("balloon", (Step(1.6, HOLD, "happy", prop="balloon"), Step(2.2, STAND, "wow", prop="balloon", at=(30, 16), to=(34, -14), gaze="up"), Step(2.0, SIT, "normal", "慢走", gaze="up"))),
    Act("pebble", (Step(1.4, HOLD, prop="pebble"), Step(1.0, SIT, "happy", prop="pebble", at=(42, 30)), Step(2.2, SIT, PROUD, "這顆是今天最圓的，給你看", "pebble", (42, 30)))),
    Act("guard", (Step(1.2, STAND), Step(2.6, STAND, PROUD, "今天由我站崗"), Step(1.6, STAND, "sleep"), Step(.8, STAND, "wow", kick=.2), Step(1.4, SIT, "happy", "交班"))),
    Act("dream", (Step(1.8, CURL, "sleep", mark="z"), Step(2.2, CURL, "sleep", "再來一碗…"), Step(1.4, CURL, "sleep", mark="z"), Step(1.0, CURL, "wow"), Step(1.6, SIT, "normal", "碗呢？", gaze="back"))),
    Act("squats", (*(Step(.55, STAND, "normal", t, kick=k) for t, k in (("一", -.3), ("", .15), ("二", -.3), ("", .15), ("三", -.3))), Step(1.8, BELLY, "happy", "夠了，很夠了", mark="drop", n=2))),
    Act("whistle", (Step(1.2, SIT, "chomp", "噓——"), Step(1.4, SIT, "sad", "…沒有聲音"), Step(1.0, SIT, "chomp"), Step(1.6, SIT, "wow", mark="note", n=2, kick=.15), Step(1.4, SIT, PROUD, "有了！"))),
    Act("magic", (Step(1.4, HOLD, prop="ball"), Step(.8, SHY, "happy", "變！"), Step(1.6, STAND, "happy", "不見了"), Step(1.6, SIT, prop="ball", at=(4, 30), gaze="back"), Step(1.4, SHY, "happy", "（在後面）", "ball", (4, 30)))),
    Act("tall", (Step(1.4, STAND, frame=1, gaze="up"), Step(1.6, STAND, "normal", "量身高，站直"), Step(1.8, SIT, PROUD, "跟昨天一樣，很穩定")), when=lambda s: {} if s.pet.stage >= catalog.ADULT else None),
    Act("letter", (Step(1.6, HOLD, prop="letter"), Step(1.8, HOLD, "happy", "寫給樓下鄰居的", "letter"), Step(1.6, STAND, prop="letter", at=(30, 16), to=(44, 30)), Step(1.4, SIT, "happy", "寄出去了"))),
    Act("flower", (Step(1.4, HOLD, prop="flower"), Step(1.4, HOLD, "sleep", prop="flower"), Step(1.8, HOLD, "happy", "是春天的味道", "flower")), when=_months(2, 3, 4)),
    Act("leaf", (Step(2.6, SIT, gaze="upfront", prop="leaf", at=(46, -14), to=(22, 7)), Step(1.8, SIT, "wow", prop="leaf", at=(22, 7)), Step(2.0, SIT, PROUD, "我長帽子了", "leaf", (22, 7))), when=_months(10, 11)),
    Act("moon", (Step(2.6, SIT, prop="moon", at=(46, -4), gaze="upfront"), Step(2.4, SIT, "happy", "今天的月亮，我掛的", "moon", (46, -4)), Step(1.6, LOAF, "sleep", prop="moon", at=(46, -4))), when=lambda s: {} if s.now.hour >= 18 else None),
    Act("blocks", (Step(1.6, "", prop="blocks", at=(45, 30)), Step(1.6, SIT, PROUD, "蓋好了，是我家", "blocks", (45, 30)), Step(1.0, "", "chomp", "", "blocks", (45, 30)), Step(1.6, SIT, "wow", "…拆遷", mark="puff", n=3))),
    Act("bell", (Step(1.4, HOLD, "happy", prop="bell", mark="note"), Step(1.4, HOLD, "happy", "叮", "bell", mark="note"), Step(1.6, HOLD, "sleep", prop="bell"), Step(1.4, SIT, "happy", "沒事，試一下"))),
    Act("shadow", (Step(1.2, "", gaze="back"), Step(.3, "", turn=True), Step(1.0, "", "wow", gaze="front"), Step(.3, "", turn=True), Step(1.8, SIT, SULKY, "牠一直學我"), Step(1.2, SIT, "happy"))),
    Act("newmonth", (Step(1.6, HOLD, prop="page"), Step(1.0, HOLD, "happy", prop="page", kick=.15), Step(2.0, HOLD, "happy", "{month} 月了，撕好了", "page")), when=lambda s: {"month": str(s.now.month)} if s.now.day <= 3 else None),
    Act("friday", (Step(1.8, HOLD, prop="case"), Step(2.2, HOLD, "happy", "行李收好了，哪裡都沒有要去", "case"), Step(1.6, LOAF, "happy", prop="case", at=(44, 30))), when=_weekday(4, 12)),
    Act("monday", (Step(2.4, CURL, "sleep"), Step(1.8, CURL, "normal", "星期一，再一下下"), Step(1.8, CURL, "sleep", mark="z"), Step(1.4, STRETCH, "yawn", frame=1)), when=_weekday(0)),
    Act("souvenir", (Step(1.6, HOLD, prop="thing"), Step(2.4, HOLD, "happy", "{thing}。{place}撿的", "thing"), Step(1.6, SIT, "happy", prop="thing", at=(42, 30))), when=_found),
    Act("postcard", (Step(1.8, HOLD, prop="picture"), Step(2.6, HOLD, MOVED, "「{title}」，{month} 月 {day} 日去的", "picture"), Step(1.4, SIT, "sleep"), Step(1.0, SIT, "happy", mark="heart")), when=_recall),
    Act("guest", (Step(1.4, STAND, gaze="front"), Step(1.8, STAND, "happy", "今天{guest}會來小窩", beat=.24), Step(1.6, WASH, "sleep", beat=.28)), when=_guest),
    Act("candle", (Step(1.8, SIT, "happy", prop="candle", at=(43, 30)), Step(2.0, SIT, MOVED, "我孵出來滿 {n} 個月", "candle", (43, 30)), Step(.8, SIT, "chomp", prop="candle", at=(43, 30), kick=.1), Step(1.6, SIT, "happy", mark="heart", n=2)), when=_monthly),
    Act("egg", (Step(1.6, SIT, gaze="front"), Step(2.2, SIT, "happy", "（跟蛋說今天的事）"), Step(1.2, SIT, "happy", mark="heart")), when=lambda s: {} if s.eggs else None),
    Act("mine", (Step(1.4, "", gaze="front", kick=.08), Step(1.0, STRETCH, "happy"), Step(2.2, LOAF, "happy", "{side}這一塊，是我的")), when=_spot),
    Act("fullbook", (Step(1.6, HOLD, prop="book"), Step(2.2, HOLD, PROUD, "我寫的，叫《我吃過的 {n} 餐》", "book")), when=_plenty),
    Act("copy", (Step(1.4, SIT, gaze="front"), Step(1.0, STAND), Step(1.0, SIT, frame=1), Step(1.8, SIT, "happy", "（學旁邊那隻坐的樣子）")), when=lambda s: {} if s.others else None),
)
from . import season_acts  # noqa: E402 — 那邊要用上面的 `Act`、`Step`

MOMENTS = (*MOMENTS, *season_acts.MOMENTS)
PROPS.update(season_acts.PROPS)
MOMENT = {a.id: a for a in MOMENTS}
AGAIN = 60                                                  # 同一件小事至少隔幾天
CHANCE = .6                                                 # 有小事的日子大約這麼多


def moment(scene: Scene, rng: random.Random) -> tuple[Act, dict[str, str]] | None:
    """今天的那一件：沒演過的先來，再來是最久以前的；太近的不重演。"""
    seen, today = scene.state.life["moments"], scene.now.date()
    ready = [(a, words) for a in MOMENTS if (words := a.when(scene)) is not None]
    new = [row for row in ready if row[0].id not in seen]
    if new:
        return rng.choice([row for row in new if row[0].when is not _any] or new)
    old = [row for row in ready if (today - date.fromisoformat(seen[row[0].id])).days >= AGAIN]
    return min(old, key=lambda row: seen[row[0].id]) if old else None


# ── 挑玩具來找你 ──────────────────────────────────────────────────────

OFFERS = {"ball": "ball", "frisbee": "disc", "bubble": "ring", "wand": "feather", "hands": "card", "tug": "toggle", "stack": "pile", "cups": "cups", "fish": "rod", "dig": "spoon", "trick": "biscuit", "snap": "camera"}
_LIKES = {"cuddly": "wand", "glutton": "ball", "lively": "ball", "sleepy": "bubble", "shy": "bubble", "curious": "frisbee"}


def offer(state: Any, nature: str, rng: random.Random, fond: str = "") -> str:
    """牠想玩哪一種：牠最愛的（`fond`）、這種性格喜歡的，或你最常陪牠玩的。"""
    toys = list(OFFERS)
    return rng.choices(toys, [1 + 4 * (fond == t) + 3 * (_LIKES[nature] == t) + min(3, state.life["toys"].get(t, 0) / 5) for t in toys])[0]


NOTICE, WAVER, LOOKS, AWAY = .9, 1.8, 3.4, 2.4               # 先看到你、猶豫一下、拿出來看著你；等的時候也會看別的地方


def asking(gone: float) -> tuple[str, str, int, str]:
    """拿玩具來找你，過了 `gone` 秒的樣子：姿勢、表情、第幾格、看哪裡（"you" 是看你）。"""
    if gone < NOTICE:
        return SIT, CURIOUS, 1, "you"
    if gone < WAVER:
        return SIT, "normal", 0, "back"
    turn = (gone - WAVER) % (LOOKS + AWAY)
    return HOLD, "happy" if turn < LOOKS * .6 else "normal", int(gone / .7) % 2, "you" if turn < LOOKS else "up"


def alone(toy: str) -> Act:
    """等了一會兒，你在忙：牠自己玩一下就收起來。"""
    prop = OFFERS[toy]
    return Act("alone", (Step(1.2, HOLD, "happy", prop=prop, kick=.1), Step(1.0, HOLD, "happy", "", prop, frame=1), Step(1.2, HOLD, "happy", prop=prop, mark="note"),
                         Step(1.2, SIT, "happy", prop=prop, at=(42, 30))))


def prop_rows(name: str, words: dict[str, str]) -> tuple[str, ...]:
    return trip_book.THING[words["id"]].rows if name == "thing" else PROPS[name]
