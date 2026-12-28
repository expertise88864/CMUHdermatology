"""小蟎的細節：表情、耳朵尾巴、動作中間格、六種性格、季節明信片和一年裡會變的地方（使用者 2026-12-28）。"""
from __future__ import annotations

import copy
import itertools
import json
import random
import types
from datetime import date, datetime, timedelta

import pytest

from cmuh_common.desk_pet import acts, catalog, faces, habits, limbs, model, moves, nature, poses, seasons, sprites, traits, trip_art, trip_book, trip_seasons, trip_view, trips
from cmuh_common.desk_pet import furniture, living
from cmuh_common.desk_pet import window as w
from cmuh_common.desk_pet.poses_turn import TURN
from cmuh_common.desk_pet.sprites import Look

DAY = date(2026, 3, 10)
VARIETIES = [v.id for v in catalog.VARIETIES]


def _dots(image):
    raw = image.convert("RGB").tobytes()
    return list(zip(raw[::3], raw[1::3], raw[2::3], strict=True))


def _px(**kw):
    return sprites.render(Look(catalog.ADULT, **kw)).px


# ── 表情 ──

@pytest.mark.parametrize("pose", ["", acts.SIT, acts.LOAF, TURN])
def test_every_mood_is_a_different_face(pose):
    moods = ["normal", "happy", "sad", "wow", *sorted(faces.ALL - {faces.HALF})]                # HALF 是眨到一半，和想睡的眼睛一樣
    drawn = {m: tuple(_px(mood=m, pose=pose)) for m in moods}
    assert len(set(drawn.values())) == len(moods)


