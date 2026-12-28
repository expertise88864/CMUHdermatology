"""只在那幾天會演的小事：小草、梅雨、大暑、中秋、立冬、冬至、過年前後（使用者 2026-12-28）。

由 `acts` 接到 `MOMENTS` 後面，規則一樣：一天最多一件，看診中不演。只看日期，不連網路，所以不說「今天很冷」
這種要看天氣才知道的話；錯過了沒關係，明年還有，也不會提醒。純資料。
"""
from __future__ import annotations

from collections.abc import Callable

from . import acts, festivals, seasons


def _between(first: tuple[int, int], last: tuple[int, int]) -> Callable[[acts.Scene], dict[str, str] | None]:
    return lambda s: {} if first <= (s.now.month, s.now.day) <= last else None


def _plum(s: acts.Scene) -> dict[str, str] | None:
    return {} if seasons.scene(s.now.date()) == seasons.RAIN else None


def _mooncake(s: acts.Scene) -> dict[str, str] | None:
    return {} if festivals.active_holiday(s.now.date()) == "moon" else None


PROPS: dict[str, tuple[str, ...]] = {
    "fan": (".oooo.", "oRWWRo", "oWRRWo", "oRWWRo", ".oooo.", "..on..", "...n..", "...n.."),
    "bowl": ("..Z..Z..", "...Z..Z.", "oPWWPWWo", "oooooooo", "oUUWWUUo", ".oUUUUo.", "..oooo.."),
    "pomelo": ("...oo...", "..oGGo..", ".oGgGGo.", "oGGgGgGo", "oGg..gGo", "oo....oo"),
    "sprout": ("GG.GG", "gGoGg", "..G..", "..G.."),
    "knit": ("oooooooo", "oRDRRDRo", "oRDRRDRo", "oooooooo", "...oRDo.", "...oRDo.", "...oWoW."),
}
_S, _A = acts.Step, acts.Act
MOMENTS = (
    _A("sprout", (_S(2.0, acts.SIT, acts.CURIOUS, prop="sprout", at=(42, 30), gaze="front"), _S(2.2, acts.SIT, "happy", "昨天還沒有這一棵", "sprout", (42, 30)),
                  _S(1.6, acts.LOAF, "happy", prop="sprout", at=(42, 30))), when=_between((3, 1), (4, 10))),
    _A("plum", (_S(1.4, "", acts.LID, mark="drop", n=2), _S(.5, "", "sleep", kick=.25, mark="drop", n=3), _S(.5, "", "sleep", kick=-.25, mark="drop", n=3),
                _S(2.2, acts.SIT, acts.SULKY, "梅雨季。{legs} 隻腳都濕了"), _S(1.2, acts.WASH, "sleep", beat=.28)), when=_plum),
    _A("heat", (_S(1.6, acts.BELLY, acts.LID, mark="drop"), _S(2.2, acts.BELLY, acts.LID, "大暑。地板比較涼"), _S(1.8, acts.HOLD, "sleep", prop="fan", beat=.25),
                _S(1.6, acts.HOLD, "happy", prop="fan", beat=.25)), when=_between((7, 22), (8, 6))),
    _A("pomelo", (_S(1.4, acts.SIT, acts.CURIOUS, prop="pomelo", at=(42, 30), gaze="front"), _S(1.0, acts.SIT, "wow", prop="pomelo", at=(42, 30), to=(23, 9), kick=.12),
                  _S(2.4, acts.SIT, acts.PROUD, "柚子皮，剛好是我的尺寸", "pomelo", (23, 9))), when=_mooncake),
    _A("firstcold", (_S(1.4, acts.LOAF, acts.LID), _S(1.4, acts.HOLD, prop="knit"), _S(2.4, acts.HOLD, "happy", "立冬了。圍巾找出來了", "knit"),
                     _S(1.4, acts.LOAF, "happy")), when=_between((11, 8), (11, 21))),
    _A("tangyuan", (_S(1.4, acts.HOLD, prop="bowl"), _S(1.0, acts.HOLD, "chomp", prop="bowl"), _S(1.2, acts.HOLD, "chew", prop="bowl"),
                    _S(2.2, acts.HOLD, acts.PROUD, "冬至吃了湯圓，多一歲", "bowl")), when=_between((12, 22), (12, 28))),
    _A("tucked", (_S(1.2, "", acts.LID, kick=.1), _S(.3, "", acts.LID, kick=-.1), _S(2.4, acts.LOAF, "happy", "腳收起來就不冷了"), _S(1.8, acts.LOAF, "sleep")), when=_between((1, 1), (2, 10))),
)
