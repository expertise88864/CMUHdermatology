"""毛孔挖寶：一面牆、碎片拼起來、擺進小窩（使用者 2026-12-30）。"""
import json
import random
from datetime import date

import pytest

from cmuh_common.desk_pet import dig_book, digging, keepsakes, model, nest, play_digging, play_rules, rooms, sprites
from test_pet_games_2026_12_28 import DAY, clock, ctl, pet, run  # noqa: F401 — 同一套準備

RELIC = dig_book.RELIC


def flat(things, layers=1, stands=digging.STANDS):
    return digging.Wall([[layers] * digging.WIDE for _ in range(digging.TALL)], list(things), stands)


# ── 挖得到什麼 ────────────────────────────────────────────────────────

def test_every_relic_can_be_cut_and_put_together_again():
    assert len(RELIC) == 8 and len({r.name for r in dig_book.RELICS}) == 8 and not set(RELIC) & set(dig_book.BIT)
    for relic in dig_book.RELICS:
        many, across = dig_book.pieces(relic), len(relic.rows[0]) // (relic.cut[0] * dig_book.CELL)
        assert 2 <= many <= 4 and all(c in ".o" or c in sprites.BASE_PAL for row in relic.rows for c in row)
        parts = [dig_book.piece(relic, n) for n in range(many)]
        assert all(len(p) == relic.cut[1] * 5 and {len(r) for r in p} == {relic.cut[0] * 5} for p in parts)
        rows = tuple("".join(rows) for n in range(0, many, across) for rows in zip(*parts[n:n + across], strict=True))
        assert rows == relic.rows == dig_book.so_far(relic, frozenset(range(many))) != dig_book.so_far(relic, frozenset({0}))
        assert len(relic.text) <= 24 and relic.text[-1] == "。"


@pytest.mark.parametrize("nature", ["", "glutton", "sleepy"])
def test_a_wall_hides_a_few_things_that_never_overlap(nature):
    for seed in range(150):
        wall = digging.wall(random.Random(seed), digging.fresh(), nature)
        cells = [c for t in wall.things for c in t.cells]
        assert len(cells) == len(set(cells)) and all(0 <= x < digging.WIDE and 0 <= y < digging.TALL for x, y in cells)
        assert len(wall.things) == (4 if nature == "glutton" else 3) and sum(t.n >= 0 for t in wall.things) == 2
        assert {n for row in wall.layers for n in row} <= {1, 2, 3} and wall.stands == digging.STANDS + (6 if nature == "sleepy" else 0)
        assert nature != "glutton" or any(t.what == "snack" for t in wall.things)


def test_only_pieces_you_do_not_have_are_buried():
    log = digging.fresh()
    log["done"] = {name: "2026-12-01" for name in RELIC if name != "crown"}
    log["have"] = {"crown": [0, 2]}
    assert digging.missing(log) == [("crown", 1)]
    for seed in range(40):
        assert [(t.what, t.n) for t in digging.wall(random.Random(seed), log).things if t.n >= 0] == [("crown", 1)]
    log["done"]["crown"] = "2026-12-02"
    assert len(digging.wall(random.Random(1), log).things) == 4 and not digging.missing(log)


# ── 挖 ────────────────────────────────────────────────────────────────

def test_the_spoon_is_wide_and_the_brush_is_gentle():
    wall = flat([], 2)
    wall.things = [digging.Hidden("button", -1, 5, 5, 1, 1)]
    assert len(wall.dig(digging.SPOON, 2, 2)[0]) == 5 and wall.shaken == 3
    assert len(wall.dig(digging.SPOON, 0, 0)[0]) == 3 and len(wall.dig(digging.BRUSH, 9, 6)[0]) == 1 and wall.shaken == 7
    wall.layers[2][2] = 0
    assert wall.dig(digging.BRUSH, 2, 2) == ([], []) and wall.shaken == 7         # 已經挖空的地方：不算


def test_a_thing_comes_out_only_when_all_of_it_shows():
    piece = digging.Hidden("crown", 1, 3, 2, 1, 2)
    wall = flat([piece])
    assert wall.dig(digging.BRUSH, 3, 2)[1] == [] and wall.seen(piece) and not wall.over
    assert wall.dig(digging.BRUSH, 3, 3)[1] == [piece] == wall.found and wall.over and not wall.fallen