@pytest.mark.parametrize("pose", ["", acts.SIT, acts.LOAF])
def test_a_blink_moves_only_the_eyes(pose):
    """以前眨眼借用睡著的臉，腮紅和嘴巴會跟著閃。"""
    awake, shut = _px(pose=pose), _px(pose=pose, mood=faces.BLINK)
    changed = {(i % sprites.GW, i // sprites.GW) for i in range(len(awake)) if awake[i] != shut[i]}
    assert changed and max(y for _x, y in changed) - min(y for _x, y in changed) <= 2
    assert awake.count("#f9adc0") == shut.count("#f9adc0")


# ── 耳朵、尾巴 ──

@pytest.mark.parametrize("variety", sorted(limbs.EARS))
def test_ears_twitch_fold_and_droop(variety):
    drawn = [tuple(_px(variety="moonmite" if variety == "bunny" else variety, ears=e)) for e in range(4)]
    assert len(set(drawn)) >= 3


@pytest.mark.parametrize("variety", sorted(set(limbs.EARS) & set(traits.HEAD)))
def test_folded_ears_still_show(variety, monkeypatch):
    """耳朵往後貼、垂下來時還看得到，不會像突然沒有耳朵。"""
    for pose in ("", acts.SIT, acts.LOAF):
        with monkeypatch.context() as m:
            m.setattr(traits, "HEAD", {})
            bald = _px(variety=variety, pose=pose)
        for ears in (limbs.TWITCH, limbs.BACK, limbs.DROOP):
            shape = [bool(c) for c in _px(variety=variety, pose=pose, ears=ears)]
            assert sum(a and not b for a, b in zip(shape, bald, strict=True)) >= 3, (pose, ears)


@pytest.mark.parametrize("variety", VARIETIES)
def test_a_moving_tail_stays_inside_the_picture_and_leaves_the_face_alone(variety):
    for pose in ("", acts.SIT, acts.LOAF):
        rest = _px(variety=variety, pose=pose)
        for tail in (limbs.IN, limbs.FAR, limbs.LOW):
            moved = _px(variety=variety, pose=pose, tail=tail)
            assert all(moved[i] == rest[i] for i in range(len(rest)) if i % sprites.GW >= 22), (pose, tail)
            assert sum(map(bool, moved)) > .85 * sum(map(bool, rest))


@pytest.mark.parametrize("variety", sorted(traits.TAIL))
def test_the_tail_does_not_vanish_when_picked_up_or_asleep(variety, monkeypatch):
    for pose in (poses.CURL, "dangle", "limp", *((TURN,) if variety in ("night", "tiger", "cow", "ghost") else ())):       # 正面只看得到高過頭的
        with_tail = _px(variety=variety, pose=pose)
        with monkeypatch.context() as m:
            m.setattr(traits, "TAIL", {})
            assert _px(variety=variety, pose=pose) != with_tail, pose


# ── 吃東西 ──

@pytest.mark.parametrize("food", catalog.FOODS, ids=lambda f: f.id)
def test_food_gets_smaller_bite_by_bite_from_the_mouth_side(food):
    left = [moves.bitten(food.rows, n) for n in range(moves.BITES + 1)]
    sizes = [sum(c != "." for r in rows for c in r) for rows in left]
    assert all(a > b for a, b in itertools.pairwise(sizes)) and sizes[-1] == 0
    assert {len(r) for rows in left for r in rows} == {max(map(len, food.rows))}      # 圖一樣大才不會跳
    first = [min(x for r in rows for x, c in enumerate(r) if c != ".") for rows in left[1:-1]]
    assert first == sorted(first)
    assert moves.bitten(food.rows, 2, False) != left[2]


# ── 中間格 ──

def test_turning_round_and_waking_up_have_a_frame_in_between():
    stand, curl = Look(4), Look(4, pose=poses.CURL)
    assert moves.between(stand, stand, True)[0] == TURN
    assert moves.between(curl, stand, False)[0] == acts.LOAF
    assert moves.between(stand, stand, False) is None
    assert moves.between(Look(0), Look(0), True) is None


# ── 桌面上 ──

@pytest.fixture
def clock(monkeypatch):
    at = [1000.0]
    fake = types.SimpleNamespace(monotonic=lambda: at[0])
    monkeypatch.setattr(w, "time", fake)
    monkeypatch.setattr("cmuh_common.desk_pet.toys.time", fake)
    return at


@pytest.fixture
def make(tk_root, tmp_path, monkeypatch, clock):
    monkeypatch.setattr(w, "cursor_pos", lambda: None)
    monkeypatch.setattr(w, "work_area", lambda: (0, 0, 1600, 900))
    monkeypatch.setattr(w, "window_top_below", lambda *_a: None)
    made = []

    def build(kind="curious", variety="tiger", now=datetime(2026, 3, 10, 14, 0)):
        ctl = w.DeskPetController(tk_root, state_path=str(tmp_path / f"pet{len(made)}.json"), status_provider=lambda: [], now=lambda: now, rng=random.Random(4))
        ctl.state = model.new_state(now.date(), random.Random(1))
        pet = ctl.state.pets[0]
        pet.stage, pet.variety, pet.nature, pet.hatched_on = 4, variety, kind, "2026-01-05"
        ctl.state.enabled = True
        ctl._sync_views()
        ctl._timers = dict.fromkeys(("status", "wa", "save", "social"), 1e18)
        ctl._life_start(clock[0])
        ctl._timers |= {"gesture": 1e18, "chat": 1e18}
        ctl._moment_at = -1.0
        ctl._moment_day = ctl.today().isoformat()
        made.append(ctl)
        view = next(iter(ctl.views.values()))
        view.state, view.x, view.y, view.vy = "idle", 800, ctl.floor_y(), 0
        return ctl, view
    yield build
    for ctl in made:
        ctl.shutdown()


def _watch(ctl, view, clock, secs, idle=1.0, dt=.1):
    looks = []
    ctl.idle_seconds = lambda: idle
    for _ in range(round(secs / dt)):
        clock[0] += dt
        ctl._last_mono = clock[0] - dt
        ctl._tick()
        if ctl._after is not None:
            ctl.root.after_cancel(ctl._after)
            ctl._after = None
        looks.append(view._img_key)
    return looks


def test_each_nature_sits_and_looks_its_own_way_within_a_minute(make, clock):
    """不看字也分得出來：最常出現的姿勢加表情，六種都不一樣；一分鐘內都做過自己的小習慣。"""
    seen = {}
    random.seed(3)
    for kind in nature.BY_ID:
        ctl, view = make(kind)
        rows = [key[0] for key in _watch(ctl, view, clock, 50)]
        usual = [(r.pose, r.mood, r.gaze) for r in rows]
        seen[kind] = max(set(usual), key=usual.count)
        assert len({(r.mood, r.tail, r.ears) for r in rows if r.tail or r.ears or r.mood not in ("normal", faces.BLINK, faces.HALF)}) >= 1, kind       # 害羞的有一種只動耳朵和尾巴
    assert len(set(seen.values())) == len(nature.BY_ID), seen


def test_the_habits_are_rare_and_stop_in_clinic(make, clock):
    random.seed(5)
    ctl, view = make("lively")
    active = sum(bool(view.way) for _ in range(120) for _k in [_watch(ctl, view, clock, 1)])
    assert 0 < active < 40                                   # 兩分鐘裡大多數時候不動
    ctl.quiet = True
    view._begin(view.habit.ways[0])
    view._step_motion(.1)
    assert view.way == ()


def test_nothing_hops_while_you_work(make, clock):
    ctl, view = make("lively")
    ctl.user_away = False
    view._begin((habits.Beat(1, kick=.2),))
    assert not view.spring.moving
    ctl.user_away = True
    view._begin((habits.Beat(1, kick=.2),))
    assert view.spring.moving


def test_a_still_pet_does_not_redraw(make, clock, monkeypatch):
    """閒著時樣子沒變，就不碰畫布。"""
    _ctl, view = make("cuddly")
    view._place()
    calls = []
    for name in ("coords", "itemconfigure"):
        monkeypatch.setattr(view.cv, name, lambda *a, n=name, **k: calls.append(n))
    for _ in range(20):
        view._place()
    assert calls == []


def test_the_quilt_and_the_mat_follow_the_date(make, clock):
    for month, cover in ((1, "quilt"), (4, ""), (8, "mat")):
        _ctl, view = make(now=datetime(2026, month, 10, 14, 0))
        view.state = "curl"
        assert view.look().cover == cover
        view.state = "idle"
        assert view.look().cover == ""


# ── 季節明信片 ──

def test_every_place_has_four_seasons_and_each_looks_different():
    assert set(trip_seasons.VIEWS) == set(trip_book.PLACE)
    for place, rows in trip_seasons.VIEWS.items():
        assert all(trip_book.CARD[v.card].place == place and not trip_book.CARD[v.card].rare for v in rows)
        assert len({v.air for v in rows}) == 4
        for season, v in zip(trip_seasons.SEASONS, rows, strict=True):
            plain, dressed = (_dots(trip_art.picture(v.card, season=s)) for s in ("", season))
            assert sum(a != b for a, b in zip(plain, dressed, strict=True)) > .4 * len(plain), (v.card, season)
    lines = [v.line for v in trip_seasons.VIEW.values()]
    assert len(set(lines)) == 40 and max(map(len, lines)) <= 34


def test_the_weather_never_covers_the_pet():
    """花瓣、雨、雪都在牠後面：眼睛的顏色和平常那一張一樣，沒有被蓋到。"""
    for key, v in trip_seasons.VIEW.items():
        season = key.partition(":")[2]
        page, base = (_dots(trip_art.picture(v.card, (4, "cream", {"acc": "bowtie"}), s)) for s in (season, ""))
        eyes = [i for i, c in enumerate(base) if c == (43, 29, 23)]
        assert sum(page[i] == (43, 29, 23) for i in eyes) >= .8 * len(eyes), key


def test_the_season_is_decided_by_the_date_only():
    assert [trip_seasons.season(date(2027, m, 1)) for m in (1, 3, 6, 10, 12)] == ["winter", "spring", "summer", "autumn", "winter"]


def _trip(state, day, seed):
    state.trips["away"] = "2026-03-10T09:00"
    return trips.come_back(state, "lively", day, random.Random(seed))


def test_season_cards_are_extra_and_the_plain_card_always_counts():
    state = model.new_state(DAY, random.Random(1))
    found = [_trip(state, DAY + timedelta(days=n), n) for n in range(700)]
    kept = state.trips
    assert len(kept["cards"]) == len(trip_book.CARDS)        # 圖鑑照樣收得齊
    assert len(kept["seasons"]) >= 28                        # 兩年左右，季節的樣子也看過大半
    assert all(f.season == "" or f"{f.id}:{f.season}" in trip_seasons.VIEW and f.season == trip_seasons.season(date.fromisoformat(f.day)) for f in found)
    assert {k.partition(":")[0] for k in kept["seasons"]} <= set(kept["cards"])
    dressed = next(f for f in found if f.season)
    assert dressed.title.endswith(trip_seasons.SEASONS[dressed.season]) and dressed.text == trip_seasons.VIEW[f"{dressed.id}:{dressed.season}"].line


def test_the_words_on_a_season_card_do_not_overlap(make):
    """「最高的那一棵・夏天」旁邊放不下地方和日期，要換到下一行。"""
    ctl, _view = make()
    for key in trip_seasons.VIEW:
        card, _, season = key.partition(":")
        shown = trip_view.FindCard(ctl, trips.Find("card", card, "2026-12-28", "", season), (4, "cream", {}), 800, 800)
        cv = shown.win.winfo_children()[0]
        boxes = [cv.bbox(i) for i in cv.find_all() if cv.type(i) == "text"]
        shown.destroy()
        assert all(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] + 3 or b[3] <= a[1] + 3 for a, b in itertools.combinations(boxes, 2)), key


def test_old_saves_load_and_bad_season_rows_are_dropped():
    old = trips.fresh()
    del old["seasons"]
    old |= {"cards": {"gate": "2026-01-02"}, "waiting": [["card", "gate", "2026-01-02", ""]]}
    read = trips.clean(copy.deepcopy(old))
    assert read["seasons"] == {} and read["waiting"] == [["card", "gate", "2026-01-02", "", ""]]
    new = json.loads(json.dumps(read | {"seasons": {"gate:spring": "2026-03-10", "gate:never": "2026-03-10", "top:winter": "2026-01-01", "gate:autumn": "x"}}))
    assert trips.clean(new)["seasons"] == {}                 # 有一個日期壞掉：整組丟掉，不會當掉
    del new["seasons"]["gate:autumn"]
    assert trips.clean(new)["seasons"] == {"gate:spring": "2026-03-10"}
    new["waiting"] = [["card", "gate", "2026-03-10", "", "spring"], ["card", "gate", "2026-03-10", "", "moonday"]]
    assert [r[4] for r in trips.clean(new)["waiting"]] == ["spring", ""]


# ── 小窩和那幾天的小事 ──

def test_the_nest_changes_with_the_year():
    scenes = ("", "spring", seasons.RAIN, "summer", "autumn", seasons.MOON, "winter")
    for light in (furniture.DAY, furniture.NIGHT):
        looks = {furniture.lit_picture("window", light, 0, s).tobytes() for s in scenes}
        assert len(looks) == len(scenes) - (light == furniture.DAY)      # 中秋的白天和秋天一樣，晚上月亮才特別大
    assert len({living.inside("bed", Look(4, mood="sleep"), furniture.DAY, 0, s).tobytes() for s in scenes}) == 5
    assert furniture.lit_picture("lamp", furniture.DAY, -1, "winter").tobytes() == furniture.lit_picture("lamp", furniture.DAY).tobytes()
    assert [seasons.scene(d) for d in (date(2026, 9, 20), date(2026, 9, 27), date(2026, 5, 20), date(2026, 12, 25))] == [seasons.MOON, "summer", seasons.RAIN, "winter"]


def test_the_special_days_come_only_in_their_days():
    days = {"sprout": date(2026, 3, 20), "plum": date(2026, 6, 1), "heat": date(2026, 7, 25), "pomelo": date(2026, 9, 24), "firstcold": date(2026, 11, 10),
            "tangyuan": date(2026, 12, 23), "tucked": date(2026, 1, 20)}
    state = model.new_state(DAY, random.Random(1))
    state.pets[0].stage = 4
    for name, day in days.items():
        when = [n for n in days if acts.MOMENT[n].when(acts.Scene(state, state.pets[0], datetime(day.year, day.month, day.day, 12))) is not None]
        assert when == [name]
    for act in (acts.MOMENT[n] for n in days):
        assert all(s.prop in ("", *acts.PROPS) for s in act.steps)
