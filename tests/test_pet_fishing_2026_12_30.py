"""毛孔釣魚：等牠咬、拉大的、魚缸與圖鑑（使用者 2026-12-30）。"""
import json
import random
from datetime import date

import pytest

from cmuh_common.desk_pet import fish_book, fishing, furniture, model, nest, play_fishing, play_rules, rooms, sprites, trip_seasons
from test_pet_games_2026_12_28 import DAY, clock, ctl, pet, run  # noqa: F401 — 同一套準備

DT = 1 / 30
FISH = fish_book.FISH_BY_ID


# ── 有哪些魚 ──────────────────────────────────────────────────────────

def test_every_season_has_its_own_and_every_picture_can_be_drawn():
    assert len(fish_book.FISH) == len(FISH) == 24 and len({f.name for f in fish_book.FISH}) == 24
    for month, name in ((4, "spring"), (7, "summer"), (10, "autumn"), (1, "winter")):
        here = fish_book.around(date(2027, month, 15))
        assert len(here) == 12 and {f.when for f in here} == {"", name}
    for fish in fish_book.FISH:
        assert fish.when in ("", *trip_seasons.SEASONS) and 0 < fish.least < fish.most < 1000
        assert len({len(r) for r in fish.rows}) == 1 and len(fish.rows) <= 14 and all(c in ".o" or c in sprites.BASE_PAL for r in fish.rows for c in r), fish.name
        assert len(fish.name) <= 4 and len(fish.line) <= 20 and fish.line[-1] == "。"


def test_new_ones_come_a_little_more_often_and_never_twice_at_once():
    rng, log = random.Random(1), fishing.fresh()
    first = [fishing.shadow(rng, DAY, log).fish.id for _ in range(900)].count("lint")
    fishing.keep(log, FISH["lint"], 60)
    assert first > [fishing.shadow(rng, DAY, log).fish.id for _ in range(900)].count("lint") * 1.3
    assert all(fishing.shadow(rng, DAY, log, ("lint", "whale")).fish.id not in ("lint", "whale") for _ in range(200))


# ── 等牠咬 ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("nature", ["", "shy", "lively"])
def test_something_always_bites_and_only_after_it_came(nature):
    for seed in range(120):
        rng = random.Random(seed)
        pond = [fishing.shadow(rng, DAY, fishing.fresh())]
        line, seen = fishing.Line(rng.uniform(fishing.LEFT, fishing.RIGHT), rng, nature), []
        for _ in range(int(20 / DT)):
            for one in pond:
                if one is not line.who:
                    fishing.swim(one, DT, rng)
            if what := line.step(DT, pond):
                seen.append(what)
            if what == "touch":
                assert not line.feels(1)                                         # 只是碰一下，牠不會豎耳朵
            if what == "bite":
                assert line.t < 15 and line.feels(1)
            if what == "gone":
                break
        assert seen[0] == "come" and seen[-2:] == ["bite", "gone"] and set(seen[1:-2]) <= {"touch"}


def test_a_closer_friend_warns_you_earlier():
    line = fishing.Line(30, random.Random(1))
    line.bite_at, line.t = 5.0, 4.6
    assert line.feels(5) and not line.feels(1)


def test_a_scared_shadow_leaves_the_bait_alone():
    one = fishing.shadow(random.Random(1), DAY, fishing.fresh())
    one.x, one.shy = 30.0, 2.0
    line = fishing.Line(30, random.Random(1))
    assert not any(line.step(DT, [one]) for _ in range(60))


# ── 拉大的 ────────────────────────────────────────────────────────────

def pull(policy, seeds=80):
    out = []
    for seed in range(seeds):
        reel, what = fishing.Reel(random.Random(seed)), ""
        saw = [False] * 9                                                        # 人的反應大約 0.3 秒
        while not what:
            saw.append(reel.fighting)
            what = reel.step(DT, policy(reel, saw[-9]))
        assert reel.t <= reel.GIVE + DT
        out.append(what)
    return out


def test_big_ones_need_you_to_let_go_when_they_fight():
    assert set(pull(lambda _r, _s: True)) == {"snap"} and "caught" not in pull(lambda _r, _s: False)
    assert pull(lambda r, saw: not saw and r.tight < .8).count("caught") > 70


