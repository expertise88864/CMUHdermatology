"""教牠一招從四招變十二招、每一隻自己學、小表演（使用者 2026-12-30）。"""
import json
import math
import random

import pytest

from cmuh_common.desk_pet import life, model, nature, play_lines, play_rules, play_tricks, play_view, profile, quirks, tricks
from test_pet_games_2026_12_28 import DAY, clock, ctl, pet, run  # noqa: F401 — 同一套準備

ALL = dict.fromkeys(tricks.TRICKS, 9)
DT = 1 / 30


def path(name):
    """照卡片上寫的拿：每 1/30 秒一個位置（往前幾格、離地幾格）。"""
    def still(x, up, secs=1.2):
        return [(x, up)] * round(secs / DT)

    def shake(x, up, dx=0.0, dy=0.0, secs=2.2):
        return [(x + dx * math.sin(n * DT * 9), up + dy * math.sin(n * DT * 9)) for n in range(round(secs / DT))]

    def move(a, b, secs):
        many = round(secs / DT)
        return [(a[0] + (b[0] - a[0]) * n / many, a[1] + (b[1] - a[1]) * n / many) for n in range(many + 1)]
    return {
        "stand": move((26, 34), (4, 34), .3) + still(4, 34), "jump": move((26, 60), (4, 60), .3) + still(4, 60), "down": move((40, 30), (24, 3), .3) + still(24, 3), "wave": shake(26, 18, dx=9), "up": shake(0, 36, dx=11), "roll": shake(18, 2, dx=11),
        "nod": shake(27, 17, dy=9), "shy": still(24, 20, .5) + move((24, 20), (110, 60), .15) + still(110, 60, .3),
        "spin": [(26 * math.cos(n * DT * 5), 18 + 24 * math.sin(n * DT * 5)) for n in range(60)],
        "belly": move((24, 3), (6, 34), .4) + still(6, 34, .3), "curl": still(24, 3, 1.6), "walk": move((4, 34), (26, 34), 1.0)}[name]


def seen(name, did="", wish="", facing=1, sure=True):
    lure = tricks.Lure()
    return next((t for x, up in path(name) if (t := lure.step(DT, x, up, facing, lambda _t: sure, did, wish))), "")


# ── 看懂餅乾屑 ────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", tricks.TRICKS)
@pytest.mark.parametrize("sure", [True, False])
@pytest.mark.parametrize("facing", [1, -1])
def test_every_way_on_a_card_is_understood(name, sure, facing):
    assert seen(name, tricks.FIRST.get(name, ""), name, facing, sure) == name


@pytest.mark.parametrize("name", tricks.TRICKS)
def test_without_a_card_it_means_the_same(name):
    assert seen(name, tricks.FIRST.get(name, "")) == name


def test_the_card_settles_what_could_mean_two_things():
    lure = tricks.Lure()
    held = [t for x, up in path("belly") + path("stand")[10:] if (t := lure.step(DT, x, up, 1, lambda _t: True, "down", "stand"))]
    assert held == ["stand"]                                                     # 剛趴下，卡片要的是站起來，不是翻肚子
    assert seen("curl", "down", "down") == ""                                     # 同一招不會一直重做


def test_crumbs_far_away_or_at_the_mouth_ask_for_nothing():
    for x, up in ((10, 14), (110, 30), (0, 200)):
        lure = tricks.Lure()
        assert not any(lure.step(DT, x, up, 1, lambda _t: True) for _ in range(90))


# ── 每一隻自己學 ──────────────────────────────────────────────────────

def test_gifted_ones_learn_faster():
    one = pet(tricks={}, nature="sleepy")
    assert quirks.of(one, "trick") == "roll" and {t for t in tricks.TRICKS if tricks.need(one, t) == 2} == {"curl", "down", "roll"}
    assert [tricks.practised(one, "curl") for _ in range(3)] == [False, True, False]
    assert [tricks.practised(one, "spin") for _ in range(5)] == [False, False, False, True, False] and tricks.known(one) == ["spin", "curl"]
    assert set(tricks.GIFTS) == {n.id for n in nature.NATURES} and all(t in tricks.TRICKS for pair in tricks.GIFTS.values() for t in pair)


def test_what_was_known_before_stays_with_every_pet():
    old = {"pets": [{"id": 1, "stage": 4}, {"id": 2, "stage": 0}], "family": [{"id": 3, "stage": 4}], "life": {"play": {"tricks": {"stand": 5, "fly": 3, "spin": "x"}}}}
    st = model.state_from_dict(old, DAY, random.Random(1))
    assert [p.tricks for p in (*st.pets, *st.family)] == [{"stand": 5}, {}, {"stand": 5}] and "tricks" not in st.life["play"]
    st.family[0].tricks["down"] = 2
    again = model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(1))
    assert again.pets[0].tricks == {"stand": 5} and again.family[0].tricks == {"stand": 5, "down": 2}
    assert tricks.clean(None) == tricks.clean([1]) == {} and tricks.clean({"up": 1e999, "nod": -4}) == {"nod": 0}


