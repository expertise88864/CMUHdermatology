"""小蟎的性格、毛囊小窩、點圖試穿的衣櫃、每個遊戲都有反應（使用者 2026-12-24）。"""
import json
import random
import tkinter as tk
from datetime import date, datetime

import pytest

from cmuh_common import fun_events, game_records
from cmuh_common.desk_pet import card, catalog, furniture, life, lines, living, model, nature, nest, rooms, shelf, sprites
from cmuh_common.desk_pet.window import DeskPetController

DAY = date(2026, 11, 4)                         # 不是節日期間


def pet(stage=catalog.ADULT, **more):
    return model.Pet(**{"id": 1, "name": "小抹", "stage": stage, "laid_on": "2026-10-01", "nature": "shy", **more})


def state(*pets, **stats):
    st = model.PetState(pets=list(pets) or [pet()], met_on="2026-11-01")
    st.stats.update(stats)
    return st


@pytest.fixture
def ctl(tk_root, tmp_path):
    made = DeskPetController(tk_root, state_path=str(tmp_path / "desk_pet_state.json"), status_provider=lambda: [],
                             now=lambda: datetime(2026, 11, 4, 9, 30), rng=random.Random(2))
    made.state = state()
    yield made
    made.shutdown()


# ── 性格 ──

def test_every_pet_has_a_lasting_nature():
    seen = {model.Pet(id=n, name="x", laid_on="2026-10-01").nature for n in range(60)}
    assert seen == set(nature.BY_ID)                                    # 六種都會出現
    old = {"pets": [{"id": 3, "name": "舊的", "stage": 4, "laid_on": "2026-08-01"}]}          # 以前沒有性格的存檔
    first = model.state_from_dict(old, DAY, random.Random(1))
    again = model.state_from_dict(json.loads(json.dumps(first.to_dict())), DAY, random.Random(9))
    assert first.pets[0].nature == again.pets[0].nature == nature.pick(3, "2026-08-01")
    assert first.met_on == "2026-08-01" == again.met_on
    assert {n.likes for n in nature.NATURES} == set(model.BOND_GAIN)
    assert all(line.format(owner="醫師") for n in nature.NATURES for line in (n.glad, *n.lines))


def test_the_favourite_thing_adds_one_and_is_said_once_a_day():
    st = state(pet(nature="cuddly"))
    events = [e.kind for _ in range(3) for e in model.record_pat(st, st.pets[0], DAY)]
    assert st.pets[0].bond == 6 and events.count("liked") == 1
    for _ in range(20):
        model.record_pat(st, st.pets[0], DAY)
    assert st.pets[0].bond == 2 * model.BOND_DAILY_CAP["pat"]            # 每天的上限不變
    egg = state(pet(stage=0, nature="cuddly"))
    model.record_pat(egg, egg.pets[0], DAY)
    assert egg.pets[0].bond == 1


def test_small_talk_includes_the_natures_own_lines():
    lines = nature.BY_ID["sleepy"].lines
    st, rng = state(pet(nature="sleepy")), random.Random(1)
    said = {life.chat_line(st, st.pets[0], datetime(2026, 11, 4, 15), rng) for _ in range(200)}
    assert set(lines) <= said


# ── 家具與目標 ──

def test_furniture_pictures_and_rules():
    assert set(furniture._DRAW) == set(furniture.BY_ID)
    for thing in furniture.THINGS:
        image = furniture.picture(thing.id)
        assert image.size == (thing.size[0] + 2, thing.size[1] + 2)
        left, top, right, bottom = image.getbbox()
        assert (left, top, right, bottom) == (0, 0, *image.size), thing.id         # 圖剛好填滿寫的大小
    assert {furniture.room(w.id).size for w in furniture.WALLS} == {(furniture.ROOM_W, furniture.ROOM_H)}


def test_things_are_earned_by_living_and_playing_together():
    st = state(meals_total=20, pats_total=99)
    st.unlocked["items"].append("lamp")
    assert "lamp" in {t.id for _k, t in nest.earned(st, DAY)} and "clock" not in {t.id for _k, t in nest.earned(st, DAY)}
    st.wins = {"gomoku": 2, "checkers": 1, "slots": 500, "romance": 9, "sudoku": 4}
    ids = {t.id for _k, t in nest.earned(st, DAY)}
    assert {"board", "slot", "mailbox"} <= ids and not {"trophy", "shelf"} & ids          # 拉霸和戀愛結局不算贏 50 局
    assert "小窩新增：棋桌" in [e.text for e in model.check_unlocks(st, DAY)]
    assert not model.check_unlocks(st, DAY)                                               # 只通知一次
    st.wins = {}
    assert "board" in {t.id for _k, t in nest.earned(st, DAY)}                           # 拿到就不會收回
    kind, thing, have = nest.goals(st, DAY)[0]
    assert (kind, thing.id, have) == ("furniture", "clock", 99)
    assert not {"tree", "lantern", "snow"} & {t.id for _k, t, _n in nest.goals(st, DAY)}    # 節日限定的不列為目標
    assert "tree" in {t.id for _k, t in nest.earned(st, date(2026, 12, 24))}
    assert furniture.days(st, DAY) == 4 and furniture.days(state(), date(2020, 1, 1)) == 1
    assert "時鐘" in card.next_goal(st, datetime(2026, 11, 4)) and "99/100" in card.next_goal(st, datetime(2026, 11, 4))


