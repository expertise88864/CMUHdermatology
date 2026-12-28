"""剛開始養的人看得懂、養久了不重複，還有長時間亂按找到的問題（2026-12-28）。"""
from __future__ import annotations

import json
import random
import tkinter as tk
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from cmuh_common import leisure_tab
from cmuh_common.desk_pet import card, catalog, lines, model, nature
from cmuh_common.desk_pet import window as W
from cmuh_common.floating_clinic import RoomStatus

DAY = date(2027, 3, 10)                     # 平日、不是節日


def at(hour, minute=0, day=DAY):
    return datetime(day.year, day.month, day.day, hour, minute)


def room(slot, number="101", **more):
    return RoomStatus(**{"room": number, "slot": slot, "doctor": "王醫師", "fetched": True, "light": "5", **more})


@pytest.fixture
def started(tk_root, tmp_path, monkeypatch):
    """開一個控制器；`ctl.box.rooms`、`ctl.box.now` 可以改。"""
    said, made = [], []
    say = W.PetView.say
    monkeypatch.setattr(W.PetView, "say", lambda self, text, secs=2.4: (said.append(text), say(self, text, secs)))
    monkeypatch.setattr(W, "window_top_below", lambda *_a: None)
    monkeypatch.setattr(W, "free_edges", lambda _wa: (True, True))
    monkeypatch.setattr(W, "work_area", lambda: (0, 0, 1920, 1040))

    def start(stage=4, now=None, rooms=(), pets=1, meals=30):
        box = SimpleNamespace(rooms=list(rooms), now=now or at(9))
        ctl = W.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: list(box.rooms),
                                  now=lambda: box.now, rng=random.Random(5))
        ctl.box, ctl.said = box, said
        ctl.idle_seconds = lambda: 0.0
        ctl.state.stats["meals_total"] = meals
        while len(ctl.state.pets) < pets:
            ctl.state.pets.append(model.Pet(id=20 + len(ctl.state.pets), name="豆豆", nature="shy"))
        for pet in ctl.state.pets:
            pet.stage = stage
        ctl.set_enabled(True)
        made.append(ctl)
        return ctl
    yield start
    for ctl in made:
        ctl.shutdown()


def first(ctl):
    return next(iter(ctl.views.values()))


class Event:
    def __init__(self, x, y):
        self.x_root, self.y_root, self.x, self.y = x, y, 10, 10


# ── 長時間亂按找到的 ──────────────────────────────────────────────────

@pytest.mark.parametrize("moves", [1, 0])
def test_a_drag_whose_release_never_came_ends_by_itself(started, monkeypatch, moves):
    """拖到一半熱鍵把視窗藏起來，放開滑鼠的消息就收不到：以前會一直黏著、選單和看診都救不回來。"""
    ctl = started()
    v, down = first(ctl), [True]
    monkeypatch.setattr(W, "button_down", lambda: down[0])
    v._press(Event(v.x, v.y - 20))
    v._motion(Event(v.x + 60, v.y - 200))
    for _ in range(60):
        v.step(.05, 0.0)
    assert v.state == "drag"                                    # 還按著：拎多久都可以
    down[0] = False
    if not moves:                                               # 後來又點了一下：只剩狀態留著
        v.drag = None
    for _ in range(80):
        v.step(.05, 0.0)
    assert v.state != "drag" and v.drag is None and v.y == ctl.floor_y()


@pytest.mark.parametrize("rooms, state", [((), "sleep"), ((room("早上"),), "curl")])
def test_nobody_rests_in_mid_air(started, rooms, state):
    ctl = started(rooms=rooms)
    v = first(ctl)
    v.x, v.y, v.state = -50.0, 200.0, state
    for _ in range(100):
        v.step(.05, 0.0)
    assert v.y == ctl.floor_y() and v.x >= ctl.bounds(v)[0]


def test_pets_come_back_when_the_screen_changes(started, monkeypatch):
    ctl = started(pets=2, rooms=[room("早上")])
    a, b = ctl.views.values()
    for v, state in ((a, "curl"), (b, "idle")):
        v.x, v.state = 1850.0, state
    monkeypatch.setattr(W, "work_area", lambda: (0, 0, 1280, 700))
    ctl._timers["wa"] = 0.0
    ctl._tick()
    for v in (a, b):
        assert v.y == 700 and v.x + v.extent()[0] <= 1280
    assert a.state == "curl"                                    # 看診中只搬位置，不吵醒


def test_no_fortune_while_the_session_before_still_runs(started):
    ctl = started(now=at(12, 30), rooms=[room("早上", waiting=4)])
    ctl.close_fortune()
    ctl.box.now, before = at(13, 1), len(ctl.said)
    ctl._poll_status()
    assert ctl.quiet and ctl.card is None and len(ctl.said) == before
    ctl.box.rooms = [room("早上", closed=True)]
    ctl.box.now = at(13, 20)
    ctl._poll_status()
    assert not ctl.quiet and ctl.card is not None               # 看完才抽