# ── 記得的事 ──────────────────────────────────────────────────────────

def test_what_was_caught_is_remembered_and_checked_when_read():
    log = fishing.fresh()
    assert [fishing.keep(log, FISH["lint"], n) for n in (50, 40, 70)] == [(True, False), (False, False), (False, True)]
    assert log == {"caught": {"lint": [3, 70]}} == fishing.clean(json.loads(json.dumps(log)))
    bad = {"caught": {"lint": [2, 9999], "dragon": [1, 5], "yam": "x", "snow": [0, 60], "sock": [1e999, 1], "melon": [], "moon": {"a": 1}}}
    assert fishing.clean(bad) == {"caught": {"lint": [2, 90]}}
    assert fishing.clean(None) == fishing.clean({"caught": 3}) == fishing.fresh() == play_rules.fresh()["fish"]
    assert play_rules.clean({"fish": log})["fish"] == log and "3" not in play_rules.menu_name({**play_rules.fresh(), "fish": log}, "fish")
    assert "1/24" in play_rules.menu_name({**play_rules.fresh(), "fish": log}, "fish")


def test_the_last_three_live_in_the_tank():
    assert fish_book.housed(["lint", "yam", "lint", "x", 3, "moon", "snow"]) == ["lint", "moon", "snow"] and fish_book.housed({"a": 1}) == []
    for names in ([], ["lint"], ["warm", "lint"], ["snow", "warm", "whale"]):
        assert [f.id for f in fish_book.in_tank(fish_book.tank_code(names))] == names[::-1]
    home = {"fish": ["snow", "warm"]}
    assert nest.beat_of({}, "tank", 5, 3, 0) == 5 and nest.beat_of(home, "tank", 5, 3, 0) % 12 == 5
    drawn = {furniture.picture("tank", nest.beat_of(h, "tank", 5, 3, 0)).tobytes() for h in ({}, home, {"fish": ["snow"]}, {"fish": ["warm"]})}
    assert len(drawn) == 4
    for fish in fish_book.FISH:
        for beat in range(12):
            furniture.picture("tank", beat + 12 * fish_book.tank_code([fish.id] * 1))


def test_the_tank_is_saved():
    st = model.PetState(pets=[pet()])
    st.nest["fish"], st.life["play"]["fish"]["caught"]["yam"] = ["yam"], [2, 200]
    again = model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(1))
    assert again.nest["fish"] == ["yam"] and again.life["play"]["fish"]["caught"] == {"yam": [2, 200]}


# ── 玩起來 ────────────────────────────────────────────────────────────

def begin(c, clock, nature="curious"):  # noqa: F811
    v = next(iter(c.views.values()))
    v.pet.nature = nature
    assert c.start_game(v, "fish")
    run(c, clock, 1)
    return v, c.game


def bite(c, clock, g):  # noqa: F811
    run(c, clock, .5)
    g.tap(play_fishing.EDGE + 36, 12)
    run(c, clock, 20, until=lambda: g.phase == "wait" and g.line.biting > 0)
    assert g.phase == "wait" and g.line.biting > 0


def swap(g, name, long):
    """水裡只剩這一條。"""
    for one in list(g.pond):
        g._leave(one)
    one = fishing.Shadow(FISH[name], long, 36.0, 10.0, 1, 9.0)
    g.pond.append(one)
    g.items[id(one)] = g.board.add(one.fish.rows)


def test_a_round_from_the_first_line_to_one_more(ctl, clock):  # noqa: F811
    v, g = begin(ctl, clock)
    baits = g.baits
    assert baits == fishing.BAITS and len(g.pond) == 3 and len(g.crumbs) == baits
    swap(g, "yam", 200)
    bite(ctl, clock, g)
    g.press()                                                                    # 點牠和點水面一樣
    assert g.phase == "land" and g.log["caught"]["yam"] == [1, 200] and ctl.state.nest["fish"] == ["yam"]
    run(ctl, clock, 4, until=lambda: g.phase == "ready")
    assert g.baits == baits - 1 == len(g.crumbs) and not g.prize
    while g.phase != "rest":
        bite(ctl, clock, g)
        run(ctl, clock, 6, until=lambda: g.phase in ("ready", "rest"))           # 不點：牠吃掉就走了
    assert g.baits == 0 and g.log["caught"] == {"yam": [1, 200]}
    run(ctl, clock, 1)
    g.press()
    assert g.phase == "ready" and g.baits == baits and ctl.state.life["toys"]["fish"] == 1