def test_all_collected_has_no_goal(monkeypatch):
    st = state()
    st.unlocked.update(furniture=list(furniture.BY_ID), walls=list(furniture.WALL_BY_ID))
    assert nest.goals(st, DAY) == [] and "都收集到了" in card.next_goal(st, datetime(2026, 11, 4))


def test_placing_moving_and_saving():
    st = state()
    st.unlocked["furniture"] += ["window", "lamp", "tree"]
    assert nest.put(st, "window") and nest.put(st, "lamp") and not nest.put(st, "lamp") and not nest.put(st, "tank")
    for name in ("window", "lamp"):
        for x, y in ((-50, -50), (999, 999), (80, 30)):
            got = nest.move(st, name, x, y)
            thing = furniture.BY_ID[name]
            assert got is not None and thing.size[0] / 2 <= got[0] <= furniture.ROOM_W - thing.size[0] / 2
            assert (got[1] < furniture.FLOOR and got[1] > thing.size[1]) if thing.wall else furniture.FLOOR < got[1] < furniture.ROOM_H
    assert nest.move(st, "tank", 1, 1) is None and not nest.set_wall(st, "sea") and nest.take_away(st, "bed") and not nest.take_away(st, "bed")
    again = model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(1))
    assert again.nest == st.nest


@pytest.mark.parametrize("raw", [None, 5, {"items": 3}, {"wall": ["x"], "items": [["bed"], ["bed", "1", 2], ["bed", True, 2], [["a"], 1, 2], ["tank", 3, 50],
                                                                                     ["gone", 1, 1], ["bed", 30, 999], ["bed", 60, 50]]}])
def test_broken_rooms_are_repaired(raw):
    st = model.state_from_dict({"pets": [{"id": 1, "stage": 4}], "nest": raw, "unlocked": {"furniture": ["bed", 7, "gone"], "walls": 0}}, DAY, random.Random(1))
    assert st.nest["wall"] == "skin" and {row[0] for row in st.nest["items"]} <= {"bed", "rug", "cushion"}
    assert all(furniture.FLOOR < row[2] < furniture.ROOM_H for row in st.nest["items"])


def test_room_picture_has_every_pet():
    looks = [(sprites.Look(stage=4), False), (sprites.Look(stage=0), True)]
    image, spans = nest.picture(nest.fresh(), looks, 2, 0)
    assert image.size == (furniture.ROOM_W * 2, furniture.ROOM_H * 2) and len(spans) == 2 and spans[0][1] < spans[1][0]


# ── 每個遊戲 ──

def test_every_finished_game_is_announced(tmp_path):
    heard = []
    listen = lambda kind, info: heard.append((kind, info["result"], info.get("streak")))  # noqa: E731
    fun_events.subscribe(listen)
    try:
        path = str(tmp_path / "game_records.json")
        for game, result in (("bigtwo", "win"), ("bigtwo", "win"), ("xiangqi", "loss"), ("bridge", "draw"), ("hideseek", "win"), ("slots", "win")):
            assert game_records.record(path, game, result)
    finally:
        fun_events.unsubscribe(listen)
    assert heard == [("bigtwo", "win", 1), ("bigtwo", "win", 2), ("xiangqi", "loss", 0), ("bridge", "draw", 0)]


def test_wins_are_read_from_every_record_file(tmp_path):
    for name, data in (("game_records.json", {"bigtwo": {"win": 3}, "hideseek": {"win": 9}, "slots": "壞"}), ("minesweeper_stats.json", {"won": 4}),
                       ("gomoku_stats.json", {"vs": {"easy|free": {"win": 1}, "hard|free": {"win": 2}, "x": 3}}), ("romance_save.json", {"endings": ["a", "a", "b"]})):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    got = game_records.wins(lambda name: str(tmp_path / name))
    assert (got["bigtwo"], got["minesweeper"], got["gomoku"], got["romance"], got["slots"]) == (3, 4, 3, 2, 0) and "hideseek" not in got
    assert not any(game_records.wins(lambda name: str(tmp_path / "none" / name)).values())


