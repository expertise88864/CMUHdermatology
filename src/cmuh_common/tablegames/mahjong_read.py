"""看別人的牌路（使用者 2026-12-27）：誰可能快胡了、打哪張比較危險。只用桌上看得到的：吃碰、打過的牌。

表裡的數字是電腦自己打很多局，再和真正的手牌對答案得到的；所以說「可能」，不說一定。電腦防守和給你的說明用同一套。
"""
from __future__ import annotations

from typing import Any, Optional

from . import mahjong as mj

#: 吃碰幾組、打過幾張（0–2、3–5、6–8、9–11、12 以上）時，有幾成已經在等牌
_READY = ((.0, .03, .09, .22, .3), (.01, .07, .2, .38, .54), (.08, .15, .32, .46, .56), (.2, .4, .51, .63, .76), (.9, .95, .97, .98, .99))
NEAR = .45                          # 到這個程度就提醒你
_HONOUR, _EDGE, _NEXT, _MIDDLE = .012, .03, .065, .095          # 已經在等牌的人，剛好要這張的機會
SAFE, FAIR, RISKY = range(3)


def ready(game: Any, q: int) -> float:
    """`q` 看起來有幾成已經在等牌。"""
    laid = min(4, sum(m.open for m in game.melds[q]))
    return _READY[laid][min(4, len(game.discards[q]) // 3)]


def near(game: Any, p: int, least: float = NEAR) -> list[int]:
    """`p` 要小心的人，最像的在前面。"""
    return sorted((q for q in range(mj.PLAYERS) if q != p and ready(game, q) >= least), key=lambda q: -ready(game, q))


def one_suit(game: Any, q: int) -> Optional[int]:
    """看起來只收一種花色：吃碰兩組以上都是同一門（可以有字），而且那一門自己都沒打。"""
    laid = [t for m in game.melds[q] if m.open for t in m.tiles]
    suits = {t // 9 for t in laid if t < 27}
    if len(suits) != 1 or len(laid) < 6:
        return None
    suit = suits.pop()
    thrown = [t for t in game.discards[q] if t < 27]
    return suit if len(thrown) >= 5 and all(t // 9 != suit for t in thrown) else None


def wants(game: Any, q: int, t: int, left: int) -> float:
    """`q` 已經在等牌的話，剛好要 `t` 的機會。`left`：外面還有幾張看不到。"""
    if t in game.discards[q]:
        return .002
    if t >= 27:
        chance = _HONOUR * (left > 0)
    else:
        chance = {0: _EDGE, 8: _EDGE, 1: _NEXT, 7: _NEXT}.get(t % 9, _MIDDLE) * (1 if left else .5)
    suit = one_suit(game, q)
    if suit is not None:
        chance *= 1.5 if t >= 27 or t // 9 == suit else .3
    return chance


def risk(game: Any, p: int, t: int, left: int) -> float:
    """`p` 打出這張，有人胡的機會。"""
    return sum(ready(game, q) * wants(game, q, t, left) for q in range(mj.PLAYERS) if q != p)


def warning(game: Any, p: int) -> str:
    """有人可能快胡了：一句話；沒有就是空的。"""
    who = near(game, p)
    if not who:
        return ""
    q, suit = who[0], one_suit(game, who[0])
    laid = sum(m.open for m in game.melds[q])
    why = f"吃碰的都是{mj.SUIT_NAMES[suit]}子" if suit is not None else f"已經吃碰 {laid} 組" if laid >= 2 else "很久沒有動靜了"
    return f"{mj.NAMES[q]}{why}，可能快胡了。"


def judge(game: Any, p: int, t: int, left: int) -> tuple[int, str]:
    """打這張安不安全：(SAFE／FAIR／RISKY, 一句理由)。沒有人快胡時不說。"""
    who = near(game, p)
    if not who:
        return FAIR, ""
    q = who[0]
    name = mj.NAMES[q]
    if all(t in game.discards[one] for one in who):
        return SAFE, f"{'、'.join(mj.NAMES[one] for one in who)}自己打過這張，比較安全。"
    suit = one_suit(game, q)
    if t < 27 and suit is not None and t // 9 == suit:
        return RISKY, f"{name}吃碰的都是{mj.SUIT_NAMES[suit]}子，這一門最危險。"
    if t < 27 and suit is not None and len(who) == 1:
        return FAIR, f"{name}好像只收{mj.SUIT_NAMES[suit]}子，這張危險小一點。"
    if t >= 27:
        return (SAFE, "這張字牌外面沒有了，不用怕。") if not left else (FAIR, f"字牌外面還有 {left} 張，通常還算安全。")
    if t % 9 in (0, 8):
        return FAIR, "靠邊的牌比較少人等，危險小一點。"
    if not left:
        return FAIR, "這張外面沒有了，危險小一點。"
    return RISKY, f"{name}沒打過這張，中間的牌又最多人等，有點危險。"