def test_damaged_fields_do_not_lose_the_pet():
    state = model.new_state(DAY, random.Random(1))
    state.pets[0].name, state.pets[0].stage = "小麻糬", 3
    good = json.loads(json.dumps(state.to_dict()))
    for junk in (5, 1.5, True, [[1]], [{}], {"a": 1}, float("inf"), "壞", None):
        for path in (("meals", "seen"), ("meals", "fed"), ("unlocked", "items"), ("unlocked", "foods"), ("unlocked", "stages"),
                     ("unlocked", "varieties"), ("unlocked", "furniture"), ("unlocked", "walls"), ("family",), ("next_id",), ("stats", "streak")):
            data = json.loads(json.dumps(good))
            spot = data
            for key in path[:-1]:
                spot = spot[key]
            spot[path[-1]] = junk
            pet = model.state_from_dict(data, DAY, random.Random(1)).pets[0]
            assert (pet.name, pet.stage) == ("小麻糬", 3), (path, junk)


# ── 剛開始養 ──────────────────────────────────────────────────────────

def test_an_egg_says_how_it_hatches(started):
    ctl = started(stage=0, meals=0, rooms=[room("早上", fetched=False, light="")])
    assert ctl.said[:2] == ["醫師好！我還是一顆蛋", "開診後按右鍵餵我，再 2 餐就孵出來"]
    ctl.box.rooms = [room("早上", waiting=22)]
    ctl._poll_status()
    assert first(ctl)._sign == "右鍵餵我"                        # 看診中不說話，立牌子
    ctl.feed()
    assert first(ctl)._sign == ""
    ctl._poll_status()
    assert first(ctl)._sign == ""                               # 這一餐吃過了


def test_greetings_stop_teaching_after_a_while(started):
    assert started(meals=3, rooms=[room("早上", fetched=False, light="")]).said[0] == "醫師好！右鍵看看我"
    ctl = started(meals=40, now=at(20))
    hello = {line.format(owner="醫師") for line in lines.HELLO}
    assert any(text in hello for text in ctl.said)


def test_the_card_tells_what_the_egg_needs():
    state = model.new_state(DAY, random.Random(1))
    state.enabled = True
    assert card.words(state, state.pets[0], at(9)).mood == "還是一顆蛋，再吃 2 餐就孵出來。早診開診後才能餵。"
    state.no_rooms = True
    assert card.words(state, state.pets[0], at(20)).mood == "還是一顆蛋，再吃 2 餐就孵出來。平日 08:00～17:30 能餵。"
    state.no_rooms = False
    state.meals = {"date": DAY.isoformat(), "seen": [1], "fed": [], "done": [], "snack": []}
    assert card.words(state, state.pets[0], at(9)).mood.endswith("現在可以餵。")


# ── 沒填診間的電腦 ────────────────────────────────────────────────────

def test_a_computer_without_rooms_feeds_in_working_hours(started):
    ctl = started(stage=0, meals=0)
    assert ctl.state.no_rooms and ctl.said[1] == "按右鍵餵我，再 2 餐就孵出來"
    for now, text in ((at(7, 59), "餵食（平日 08:00～17:30 能餵）"), (at(17, 30), "餵食（平日 08:00～17:30 能餵）"),
                      (at(10, day=date(2027, 3, 13)), "餵食（平日 08:00～17:30 能餵）"),       # 週六
                      (at(8), "餵食（早上的餐）"), (at(17, 29), "餵食（下午的餐）")):
        model.tick_meals(ctl.state, now, set())
        assert model.feed_status(ctl.state, now) == ("的餐" in text, text)
        assert model.snack_status(ctl.state, now)[0] != ("的餐" in text)                       # 有正餐就不擺點心
    ctl.feed()
    assert ctl.state.pets[0].growth == 1 and model.feed_status(ctl.state, at(9)) == (False, "餵食（早上這一餐吃過了）")
    ctl.box.now = at(14)
    ctl._poll_status()
    ctl.feed()
    assert ctl.state.pets[0].stage == 1                         # 一天兩餐就孵出來


def test_a_computer_without_rooms_never_goes_hungry(started):
    ctl = started()
    for day in range(10, 20):
        for hour in (9, 14, 20):
            ctl.box.now = at(hour, day=date(2027, 3, day))
            ctl._poll_status()
    assert not first(ctl).pet.hungry