def test_cards_go_through_everything_and_start_with_what_is_half_learnt():
    one = pet(tricks={"nod": 1})
    assert tricks.next_to_learn(one) == "nod"
    one.tricks = {}
    first = trick = tricks.next_to_learn(one)
    round_trip = {trick := tricks.next_to_learn(one, trick) for _ in tricks.TRICKS}
    assert first in tricks.TRICKS and round_trip == set(tricks.TRICKS)
    one.tricks = dict(ALL)
    assert tricks.next_to_learn(one) in tricks.TRICKS and tricks.next_to_learn(one, "shy") == "stand"


def test_tables_are_complete():
    names = set(tricks.TRICKS)
    assert len(names) == 12 and names == set(tricks.WAY) == set(play_tricks.SHAPE) == set(play_tricks.ROUTE) == set(play_view.SHOWN) == set(quirks.KIND["trick"].options)
    assert quirks.KIND["trick"].options == tricks.TRICKS and set(play_tricks.ENDING) == set(tricks.GIFTS)
    assert all(len(w) <= 11 for w in tricks.WAY.values())


# ── 節目單 ────────────────────────────────────────────────────────────

def test_a_program_never_repeats_and_uses_what_it_can():
    for many in (3, 5, 12):
        one = pet(tricks=dict(list(ALL.items())[:many]))
        for seed in range(30):
            rows = tricks.program(one, random.Random(seed))
            flat = [t for row in rows for t in row]
            assert [len(r) for r in rows] == [3, 4, 5] and all(a != b for a, b in zip(flat, flat[1:], strict=False)) and len(set(flat)) == min(many, 12)


# ── 在桌面上 ──────────────────────────────────────────────────────────

def lead(ctl, clock, name):  # noqa: F811
    """用游標照著卡片帶。"""
    v, sc = ctl.game.v, ctl.scale
    x0, facing, size = v.x, v.dir, 6 * sc
    for x, up in path(name):
        ctl.held.at = (round(x0 + x * facing * sc - 12 - size / 2), round(v.y - up * sc - 6 - size / 2))
        run(ctl, clock, DT, DT)
        if ctl.game is None or ctl.game.phase == "act":
            return


def test_a_trick_is_done_rewarded_and_later_shown_by_itself(ctl, clock, monkeypatch):  # noqa: F811
    v = ctl.views[1]
    v.pet.tricks = {}
    ctl.held.at = (int(v.x), int(v.y - 34 * ctl.scale))
    ctl.start_game(v, "trick")
    g = ctl.game
    run(ctl, clock, 2)
    assert g.phase == "watch"                                                     # 游標本來就停在那裡，不算
    lead(ctl, clock, "stand")
    assert run(ctl, clock, 3, until=lambda: g.phase == "act") and g.did == "stand"
    run(ctl, clock, 1.2)
    ctl.held.at = (int(v.x + v.dir * 10 * ctl.scale - 20), int(v.y - 14 * ctl.scale - 15))
    assert run(ctl, clock, 4, until=lambda: g.phase == "chew")
    assert v.pet.tricks == {"stand": 1} and g.card.trick == "stand" and not ctl.views[2].pet.tricks.get("wave")
    ctl.end_game()
    v.pet.tricks = {"spin": 9}
    import types
    ctl.rng = types.SimpleNamespace(random=lambda: 0.0, choice=lambda rows: rows[0], uniform=lambda a, b: a)
    ctl._gesture(v)
    assert v.act is not None and v.act.id == play_view.SHOWN["spin"].id


@pytest.mark.parametrize("name", tricks.TRICKS)
def test_every_trick_can_be_led_with_the_mouse(ctl, clock, name):  # noqa: F811
    v = ctl.views[1]
    v.pet.tricks = dict(ALL)
    ctl.start_game(v, "trick")
    g = ctl.game
    g.turn_to(name)
    run(ctl, clock, .3, DT)
    if first := tricks.FIRST.get(name):
        lead(ctl, clock, first)
        assert g.did == first and run(ctl, clock, 3, DT, lambda: g.phase == "beg")
    lead(ctl, clock, name)
    assert g.phase == "act" and g.did == name
    x, facing = v.x, v.dir
    assert run(ctl, clock, 5, DT, lambda: g.phase == "beg") and v.lift == 0 and abs(v.x - x) < 1 and v.dir == facing
    assert ("trick" in v.pet.found) == (name == quirks.of(v.pet, "trick"))