def test_the_wall_gives_way():
    wall = flat([digging.Hidden("button", -1, 9, 6, 1, 1)], 3, 4)
    wall.dig(digging.SPOON, 1, 1)
    wall.dig(digging.SPOON, 1, 1)
    assert wall.fallen and wall.shaken == 4 and wall.dig(digging.SPOON, 5, 5) == ([], [])


def test_the_nose_is_always_right():
    for seed in range(200):
        rng = random.Random(seed)
        wall = digging.wall(rng, digging.fresh(), "curious")
        cells = {c for t in wall.things for c in t.cells}
        a = digging.sniff(wall, rng)
        assert a.column == -1 and any(y == a.row for _x, y in cells)
        both = digging.sniff(wall, rng, "curious")
        assert (both.column, both.row) in cells
        side = digging.sniff(wall, rng, column=True)
        assert side.row == -1 and side.column in {x for x, _y in cells}
    wall = digging.wall(random.Random(3), digging.fresh(), "glutton")
    snack = next(t for t in wall.things if t.what == "snack")
    assert digging.sniff(wall, random.Random(1), "glutton").row == snack.y
    for row in wall.layers:
        row[:] = [0] * digging.WIDE
    assert digging.sniff(wall, random.Random(1)) is None


# ── 記得的事 ──────────────────────────────────────────────────────────

def test_pieces_become_a_keepsake():
    log, day = digging.fresh(), date(2026, 12, 30)
    assert [digging.keep(log, RELIC["crown"], n, day) for n in (2, 0, 0)] == [False] * 3 and log["have"] == {"crown": [0, 2]}
    assert digging.keep(log, RELIC["crown"], 1, day) and log == {"have": {}, "done": {"crown": "2026-12-30"}, "clean": 0}
    assert digging.clean(json.loads(json.dumps(log))) == log
    assert "1/8" in play_rules.menu_name({**play_rules.fresh(), "dig": log}, "dig")
    bad = {"have": {"crown": [1, 1, 9, "x", True], "cup": "x", "dragon": [1], "vase": []}, "done": {"record": "someday", "fossil": "2026-12-01"}, "clean": -3}
    assert digging.clean(bad) == {"have": {"crown": [1]}, "done": {"fossil": "2026-12-01"}, "clean": 0}
    full = digging.clean({"have": {"record": [0, 1]}, "done": {"record": "someday"}})       # 全都有卻沒有拼好的日期：還拼得完
    assert full["have"] == {"record": [0]} and ("record", 1) in digging.missing(full)
    assert digging.clean(None) == digging.clean({"have": 3, "done": []}) == digging.fresh()


def test_a_finished_relic_can_stand_in_the_room_and_stays_there():
    st = model.PetState(pets=[pet()])
    assert not nest.owns(st, "dig:vase")
    st.life["play"]["dig"]["done"]["vase"] = "2026-12-30"
    assert nest.owns(st, "dig:vase") and nest.put(st, "dig:vase") and keepsakes.origin("dig:vase") == "毛孔裡挖到的"
    row = next(r for r in st.nest["items"] if r[0] == "dig:vase")
    assert row[2] >= nest.thing("dig:vase").size[1]                              # 沒有頂到天花板
    again = model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(1))
    assert nest.placed(again.nest, "dig:vase") and nest.thing("dig:vase").name == "有魚的花瓶"


# ── 玩起來 ────────────────────────────────────────────────────────────

def begin(c, clock, things=None, nature="curious"):  # noqa: F811
    v = next(iter(c.views.values()))
    v.pet.nature = nature
    assert c.start_game(v, "dig")
    g = c.game
    if things is not None:
        g.board.drop(*g.under.values())
        g.wall = flat(things)
        g.under = {t: g.board.add(t.rows) for t in things}
    run(c, clock, 3, until=lambda: g.phase == "dig")
    assert g.phase == "dig" and g.scents
    return v, g


def click(g, x, y):
    g._down(*g.board.xy(play_digging.EDGE + (x + .5) * 5, g._up(y) + 2))