def test_the_pet_cheers_and_comforts(ctl, tmp_path):
    ctl.set_enabled(True)
    view = next(iter(ctl.views.values()))

    def said():
        words = [text for text, _secs in view.bubbles]
        view.bubbles.clear()
        view.bubble_t = 0
        return " ".join(words)

    said()
    (tmp_path / "game_records.json").write_text(json.dumps({"deduction": {"win": 1}}), encoding="utf-8")
    fun_events.emit("deduction", result="win", counted=True, streak=1)
    words = said()
    assert any(line.format(owner="醫師") in words for line in lines.CHEERS["deduction"]) and "放大鏡" in words and ctl.state.stats["games_won"] == 1
    fun_events.emit("bigtwo", result="loss", counted=True, streak=0)
    assert said() and ctl.state.stats["games_won"] == 1
    fun_events.emit("bigtwo", result="draw", counted=True, streak=0)
    assert not said()


# ── 視窗 ──

def click(canvas, x, y, button=1):
    canvas.event_generate(f"<Button-{button}>", x=x, y=y)
    canvas.event_generate(f"<ButtonRelease-{button}>", x=x, y=y)


def test_nest_window_decorate_drag_and_pat(ctl, tk_root):
    ctl.state.family.append(pet(id=5, name="休息中"))
    window = rooms.NestWindow(ctl)
    window.win.update()
    window.pick("bed")
    assert not nest.placed(ctl.state.nest, "bed")
    window.pick("bed")
    x, y = next(row[1:] for row in ctl.state.nest["items"] if row[0] == "bed")
    k = window.k
    for one in window.residents:                              # 小蟎先讓開
        one.x = 150
        one.wait = 99
    window.draw()
    window.room.event_generate("<Button-1>", x=x * k, y=(y - 5) * k)
    window.room.event_generate("<B1-Motion>", x=(x + 20) * k, y=(y - 1) * k)
    window.room.event_generate("<ButtonRelease-1>", x=(x + 20) * k, y=(y - 1) * k)
    assert next(row[1:] for row in ctl.state.nest["items"] if row[0] == "bed") == [x + 20, y + 4]
    window.room.event_generate("<Button-3>", x=(x + 20) * k, y=y * k)
    assert not nest.placed(ctl.state.nest, "bed")
    window.pat(window.residents[0])
    assert ctl.state.pets[0].bond == 1 and window.room.find_withtag("bubble")
    window.pat(window.residents[1])                            # 休息中的不會被吵醒
    assert ctl.state.family[0].bond == 0
    window.residents[0].wait, window.residents[0].goal = 0, 20
    before = window.residents[0].x
    for _ in range(5):
        window.win.after_cancel(window._timer)
        window._tick()
    assert window.residents[0].x < before and window.residents[0].left
    window.tabs.value.set("walls")
    window._shelf(top=True)
    window.pick("sea")
    assert ctl.state.nest["wall"] == "skin"                    # 還沒拿到的換不了
    window.win.destroy()
    assert json.loads(open(ctl.state_path, encoding="utf-8").read())["nest"] == ctl.state.nest