def test_a_computer_with_rooms_still_waits_for_the_clinic(started):
    ctl = started(rooms=[room("早上", fetched=False, light="")])
    assert not model.feed_status(ctl.state, at(9))[0]

    def fails():
        raise OSError
    ctl.status_provider = fails                                 # 一時查不到，不會變成「沒填診間」
    ctl._poll_status()
    assert not ctl.state.no_rooms and not model.feed_status(ctl.state, at(9))[0]


# ── 養久了 ────────────────────────────────────────────────────────────

def test_the_holiday_is_announced_once(started):
    from cmuh_common.desk_pet.festivals import holiday_info
    day = next(date(2027, 12, n) for n in range(15, 25) if holiday_info(date(2027, 12, n)) == ("xmas", False))
    ctl = started(pets=2, now=at(9, day=day))
    assert sum("快到了" in text for text in ctl.said) == 1      # 不是每一隻都說
    ctl._greeted = ""
    ctl._poll_status()
    assert sum("快到了" in text for text in ctl.said) == 1      # 重開也不再說


def test_peeking_is_an_occasional_thing(started, monkeypatch):
    ctl = started()
    v, clock = first(ctl), [1000.0]
    monkeypatch.setattr(ctl, "mono", lambda: clock[0])
    ctl._edges, ctl.user_away, ctl.quiet = (True, False), True, False
    v.x, v.state, v.dir = ctl.bounds(v)[0] + 2, "peek_go", -1
    for _ in range(200):
        v.step(.1, 0.0)
        if v.state == "peek":
            break
    assert v.state == "peek"
    v.state, v.peek = "idle", None
    assert ctl.peek_side(v) == 0
    clock[0] += W.PEEK_EVERY + 1
    assert ctl.peek_side(v) == -1


def test_coming_back_after_hours_counts_hours(started):
    ctl = started()
    ctl._track_away(9 * 3600.0)
    ctl._track_away(0.0)
    assert "歡迎回來～離開了 9 小時" in ctl.said


def test_what_makes_it_glad_changes_every_day():
    assert set(lines.GLAD) == set(nature.BY_ID)
    for kind in nature.NATURES:
        week = [kind.glad_on(date(2027, 3, n)) for n in range(8, 13)]
        assert len(set(week)) == 5 and kind.glad in lines.GLAD[kind.id]


def test_long_lines_are_folded_instead_of_cut_off(started):
    ctl = started(pets=1)
    v = first(ctl)
    assert W.two_lines("我們一起 30 天了。第一天你還不知道我會溜出去。") == "我們一起 30 天了。\n第一天你還不知道我會溜出去。"
    assert W.two_lines("以前我覺得世界是一個毛囊") == "以前我覺得世\n界是一個毛囊"
    for text in ("我們一起 30 天了。第一天你還不知道我會溜出去。", "11 月 26 日撿到的「小小的亮石頭」，我還留著", "以前我覺得世界是一個毛囊，現在多了一張桌子"):
        v._draw_bubble(text)
        left, top, right, _bottom = v.cv.bbox(*v.bubble_items)
        assert left >= -2 and right <= v.w + 2 and top >= -2, text


def test_the_new_lines_are_short_enough(started):
    from tkinter import font
    v = first(started())
    face = font.Font(root=v.cv, font=v.cv.itemcget(v.cv.create_text(0, 0, text="字", font=(W.FONT, W.plain_points(v.cv, 10))), "font"))
    every = [*lines.CUDDLE, *lines.CAUGHT, *lines.PEEK, *lines.SMELL, *lines.CHASE, *lines.GOT, *lines.FOUND, *(t.format(owner="醫師") for t in (*lines.HELLO, *lines.OFFWORK)), *lines.HUNGRY, *(t for pair in lines.MEET for t in pair)]
    assert not [text for text in every if face.measure(text) > v.w - 18]
    assert catalog.STAGES[0].need == 2


# ── 休閒頁：先畫看得到的 ──────────────────────────────────────────────

def test_the_page_shows_the_top_before_building_the_games(tk_root, tmp_path, monkeypatch):
    from cmuh_common import paths
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    top = tk.Toplevel(tk_root)
    top.geometry("1300x1000+0+0")
    page = leisure_tab.build_leisure_tab(top)
    assert not page._tiles and page._resume.winfo_children() and page._daily.winfo_children()       # 上半頁已經填好
    page._add_games()
    assert set(page._tiles) == {game_id for _title, group in leisure_tab.GROUPS for game_id in group}
    assert all(tile._note.cget("text") for tile in page._tiles.values())
    page._toggle_more()
    assert set(leisure_tab.MORE) < set(page._tiles) and all(page._tiles[game_id]._photo for game_id in leisure_tab.MORE)
    page._toggle_more()
    page._toggle_more()
    assert len(page._more_grid.winfo_children()) == len(leisure_tab.MORE)                           # 收起來再打開不會多一份
    top.destroy()
