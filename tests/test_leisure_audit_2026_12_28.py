"""休閒模式盤點後修的幾件事（2026-12-28）：家族不會少人、看診中不吵、換新的蛋出來養、看得到小算擲骰、數獨點得快。"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common import game_fx, game_launcher, game_table, leisure_tab
from cmuh_common.desk_pet import card, catalog, life_view, model, trips
from cmuh_common.desk_pet import window as W
from cmuh_common.floating_clinic import RoomStatus
from cmuh_common.tablegames import dicepoker, dicepoker_brain, dicepoker_ui, sudoku_ui

MORNING = datetime(2027, 3, 10, 9, 0)                       # 星期三
DAY = MORNING.date()


def grown(n, name="豆豆", **more):
    return model.Pet(id=n, name=name, stage=catalog.ADULT, hatched_on="2026-10-03", **more)


def egg(n, variety="cream"):
    return model.Pet(id=n, name=f"蛋{n}", variety=variety)


def full_state(eggs=0):
    st = model.new_state(DAY, random.Random(1))
    st.pets[:] = [grown(1), grown(2, "阿蟎"), grown(3, "米粒")]
    st.family[:] = [egg(n) for n in range(10, 10 + eggs)]
    st.next_id = 1000
    return st


# ── 毛囊家族 ──

def test_a_full_family_never_loses_anyone():
    st = full_state(model.FAMILY_MAX - 1)
    st.family.insert(0, grown(9, "老大"))
    for p in st.pets:
        p.adult_meals = catalog.LAY_EVERY - 1
    before = [p.id for p in st.family]
    assert not [e for p in st.pets for e in model._grow(st, p, DAY, random.Random(1)) if e.kind == "egg"]
    assert [p.id for p in st.family] == before
    assert "住滿了" in card.words(st, st.pets[0], MORNING).goal
    st.family.pop()                                         # 有空位了，下一餐就生
    assert [e.kind for e in model._grow(st, st.pets[0], DAY, random.Random(1))] == ["egg"] and st.pets[0].adult_meals == 0


def test_reading_an_old_file_keeps_the_whole_family():
    st = full_state(model.FAMILY_MAX + 30)
    st.family.insert(0, grown(9, "老大"))
    again = model.state_from_dict(st.to_dict(), DAY, random.Random(1))
    assert len(again.family) == model.FAMILY_MAX + 31 and again.family[0].name == "老大"


def test_the_egg_to_raise_is_a_kind_you_have_not_got():
    st = full_state()
    st.unlocked["varieties"] = ["cream"]
    st.family[:] = [egg(10, "matcha"), egg(11, "cream"), grown(12)]
    assert st.family[model.waiting_egg(st)].id == 10
    new = model.swap_egg(st, 2)
    assert new.id == 10 and [p.id for p in st.pets] == [1, 3, 10] and [p.id for p in st.family] == [11, 12, 2]
    st.family[:] = [grown(12)]
    assert model.waiting_egg(st) is None and model.swap_egg(st, 1) is None and len(st.pets) == 3


def test_rain_gear_counts_days_not_a_streak():
    st = model.new_state(DAY, random.Random(1))
    rng, day = random.Random(1), MORNING
    for n in range(5):
        model.tick_meals(st, day, {1})
        assert model.feed(st, day, rng)[0]
        assert st.has("items", "raincoat") == (n == 4)
        model.tick_meals(st, day + timedelta(days=1), {1})   # 隔天沒餵
        day += timedelta(days=2)
    old = st.to_dict()
    del old["stats"]["fed_days"]
    old["stats"]["streak"] = 3
    assert model.state_from_dict(old, DAY, rng).stats["fed_days"] == 3


def test_the_gomoku_line_names_the_real_opponent():
    from cmuh_common.gomoku import ui
    st = full_state()
    st.wins = {"gomoku": 12}
    said = [line for key, line in trips._facts(st, MORNING, 1) if key.startswith("gomoku")]
    assert len(said) == 1 and ui.FRIEND in said[0] and "老穩" not in said[0]


def test_five_dailies_have_their_own_green():
    assert len(leisure_tab._FILLED) == len(game_launcher.DAILY) + 1 == len(set(leisure_tab._FILLED))


# ── 桌面上 ──

@pytest.fixture
def ctl(tk_root, tmp_path, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(W, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(W, "window_top_below", lambda *_a: None)
    monkeypatch.setattr(W, "free_edges", lambda _wa: (True, True))
    monkeypatch.setattr(W, "work_area", lambda: (0, 0, 1920, 1040))
    box = SimpleNamespace(now=MORNING, rooms=[])
    made = W.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: list(box.rooms), now=lambda: box.now, rng=random.Random(5))
    st = full_state()
    made.state.pets[:], made.state.next_id = st.pets, st.next_id
    made.state.fortune_seen = f"{DAY}|1"
    made.state.life["joke"]["on"] = False
    made.state.life["tale"]["day"] = DAY.isoformat()
    made.idle_seconds = lambda: 1.0
    made.set_enabled(True)
    made.box, made.clock = box, clock
    go(made, 12)
    made.close_fortune()
    yield made
    made.shutdown()


def go(ctl, secs, step=.25):
    """往前走，回傳畫出來的話。"""
    out = []
    for v in ctl.views.values():
        real = type(v)._draw_bubble
        v._draw_bubble = lambda text, v=v, real=real: (out.append(text) if text else None, real(v, text))[1]
    for _ in range(round(secs / step)):
        ctl.clock[0] += step
        ctl.box.now += timedelta(seconds=step)
        ctl._tick()
        if ctl._after is not None:
            ctl.root.after_cancel(ctl._after)
            ctl._after = None
    for v in ctl.views.values():
        v.__dict__.pop("_draw_bubble", None)
    return out


def clinic(ctl, on):
    ctl.box.rooms = [RoomStatus(room="101", slot="上午", doctor="王醫師", fetched=True, light="5", waiting=4 if on else 0, closed=not on)]
    ctl._poll_status()


def test_a_game_won_during_clinic_waits_until_it_is_over(ctl):
    clinic(ctl, True)
    go(ctl, 5)
    assert ctl.quiet and {v.state for v in ctl.views.values()} == {"curl"}
    for info in ({"result": "win", "counted": True, "streak": 5, "record": True, "level": "hard"}, {"result": "loss"}):
        ctl._on_game("gomoku", info)
        assert go(ctl, 3) == [] and {v.state for v in ctl.views.values()} == {"curl"}
    assert ctl.state.has("items", "gosock")                  # 拿到的照樣拿到
    clinic(ctl, False)
    words = go(ctl, 25)
    assert any("剛剛那一局" in w for w in words) and any("棋子襪" in w for w in words)
    assert not any("剛剛那一局" in w for w in go(ctl, 30))


def test_out_of_clinic_it_still_dances(ctl):
    ctl._on_game("gomoku", {"result": "win", "counted": True})
    assert "dance" in {v.state for v in ctl.views.values()}


def ask_egg(ctl):
    ctl.state.family[:] = [egg(10, "matcha")]
    ctl._life_start(ctl.clock[0])
    for _ in range(400):
        go(ctl, .5)
        if v := next((v for v in ctl.views.values() if v.answers), None):
            return v
    raise AssertionError("沒有問")


def press(v, what):
    left, top, right, bottom, _ = next(a for a in v.answers if a[4] == what)
    e = SimpleNamespace(x_root=500, y_root=500, x=(left + right) / 2, y=(top + bottom) / 2)
    v._press(e)
    v._release(e)


def test_a_new_egg_can_take_someones_place(ctl):
    v = ask_egg(ctl)
    assert v.bubble_text == life_view.EGG_WORDS and [a[4] for a in v.answers] == ["egg:1", "egg:2", "egg:3", "egg:0"]
    assert all(0 <= a[0] < a[2] <= v.w and 0 <= a[1] < a[3] for a in v.answers)
    x = ctl.views[2].x
    press(v, "egg:2")
    assert set(ctl.views) == {1, 3, 10} and ctl.views[10].x == x and [p.id for p in ctl.state.family] == [2]
    assert any("阿蟎去睡了" in w for w in go(ctl, 4))


def test_not_now_means_a_few_weeks(ctl):
    v = ask_egg(ctl)
    press(v, "egg:0")
    assert ctl.state.life["egg"] == (DAY + timedelta(days=life_view.EGG_LATER)).isoformat() and len(ctl.state.family) == 1
    ctl._life_start(ctl.clock[0])
    assert life_view.EGG_WORDS not in go(ctl, 100)


def test_an_unanswered_question_leaves_no_joke_sign(ctl):
    v = ask_egg(ctl)
    ctl.state.life["joke"]["on"] = True
    go(ctl, life_view.EGG_ASK + 2, step=.1)
    assert not v.answers and not v._joke_items and ctl.state.life["egg"] == (DAY + timedelta(days=life_view.EGG_MISSED)).isoformat()


def test_no_question_during_clinic_or_without_an_egg(ctl):
    ctl._life_start(ctl.clock[0])
    assert life_view.EGG_WORDS not in go(ctl, 100)           # 沒有蛋
    ctl.state.family[:] = [egg(10)]
    ctl._life_start(ctl.clock[0])
    clinic(ctl, True)
    assert life_view.EGG_WORDS not in go(ctl, 100)


def test_swapping_from_the_menu_closes_the_open_question(ctl):
    v = ask_egg(ctl)
    ctl.state.family.append(egg(11, "sunny"))
    ctl.swap_egg(next(p for p in (1, 2, 3) if ctl.views[p] is not v))
    assert not v.answers
    go(ctl, life_view.EGG_ASK + 2, step=.1)
    assert ctl.state.life["egg"] == (DAY + timedelta(days=life_view.EGG_NEXT)).isoformat() and len(ctl.views) == 3


def test_the_family_page_keeps_your_choice_and_finds_pets_by_number(ctl):
    from cmuh_common.desk_pet import rooms
    ctl.state.family[:] = [grown(9, "老大"), *(egg(n) for n in range(20, 20 + rooms._ROWS + 5))]
    page = rooms.DexDialog(ctl, "family")
    page.swap.value.set("3")
    page._more()
    assert page.swap.value.get() == "3"
    ctl.swap_egg(1)                                         # 視窗開著，桌面上換了一隻
    page._bring(9)
    assert {p.id for p in ctl.state.pets} >= {2, 9} and 3 in {p.id for p in ctl.state.family}
    before = [p.id for p in ctl.state.pets]
    page._bring(9)                                          # 已經不在家族裡
    assert [p.id for p in ctl.state.pets] == before


def test_stroking_counts_where_you_stroke(ctl):
    v = next(iter(ctl.views.values()))
    ctl.state.trips["rubs"] = [0, 0]
    v.dir = 1
    for x in (v.x + v.extent()[0] * .7, v.x - v.extent()[0] * .7, v.x - v.extent()[0] * .7):
        v.rub_x = x
        ctl.rubbed(v)
    assert ctl.state.trips["rubs"] == [1, 2]


# ── 小算擲給你看 ──

@pytest.mark.parametrize("turn", [dicepoker.ai_turn, dicepoker_brain.turn])
def test_the_throws_you_see_are_the_ones_that_happened(turn):
    for seed in range(12):
        plain, watched, seen = dicepoker.Player(random.Random(seed)), dicepoker.Player(random.Random(seed)), []
        assert turn(plain) == turn(watched, seen) and plain.sheet.filled == watched.sheet.filled
        assert 1 <= len(seen) <= 3 and seen[-1] == (watched.dice, [True] * 5)
        for (dice, kept), (after, _k) in zip(seen, seen[1:], strict=False):
            assert all(a == b for a, b, k in zip(dice, after, kept, strict=True) if k)


@pytest.fixture
def dice(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    w = dicepoker_ui.DicePokerWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(3))
    w.win.withdraw()
    monkeypatch.setattr(w, "later", lambda _ms, fn: setattr(w, "due", fn))
    w.game.me.roll()
    yield w
    if w.win.winfo_exists():
        w.close()


def test_the_friends_turn_is_shown_and_then_written_down(dice):
    dice.fill("chance")
    cat = dice.game.cpu_log[-1][0]
    looks, throws = 0, len(dice.show)
    while dice.show:
        assert cat not in dice._their_sheet().filled
        looks += 1
        dice.due()
    assert looks == (dicepoker_ui._CPU_FRAMES + 1) * throws and cat in dice._their_sheet().filled


def test_watching_the_show_does_not_change_later_dice(dice):
    state = dice.rng.getstate()
    dice.fill("chance")
    while dice.show:
        dice.due()
    dice.roll()
    while dice.rolling:
        dice.due()
    assert dice.rng.getstate() == state


@pytest.mark.parametrize("how", ["click", "space", "new"])
def test_the_show_can_be_skipped(dice, how):
    dice.fill("chance")
    assert dice.show
    {"click": lambda: dice.click_at(5, 5), "space": dice.roll_once, "new": dice.new_game}[how]()
    assert not dice.show and dice.game.me.rolls == (1 if how == "space" else 0)


def test_closing_during_the_last_show_still_counts_the_game(dice, monkeypatch):
    got = []
    monkeypatch.setattr(dice, "record", got.append)
    for who, left in ((dice.game.me, 1), (dice.game.cpu, 1)):
        for cat in dicepoker.CATS[:-left]:
            who.sheet.filled[cat] = 0
    dice.fill("chance")
    assert dice.show and dice.game.over and not got
    dice.close()
    assert len(got) == 1


# ── 數獨 ──

def test_choosing_a_cell_looks_like_a_full_redraw(tk_root, tmp_path):
    w = sudoku_ui.SudokuWindow(tk_root, records_path=str(tmp_path / "r.json"), store_path=str(tmp_path / "s.json"), rng=random.Random(2), today=lambda: date(2027, 3, 10))
    try:
        w.win.withdraw()
        w.fill_notes()

        def look():
            cv = w.cv
            return [(cv.type(i), cv.coords(i), cv.itemcget(i, "fill") if cv.type(i) != "image" else "", cv.itemcget(i, "font") if cv.type(i) == "text" else "") for i in cv.find_all()]
        for i in (0, 17, 40, 80, next(n for n, v in enumerate(w.game.grid) if v)):
            w.select(i)
            quick = look()
            w.render()
            assert quick == look()
        w.hint()
        w.select(3)
        quick = look()
        w.render()
        assert quick == look()
    finally:
        w.close()


def test_folded_text_is_remembered_per_size(tk_root, monkeypatch):
    import tkinter as tk
    asked = []
    monkeypatch.setattr(game_table, "_wrapped", {})
    monkeypatch.setattr(game_table, "_fold", lambda _w, text, size, room: asked.append((text, size, room)) or text)
    cv = tk.Canvas(tk_root)
    win = SimpleNamespace(cv=cv, s=1.0, fs=lambda size: round(size * win.s))
    for scale in (1.0, 1.0, 2.0, 1.0):
        win.s = scale
        game_table.wrap(win, "一句話", 11, 200)
    cv.destroy()
    assert len(asked) == 2