def test_from_the_first_stroke_to_the_next_wall(ctl, clock):  # noqa: F811
    ctl.state.life["play"]["dig"]["have"]["crown"] = [0, 2]
    _v, g = begin(ctl, clock, [digging.Hidden("crown", 1, 3, 2, 1, 2), digging.Hidden("snack", -1, 7, 5, 1, 1)])
    g.swap()
    assert g.tool == digging.BRUSH
    click(g, 3, 2)
    assert g.phase == "dig" and g.wall.shaken == 1 and g.wall.layers[2][3] == 0
    click(g, 3, 3)
    assert g.phase == "found" and ctl.state.life["play"]["dig"]["done"] == {"crown": DAY.isoformat()}
    run(ctl, clock, 5, until=lambda: g.phase == "dig")
    click(g, 7, 5)
    run(ctl, clock, 5, until=lambda: g.phase == "rest")
    assert g.phase == "rest" and g.log["clean"] == 1 and ctl.state.life["toys"]["dig"] == 1
    run(ctl, clock, 1)
    g.press()
    assert g.phase == "sniff" and len(g.wall.things) == 3 and g.wall.shaken == 0


def test_one_spoon_can_finish_a_relic_with_its_last_two_pieces(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock, [digging.Hidden("record", 0, 3, 2, 1, 1), digging.Hidden("record", 1, 4, 2, 1, 1), digging.Hidden("snack", -1, 7, 5, 1, 1)])
    g._pick(digging.SPOON)
    for x in (3, 4):
        g.wall.layers[2][x] = 1
    click(g, 3, 2)
    assert g.phase == "found" and [(whole, set(have)) for _t, whole, have in g.new] == [(False, {0}), (True, {0, 1})]
    told = []
    g._tell = lambda text, *_a: told.append(text)
    run(ctl, clock, 8, until=lambda: g.phase == "dig")
    assert ctl.game is g and g.phase == "dig" and g.log["done"] == {"record": DAY.isoformat()}
    said = [text for text in told if text]
    assert "1/2" in said[0] and said[1].startswith("拼好了")


def test_a_fallen_wall_shows_what_was_left(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock, [digging.Hidden("vase", 0, 0, 0, 2, 1)])
    g.wall.shaken, g.again = g.wall.stands - 1, True
    click(g, 9, 6)
    run(ctl, clock, 3, until=lambda: g.phase == "rest")
    assert g.phase == "rest" and not any(map(any, g.wall.layers)) and not g.log["have"] and not g.log["clean"]
    assert "有魚的花瓶" in g.board.cv.itemcget(g.note[1], "text")


def test_tools_can_be_changed_by_clicking_them(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock)
    for ahead, tool in ((5, digging.BRUSH), (16, digging.SPOON), (40, digging.SPOON)):
        g._down(*g.board.xy(play_digging.EDGE + ahead, play_digging.TALL + 7))
        assert g.tool == tool and g.wall.shaken == 0


def test_a_good_friend_smells_again_half_way(ctl, clock):  # noqa: F811
    v, g = begin(ctl, clock)
    v.pet.bond = 0
    g.wall.shaken = g.wall.stands // 2 + 1
    x, y = next((x, y) for y in range(7) for x in range(10) if g.wall.layers[y][x] == 3 or not any((x, y) in t.cells for t in g.wall.things))
    g.hit(x, y)
    assert g.phase == "dig"
    v.pet.bond = 200
    g.wall.layers[y][x] = 3
    g.hit(x, y)
    assert g.phase == "sniff" and g.again


def test_every_note_fits(ctl, clock):  # noqa: F811
    _v, g = begin(ctl, clock)
    for relic in dig_book.RELICS:
        for text in (f"拼好了！{relic.name}，可以擺進小窩", f"還埋著：{relic.name}的碎片，下次還會有", f"{relic.name}的碎片　2/4"):
            g._tell(text)
            x1, y1, x2, y2 = g.board.cv.bbox(*g.note)
            assert x1 >= 0 and y1 >= 0 and x2 <= g.board.w + 1, text


def test_unfinished_ones_are_listed_in_the_room(ctl, clock):  # noqa: F811
    play = ctl.state.life["play"]["dig"]
    play["have"]["crown"], play["done"]["cup"] = [0], "2026-12-30"
    room = rooms.NestWindow(ctl)
    try:
        room.tabs.value.set("small")
        room._shelf()
        entries = {e.id: e for e in room.shelf._entries}
        assert entries["dig:cup"].title == "古代的杯子" and entries["more:crown"].note == "再挖 2 片" and entries["more:crown"].locked
    finally:
        room.win.destroy()