def test_a_click_on_the_card_turns_it(ctl, clock):  # noqa: F811
    v = ctl.views[1]
    ctl.start_game(v, "trick")
    g = ctl.game
    shown = g.card.trick
    g._touch(*g.board.xy(g.card.AT, 20))
    assert g.card.trick != shown
    shown = g.card.trick
    g._touch(*g.board.xy(5, 20))
    assert g.card.trick == shown


def _go(ctl, clock, g):  # noqa: F811
    assert run(ctl, clock, 12, DT, lambda: g.phase in ("lead", "memo"))


def test_a_clean_show_gets_every_star(ctl, clock):  # noqa: F811
    v = ctl.views[1]
    v.pet.tricks = {t: 9 for t in ("stand", "down", "wave", "curl", "belly")}
    ctl.state.family = [pet(id=9, name="米粒")]
    ctl.start_game(v, "show")
    g = ctl.game
    covered = 0
    for row in g.rounds:
        _go(ctl, clock, g)
        for n, name in enumerate(row):
            assert g.card.trick == name and g.at == n
            if g.round and n:
                covered += not g.card.open
            if first := tricks.FIRST.get(name):
                lead(ctl, clock, first)
                assert g.did == first
                run(ctl, clock, 3, DT, lambda: g.phase == "lead")
            lead(ctl, clock, name)
            assert g.phase == "act" and g.did == name
            assert run(ctl, clock, 5, DT, lambda: g.phase in ("lead", "clap"))
        assert g.phase == "clap"
        run(ctl, clock, 1.9, DT)
    assert covered == 7 and g.total == tricks.FULL == 24 and ctl.state.life["play"]["show"] == 24
    assert run(ctl, clock, 5, DT, lambda: ctl.game is None) and play_rules.menu_name(ctl.state.life["play"], "show", v.pet) == "小表演（最多 24 顆星）"


@pytest.mark.parametrize("frame", [.012, .06, .1])
def test_the_end_of_a_show_counts_once_on_slow_and_fast_computers(ctl, clock, monkeypatch, frame):  # noqa: F811
    v = ctl.views[1]
    v.pet.tricks = {t: 9 for t in ("stand", "down", "wave")}
    ctl.start_game(v, "show")
    g = ctl.game
    done, said = [], []
    monkeypatch.setattr(g, "counted", lambda: done.append(1))
    monkeypatch.setattr(g, "say", lambda text, secs: said.append(text))
    _go(ctl, clock, g)
    while g.round < len(g.rounds) - 1:
        g._round()
    g.at = len(g.cards) - 1
    g._mark()
    g.did, g.total = g.card.trick, 5
    g.acted()
    assert g.phase == "clap" and not done
    run(ctl, clock, 1.2, frame)
    best = g.total
    assert done == [1] and ctl.state.life["play"]["show"] == best == 7 and said == [play_lines.BEST_SHOW.format(n=best)]


def test_a_wrong_one_or_a_peek_costs_one_star_and_nothing_else(ctl, clock):  # noqa: F811
    v = ctl.views[1]
    v.pet.tricks = {t: 9 for t in ("stand", "down", "wave")}
    ctl.start_game(v, "show")
    g = ctl.game
    _go(ctl, clock, g)
    wrong = "wave" if g.card.trick != "wave" else "down"
    lead(ctl, clock, wrong)
    assert g.did == wrong and run(ctl, clock, 5, DT, lambda: g.phase == "lead") and g.at == 0 and not g.card.stars
    run(ctl, clock, 2.8, DT)
    lead(ctl, clock, g.card.trick)
    assert run(ctl, clock, 5, DT, lambda: g.at == 1) and g.cards[0].stars == 1
    g._cover()
    g._touch(*g.board.xy(g.card.at, 20))
    assert g.card.open and g.card.slips == 1


def test_an_old_friend_does_the_last_one_alone(ctl, clock):  # noqa: F811
    v = ctl.views[1]
    v.pet.bond = 500
    ctl.start_game(v, "show")
    g = ctl.game
    _go(ctl, clock, g)
    g.round, g.at = 2, 0
    g.cards = g.cards[:1]
    g.go("lead")
    assert g.alone and run(ctl, clock, 6, DT, lambda: g.phase == "clap") and g.cards[0].stars == 2


def test_the_stage_waits_until_it_knows_three(ctl):  # noqa: F811
    v = ctl.views[1]
    v.pet.tricks = {"stand": 9, "spin": 9}
    assert not ctl.start_game(v, "show") and ctl.game is None
    assert play_rules.menu_name(ctl.state.life["play"], "show", v.pet) == "小表演（再學會 1 招就能上台）"


def test_its_page_lists_what_it_can():
    one = pet(tricks={"stand": 9, "wave": 9})
    page = {name: words for name, words, _k in profile.rows(one, DAY)}
    assert page["會的招式"] == "站起來、揮揮手" and "還不知道" in page["自己的絕招"]
    assert life.TOYS["show"] == "小表演"
