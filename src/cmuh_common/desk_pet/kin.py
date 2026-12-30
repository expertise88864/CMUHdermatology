"""誰顧大的（使用者 2026-12-30）：蛋由一隻或兩隻成蟲顧，孵出來會有一點像牠們；一代一代接成家族樹。

只傳天生的記號（`birthmarks`），品種、性格和小秘密都還是自己的。純函式，不碰 Tk。
"""
from __future__ import annotations

import random
from collections.abc import Iterator
from typing import Any

from . import birthmarks, catalog, friends

MOST = 2                                                    # 一顆蛋最多幾隻顧
_LEVELS = 60                                                # 往上最多找幾代：壞掉的存檔繞圈圈也會停


def everyone(state: Any) -> dict[int, Any]:
    return {p.id: p for p in (*state.pets, *state.family)}


def keepers(state: Any, pet: Any) -> list[Any]:
    """顧牠的那一兩隻。"""
    all_ = everyone(state)
    return [all_[n] for n in pet.kin if n in all_ and n != pet.id]


def elders(state: Any, pet: Any) -> list[Any]:
    """顧牠的那幾隻，又是誰顧大的。"""
    out: list[Any] = []
    for keeper in keepers(state, pet):
        out += [p for p in keepers(state, keeper) if p not in out and p is not pet]
    return out


def children(state: Any, pet: Any) -> list[Any]:
    """牠顧大的，先來的在前面；還是蛋的也算。"""
    return sorted((p for p in everyone(state).values() if pet.id in p.kin and p is not pet), key=lambda p: p.id)


def generation(state: Any, pet: Any) -> int:
    """第幾代；沒有誰顧的（一開始那幾隻）是第一代。"""
    all_, level, now = everyone(state), 1, {pet.id}
    while level < min(_LEVELS, len(all_)):                  # 照最長的那一條算
        now = {n for i in now if i in all_ for n in all_[i].kin if n in all_}
        if not now:
            break
        level += 1
    return level


def able(state: Any) -> list[Any]:
    """可以顧蛋的：長大了的，畫面上的在前面。"""
    return [p for p in (*state.pets, *state.family) if p.stage >= catalog.ADULT]


def volunteers(state: Any, layer: Any) -> list[int]:
    """你沒有選的時候：生蛋的那一隻，再找畫面上和牠最熟的成蟲一起。"""
    others = [p for p in state.pets if p is not layer and p.stage >= catalog.ADULT and friends.between(state, layer, p)["n"]]
    best = max(others, key=lambda p: (friends.between(state, layer, p)["n"], -p.id), default=None)
    return [layer.id] + ([best.id] if best is not None else [])


def ask(state: Any, egg: Any, ids: list[int]) -> bool:
    """你選的顧蛋的；孵出來以後就不能改了。"""
    can = {p.id for p in able(state)}
    chosen = list(dict.fromkeys(n for n in ids if n in can))[:MOST]
    if egg.stage or not chosen:
        return False
    egg.kin = chosen
    return True


# ── 像誰 ──────────────────────────────────────────────────────────────

def settle(state: Any, pet: Any) -> None:
    """孵出來的那一刻：每一種記號像其中一隻、像上一代，或是自己的。同一顆蛋、同樣的人顧，結果都一樣。"""
    near, far = keepers(state, pet), elders(state, pet)
    if not near:
        return
    rng = random.Random(f"kin|{pet.laid_on}|{pet.id}|{sorted(pet.kin)}")
    own = birthmarks.pick(pet.id, pet.laid_on)
    out = ""
    for n, mine in enumerate(own):
        luck, who = rng.random(), rng.choice(near)
        elder = rng.choice(far) if far else None
        out += who.mark[n] if luck < .8 else elder.mark[n] if elder is not None and luck < .9 else mine
    taken = {p.mark for p in (*near, *far)}
    for n, mine in enumerate(own):                          # 不會長得一模一樣
        if out not in taken:
            break
        out = out[:n] + (mine if mine != out[n] else str((int(mine) + 1) % len(birthmarks.ROWS[n]))) + out[n + 1:]
    pet.mark = out


def likeness(state: Any, pet: Any) -> list[tuple[str, str]]:
    """看得到的記號，和像誰：[(「襪子」, 「奶油」), …]；自己獨有的是空的。照眼睛看到的比，不會寫錯。"""
    if not pet.stage:
        return []
    family = [*keepers(state, pet), *elders(state, pet)]
    theirs = [(p.name, birthmarks.features(p.mark, p.variety)) for p in family if p.stage]
    return [(text, next((name for name, has in theirs if text in has), "")) for text in birthmarks.features(pet.mark, pet.variety)]


def looks_like(state: Any, pet: Any) -> str:
    """「襪子和綠色的眼睛像奶油，雀斑像米粒」；沒有像誰是空的。"""
    by: dict[str, list[str]] = {}
    for text, who in likeness(state, pet):
        if who:
            by.setdefault(who, []).append(text)
    return "，".join(f"{'、'.join(texts[:-1])}{'和' if texts[1:] else ''}{texts[-1]}像{who}" for who, texts in by.items())


def ordinal(level: int) -> str:
    """「第三代」。"""
    digits = "零一二三四五六七八九"
    ten, one = divmod(level, 10)
    return f"第{(digits[ten] if ten > 1 else '') + '十' if ten else ''}{digits[one] if one else ''}代"


def story(state: Any, pet: Any) -> str:
    """寫在小檔案上的一句。"""
    names = "和".join(p.name for p in keepers(state, pet))
    level = ordinal(generation(state, pet))
    return f"{level}，{names}顧大的" if names and pet.stage else f"{level}，{names}正在顧" if names else level


def lines_up(state: Any) -> Iterator[tuple[int, int]]:
    """每一條「誰顧誰」。"""
    all_ = everyone(state)
    for pet in all_.values():
        for n in pet.kin:
            if n in all_:
                yield n, pet.id


def clean(data: Any, own: int) -> list[int]:
    """讀檔：看不懂的丟掉，也不會自己顧自己。"""
    out: list[int] = []
    for n in data if isinstance(data, list) else ():
        if isinstance(n, int) and not isinstance(n, bool) and n > 0 and n != own and n not in out:
            out.append(n)
    return out[:MOST]