def test_fast_casting_never_leaves_an_empty_pond(ctl, clock):  # noqa: F811
    """水裡釣光了、又馬上放線：還是有影子游進來，不會一直等。"""
    _v, g = begin(ctl, clock)
    for one in list(g.pond):
        g._leave(one)
    g.go("ready")
    run(ctl, clock, .35)
    g.tap(play_fishing.EDGE + 36, 12)
    assert g.phase == "wait" and not g.pond
    run(ctl, clock, 60, until=lambda: g.phase != "wait" or g.line.biting > 0)
    assert g.pond and g.line is not None and g.line.biting > 0


def test_too_early_scares_it_but_the_sleepy_one_forgives_once(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock, "sleepy")
    g.tap(play_fishing.EDGE + 36, 12)
    run(ctl, clock, 9, until=lambda: g.line is not None and g.line.bite_at > 0)
    before = g.baits
    g.tap(play_fishing.EDGE + 36, 12)
    assert g.phase == "wait" and g.baits == before
    g.line.biting, g.line.bite_at, g.t = 0.0, 99.0, 1.0
    g.tap(play_fishing.EDGE + 36, 12)
    assert g.phase == "miss" and g.baits == before - 1 and not g.log["caught"]


def test_before_anything_comes_you_can_put_the_line_elsewhere(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock)
    for one in g.pond:
        one.shy = 9.0
    g.tap(play_fishing.EDGE + 20, 12)
    run(ctl, clock, .6)
    g.tap(play_fishing.EDGE + 50, 12)
    assert g.phase == "wait" and g.line.x == 50 and g.baits == fishing.BAITS


@pytest.mark.parametrize("hold", [True, False])
def test_a_big_one_is_pulled_in_with_patience(ctl, clock, hold):  # noqa: F811
    _v, g = begin(ctl, clock)
    swap(g, "whale", 800)
    bite(ctl, clock, g)
    g._down(*g.board.xy(play_fishing.EDGE + 36, 12))
    assert g.phase == "reel" and g.held
    for _ in range(600):
        if g.phase != "reel":
            break
        g.held = hold or not g.reel.fighting and g.reel.tight < .8
        run(ctl, clock, DT)
    assert (g.phase, "whale" in g.log["caught"]) == (("miss", False) if hold else ("land", True))
    assert g.baits == fishing.BAITS - 1


def test_every_catch_fits_on_the_little_note(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock)
    for fish in fish_book.FISH:
        g._tell(f"{fish.name}　{fish.most} 微米　第一次釣到")
        x1, y1, x2, y2 = g.board.cv.bbox(*g.note)
        assert x1 >= 0 and y1 >= 0 and x2 <= g.board.w + 1, fish.name


def test_shadows_leave_the_water_around_them_alone(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock)
    image = ctl.images.rows(play_fishing.facing(FISH["lint"].rows, 1, True), ctl.scale, bg="")
    assert image.tk.call(image, "transparency", "get", 0, 0) and not image.tk.call(image, "transparency", "get", image.width() // 2, image.height() // 2)


def test_the_codex_has_a_page_for_them(ctl, clock):  # noqa: F811
    fishing.keep(ctl.state.life["play"]["fish"], FISH["yam"], 210)
    dex = rooms.DexDialog(ctl, "fish")
    try:
        assert dex._count("fish") == (1, 24) and dex.tabs.buttons["fish"].cget("text") == "釣魚 1/24"
        cards = {c.entry.id: c for c in dex._cards("fish")}
        assert not cards["yam"].entry.locked and cards["yam"].entry.note == "最大 210 微米"
        assert cards["whale"].entry.title == "？？？" and cards["sun"].entry.note == "夏天" and not cards["sun"].fact
        dex.pick("sun")
        assert "夏天釣得到" in dex.how.cget("text")
    finally:
        dex.win.destroy()