def test_wardrobe_click_to_wear_and_take_off(ctl):
    ctl.state.unlocked["items"] += ["coat", "crown"]
    ctl.state.pets.append(pet(id=2, name="蛋", stage=0))
    window = rooms.WardrobeDialog(ctl, 1)
    window.win.update()
    window.slots.value.set("cloth")
    window.show()
    names = [e.id for e in window.shelf._entries]
    assert names[:2] == ["", "coat"] and window.shelf._entries[2].locked
    x0, y0, x1, y1 = window.shelf._box(1)
    click(window.shelf._canvas, (x0 + x1) // 2, (y0 + y1) // 2)
    assert ctl.state.pets[0].outfit["cloth"] == "coat" and window.shelf._entries[1].on
    x0, y0, x1, y1 = window.shelf._box(2)
    click(window.shelf._canvas, (x0 + x1) // 2, (y0 + y1) // 2)              # 還沒解鎖
    assert ctl.state.pets[0].outfit["cloth"] == "coat"
    window.wear("coat")
    assert ctl.state.pets[0].outfit["cloth"] == ""
    window.whose.value.set("2")
    window._other()
    assert not window.shelf._entries and "只能戴帽子" in window.about.cget("text")
    window.slots.value.set("hat")
    window.show()
    window.wear("crown")
    assert ctl.state.pets[1].outfit["hat"] == "crown"


def test_dex_pages_and_family_without_the_desktop_pet(ctl):
    ctl.state.family.append(pet(id=5, name="休息中"))
    window = rooms.DexDialog(ctl)
    window.win.update()
    for kind in window.tabs.buttons:
        window.tabs.value.set(kind)
        window.show()
        window.win.update()
        assert kind == "family" or window.shelf._entries
    window._bring(5)
    assert [p.id for p in ctl.state.pets] == [1, 5] and not ctl.views      # 沒開桌面寵物時不會跑到桌面上
    window._send(1)
    assert [p.id for p in ctl.state.pets] == [5]


def test_dex_shows_how_to_get_what_is_missing(ctl):
    """還沒收集到的也能點：看得到怎麼得到，看不到名字和冷知識；穿在誰身上寫得出來。"""
    ctl.state.unlocked["varieties"] = ["cream"]
    ctl.state.unlocked["items"] += ["crown"]
    ctl.state.pets[0].outfit["hat"] = "crown"
    window = rooms.DexDialog(ctl)
    window.win.update()
    assert window.name.cget("text") == "原味蟎" and window.fact.cget("text")
    assert window.tabs.buttons["varieties"].cget("text") == f"品種 1/{len(rooms.catalog.VARIETIES)}"
    x0, y0, x1, y1 = window.shelf._box(1)
    click(window.shelf._canvas, (x0 + x1) // 2, (y0 + y1) // 2)
    assert window.chosen["varieties"] == "brevis" and window.name.cget("text") == "？？？"
    assert "1/5" in window.how.cget("text") and not window.fact.cget("text")
    window.tabs.value.set("items")
    window.show()
    window.pick("crown")
    assert ctl.state.pets[0].name in window.who.cget("text")
    window.tabs.value.set("varieties")
    window.show()
    assert window.chosen["varieties"] == "brevis"                          # 換頁回來還在原來那一格
    window.win.destroy()


def test_missing_things_do_not_look_alike():
    from cmuh_common.desk_pet import catalog, showcase
    eggs = {showcase.egg(v.id).tobytes() for v in catalog.VARIETIES}
    assert len(eggs) == len(catalog.VARIETIES)
    for slot in catalog.SLOT_NAMES:
        items = [i for i in catalog.ALL_ITEMS if i.slot == slot]
        assert len({showcase.only(rooms._wearing({slot: i.id}), slot).tobytes() for i in items}) == len(items), slot


def test_wardrobe_tries_on_without_wearing(ctl):
    window = rooms.WardrobeDialog(ctl, 1)
    window.win.update()
    before = dict(ctl.state.pets[0].outfit)
    window.shelf._hover(3)                                                  # 還沒拿到的也能試
    shown = window.shelf._entries[3]
    assert shown.locked and window.mirror._subject.hat == shown.id and shown.title in window.about.cget("text")
    assert ctl.state.pets[0].outfit == before
    window.shelf._hover(-1)
    assert window.mirror._subject.hat == before["hat"] and "最喜歡" in window.about.cget("text")
    window.win.destroy()


def test_showcase_blinks_and_stops_with_the_window(tk_root):
    from cmuh_common.desk_pet import showcase, sprites
    top = tk.Toplevel(tk_root)
    stage = showcase.Showcase(top, 2, "skin")
    stage.pack()
    top.update()
    stage.show(sprites.Look(4))
    top.update()
    first = stage.cget("image")
    seen = set()
    for _ in range(showcase._BLINK * 2):
        stage.after_cancel(stage._timer)
        stage._tick()
        seen.add(stage.cget("image"))
    assert len(seen) == 2 and first in seen
    timer = stage._timer
    top.destroy()
    assert timer not in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))


def test_shelf_fits_any_width(tk_root):
    from cmuh_common import ui_theme
    top = tk.Toplevel(tk_root)
    picked = []
    rack = shelf.Shelf(top, ui_theme.Fonts(top), picked.append)
    rack.pack(fill="both", expand=True)
    rack.fill([shelf.Entry(str(n), "名稱", "說明", furniture.picture("bed"), locked=n == 3, done=.5) for n in range(9)])
    for width in (320, 900):
        top.geometry(f"{width}x400")
        top.update()
        boxes = [rack._box(n) for n in range(9)]
        assert max(b[2] for b in boxes) <= rack._canvas.winfo_width() and len({b[:2] for b in boxes}) == 9
    click(rack._canvas, 5, 5)
    assert picked == ["0"]
    top.destroy()


# ── 小蟎會用家具（使用者 2026-12-25）──────────────────────────────────

def test_every_use_belongs_to_a_real_thing_and_stays_in_the_room():
    for name, use in living.USES.items():
        thing = furniture.BY_ID[name]
        assert use.mark in ("", *living.FLOATS) and use.line
        for x in (thing.size[0] // 2 + 1, furniture.ROOM_W // 2, furniture.ROOM_W - thing.size[0] // 2 - 1):
            for body in (17, 30):
                at, feet, _left = living.spot(name, x, 24 if thing.wall else 54, body, 80)
                assert furniture.FLOOR < feet < furniture.ROOM_H, name
                assert use.way != living.BY or thing.wall or body // 2 <= at <= furniture.ROOM_W - body // 2, name
    assert {name for names in living._LOVES.values() for name in names} <= set(living.USES)
    assert set(living._LOVES) == set(nature.BY_ID)


def test_nobody_takes_a_thing_that_is_in_use():
    items, rng = [["bed", 24, 53], ["tank", 60, 53], ["lamp", 90, 53]], random.Random(1)
    assert {living.choose(items, {"bed"}, "sleepy", furniture.NIGHT, rng) for _ in range(60)} == {"", "tank"}
    assert living.choose(items, {"bed", "tank"}, "shy", furniture.DAY, rng) == ""
    night = [living.choose(items, set(), "sleepy", furniture.NIGHT, rng) for _ in range(200)]
    assert night.count("bed") > 3 * night.count("tank")


@pytest.mark.parametrize("name", ["bed", "balls", "tent"])
def test_pets_of_every_size_fit_inside(name):
    for stage in range(1, 5):
        for light in (furniture.DAY, furniture.NIGHT):
            image = living.inside(name, sprites.Look(stage, "cream", living.USES[name].mood), light, 1)
            empty = furniture.lit_picture(name, light)
            assert image.height == empty.height + 16 and image.width >= empty.width
            assert image.tobytes() != living.inside(name, sprites.Look(stage, "cream", "wow"), light, 1).tobytes()        # 看得到臉


def test_living_things_move_and_the_clock_tells_the_time():
    for name, count in furniture.BEATS.items():
        size = furniture.picture(name).size
        frames = {furniture.picture(name, beat).tobytes() for beat in range(count)}
        assert len(frames) > 1 and {furniture.picture(name, beat).size for beat in range(count)} == {size}, name
    assert furniture.beat_of("clock", 0, 15, 0) == furniture.beat_of("clock", 99, 3, 4) == 36
    assert furniture.picture("clock", 36).tobytes() == furniture.picture("clock").tobytes() != furniture.picture("clock", 72).tobytes()
    assert furniture.beat_of("bed", 5, 3, 0) == -1


def test_a_thing_taken_away_in_another_window_does_not_stop_the_pet(ctl, monkeypatch):
    monkeypatch.setattr(living, "choose", lambda *_a, **_k: "bed")
    window, other = rooms.NestWindow(ctl), rooms.NestWindow(ctl)
    for each in (window, other):
        each.win.after_cancel(each._timer)
    one = window.residents[0]
    one.x, one.wait = 60, 1
    window._tick()
    window.win.after_cancel(window._timer)
    assert one.use == "bed" and not one.there
    other.pick("bed")
    monkeypatch.setattr(living, "choose", lambda *_a, **_k: "")
    for _ in range(120):
        window._tick()
        window.win.after_cancel(window._timer)
    assert one.use == "" and not one.there
    window.win.destroy()
    other.win.destroy()


def test_a_pet_walks_to_its_thing_uses_it_and_leaves_when_it_is_taken_away(ctl, monkeypatch):
    monkeypatch.setattr(living, "choose", lambda *_a, **_k: "bed")
    window = rooms.NestWindow(ctl)
    window.win.after_cancel(window._timer)
    one = window.residents[0]
    one.x, one.wait = 60, 1

    def tick(times):
        for _ in range(times):
            window._tick()
            window.win.after_cancel(window._timer)

    tick(120)
    x, y = next(row[1:] for row in ctl.state.nest["items"] if row[0] == "bed")
    assert one.there and (one.x, one.feet) == (x, y) and one.left
    order = window.room.find_all()
    assert order.index(window.room.find_withtag("pet:0")[0]) > order.index(window.room.find_withtag("thing:bed")[0])
    tick(16)
    assert window._marks                                            # 頭上有 Z
    window.pick("bed")
    assert not one.there and one.use == ""
    monkeypatch.setattr(living, "choose", lambda *_a, **_k: "")
    tick(60)
    assert one.feet == one.base and not window._marks
    assert ctl.state.pets[0].bond == 0                              # 只是看起來的樣子，不影響親密度
    window.win.destroy()
