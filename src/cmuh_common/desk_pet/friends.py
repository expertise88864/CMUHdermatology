"""小蟎之間的交情（使用者 2026-12-30）：碰面的時候一起做了什麼，記下來；熟了以後各有各的相處方式。

一對記一筆，放在 `life["pals"]`，鍵是兩隻的編號「小-大」。最常一起做的事決定牠們是哪一種搭檔；
只會越來越熟，不會吵架、不會變淡、不會少什麼。純函式，不碰 Tk。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Any, NamedTuple

from . import tricks

A_DAY = 4                                                   # 一天最多熟幾次：一直碰面也不會一天就變老朋友
KNOWN, CLOSE, OLD = 3, 10, 50                               # 幾次算認識、變成搭檔、變成老搭檔


class Kind(NamedTuple):
    id: str
    name: str
    line: str                                               # 變成搭檔那一刻說的


KINDS = (
    Kind("play", "玩伴", "以後要追就找{other}"),
    Kind("nap", "午睡搭檔", "睡覺的時候，旁邊要有{other}"),
    Kind("teach", "師徒", "{other}跟我，一個教一個學"),
    Kind("rival", "對手", "我跟{other}，下次再比一次"),
)
KIND = {k.id: k for k in KINDS}


class Scene(NamedTuple):
    id: str
    kind: str                                               # 做多了會變成哪一種搭檔；空的是平常打招呼
    likes: dict[str, float] = {}                            # 哪些性格愛做
    base: float = 1.0


SCENES = (
    Scene("greet", "", {"cuddly": 1.4}, 1.2),
    Scene("whisper", "", {"shy": 2.5, "curious": 1.5}, .8),
    Scene("gift", "", {"glutton": 2.0, "cuddly": 1.6}, .8),
    Scene("chase", "play", {"lively": 2.5, "curious": 1.4, "sleepy": .4}),
    Scene("copy", "play", {"curious": 2.0, "lively": 1.5}, .9),
    Scene("cuddle", "nap", {"cuddly": 2.5, "shy": 1.3}),
    Scene("nap", "nap", {"sleepy": 3.0, "glutton": 1.5, "lively": .4}, .8),
    Scene("back", "nap", {"shy": 2.0, "sleepy": 1.5}, .6),
    Scene("wash", "teach", {"cuddly": 1.6, "shy": 1.4}, .6),
    Scene("teach", "teach", {"curious": 1.6, "glutton": 1.3}, 1.4),
    Scene("race", "rival", {"lively": 2.5, "glutton": .6, "sleepy": .4}, .9),
    Scene("stare", "rival", {"curious": 2.0, "shy": .6}, .8),
)
SCENE = {s.id: s for s in SCENES}


def key(a: Any, b: Any) -> str:
    return "-".join(map(str, sorted((a.id, b.id))))


def _new() -> dict[str, Any]:
    return {"n": 0, "day": "", "today": 0, "did": {}, "kind": "", "won": {}, "taught": {}}


def between(state: Any, a: Any, b: Any) -> dict[str, Any]:
    """這一對的那一筆；還沒碰過面是全部 0（不會寫進存檔）。"""
    row: dict[str, Any] | None = state.life["pals"].get(key(a, b))
    return row if row is not None else _new()


# ── 誰會教誰 ──────────────────────────────────────────────────────────

def lesson(teacher: Any, pupil: Any) -> str:
    """老師會、學生還不會、而且學得來的那一招；沒有是空的。"""
    can = [t for t in tricks.known(teacher) if not tricks.knows(pupil, t) and (t not in tricks.FIRST or tricks.knows(pupil, tricks.FIRST[t]))]
    return max(can, key=lambda t: pupil.tricks.get(t, 0), default="")


# ── 這一次做什麼 ──────────────────────────────────────────────────────

def _weight(scene: Scene, kind: str, a: Any, b: Any, last: str) -> float:
    if scene.id == last or scene.id == "teach" and not (lesson(a, b) or lesson(b, a)):
        return 0.0
    liking = scene.likes.get(a.nature, 1.0) * scene.likes.get(b.nature, 1.0)
    return scene.base * liking * (4.0 if kind and scene.kind == kind else 1.0)


def choose(state: Any, a: Any, b: Any, last: str, rng: random.Random) -> str:
    """性格合的、已經是搭檔的那幾件比較常做；不連著做一樣的。"""
    kind = between(state, a, b)["kind"]
    return rng.choices([s.id for s in SCENES], [_weight(s, kind, a, b, last) for s in SCENES])[0]


# ── 做完了 ────────────────────────────────────────────────────────────

def met(state: Any, a: Any, b: Any, scene: str, today: date) -> str:
    """一起做完一件事。剛好變成搭檔是 "new"，變成老搭檔是 "old"，其他是空的。"""
    row = state.life["pals"].setdefault(key(a, b), _new())
    row["did"][scene] = row["did"].get(scene, 0) + 1
    if row["day"] != today.isoformat():
        row["day"], row["today"] = today.isoformat(), 0
    if row["today"] >= A_DAY:
        return ""
    row["today"] += 1
    row["n"] += 1
    if not row["kind"] and row["n"] >= CLOSE and (kind := leaning(row)):
        row["kind"] = kind
        return "new"
    return "old" if row["kind"] and row["n"] == OLD else ""


def leaning(row: dict[str, Any]) -> str:
    """最常一起做的是哪一類；一樣多照 `KINDS` 的順序，還沒做過是空的。"""
    many = {k.id: sum(row["did"].get(s.id, 0) for s in SCENES if s.kind == k.id) for k in KINDS}
    best = max(many, key=lambda k: many[k])
    return best if many[best] else ""


def won(state: Any, winner: Any, other: Any) -> None:
    row = state.life["pals"].setdefault(key(winner, other), _new())
    row["won"][str(winner.id)] = row["won"].get(str(winner.id), 0) + 1


def taught(state: Any, teacher: Any, pupil: Any, trick: str) -> bool:
    """教了一次；剛好學會是 True，也記下是誰教的。"""
    done = tricks.practised(pupil, trick)
    if done:
        state.life["pals"].setdefault(key(teacher, pupil), _new())["taught"][f"{pupil.id}:{trick}"] = teacher.id
    return done


# ── 給人看的字 ────────────────────────────────────────────────────────

def teacher_of(state: Any, a: Any, b: Any) -> Any:
    """師徒裡面哪一隻是師父：教會對方比較多招的；一樣多是會比較多招的，再來是先來的。"""
    row = between(state, a, b)
    gave = {p.id: sum(t == p.id for t in row["taught"].values()) for p in (a, b)}
    return max((a, b), key=lambda p: (gave[p.id], len(tricks.known(p)), -p.id))


def title(state: Any, pet: Any, other: Any) -> str:
    """`other` 是 `pet` 的誰：「午睡搭檔」「師父」「認識了」；還沒碰過面是空的。"""
    row = between(state, pet, other)
    if row["kind"]:
        name = KIND[row["kind"]].name
        if row["kind"] == "teach":
            name = "師父" if teacher_of(state, pet, other) is other else "徒弟"
        return f"老{name}" if row["n"] >= OLD and row["kind"] != "teach" else name
    return "" if not row["n"] else "常常碰面" if row["n"] > KNOWN else "剛認識"


def times(row: dict[str, Any]) -> int:
    return sum(row["did"].values())


def pals(state: Any, pet: Any) -> list[tuple[Any, dict[str, Any]]]:
    """牠認識的，最熟的在前面。"""
    everyone = {p.id: p for p in (*state.pets, *state.family)}
    out = []
    for name, row in state.life["pals"].items():
        ids = [int(n) for n in name.split("-")]
        if pet.id in ids and (other := everyone.get(sum(ids) - pet.id)) is not None and row["n"]:
            out.append((other, row))
    return sorted(out, key=lambda r: (not r[1]["kind"], -r[1]["n"], r[0].id))


def partner(state: Any, pet: Any, kind: str, among: list[Any]) -> Any:
    """`among` 裡面和牠是這一種搭檔、最熟的那一隻。"""
    return max((o for o in among if o is not pet and between(state, pet, o)["kind"] == kind), key=lambda o: between(state, pet, o)["n"], default=None)


def clean(data: Any) -> dict[str, dict[str, Any]]:
    """讀檔：看不懂的那一對丟掉，其他的留著。"""
    out: dict[str, dict[str, Any]] = {}
    for name, row in data.items() if isinstance(data, dict) else ():
        try:
            small, big = map(int, str(name).split("-"))
            if not 0 < small < big:
                continue
            day = str(row["day"])
            made = _new() | {"n": max(0, int(row["n"])), "day": date.fromisoformat(day).isoformat() if day else "", "today": max(0, int(row["today"])),
                             "did": {k: max(0, int(n)) for k, n in row["did"].items() if k in SCENE}, "kind": row["kind"] if row["kind"] in KIND else "",
                             "won": {str(int(k)): max(0, int(n)) for k, n in row["won"].items() if int(k) in (small, big)},
                             "taught": {str(k): int(n) for k, n in row["taught"].items() if str(k).partition(":")[2] in tricks.TRICKS and int(n) in (small, big)}}
            out[f"{small}-{big}"] = made
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            continue
    return out
