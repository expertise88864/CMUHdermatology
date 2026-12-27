"""小蟎看診時安靜、偷偷去旅行（使用者 2026-12-27）。"""
import random
import sys
from datetime import date, datetime, timedelta

import pytest

from cmuh_common.desk_pet import catalog, model, poses, sprites, trip_art, trip_book, trips
from cmuh_common.floating_clinic import RoomStatus

DAY = date(2027, 3, 10)


def _state(**trip):
    st = model.new_state(DAY, random.Random(1))
    st.pets[0].stage = catalog.ADULT
    st.trips.update(trip)
    return st


def _go(st, n=1, start=DAY, seed=5):
    rng, out = random.Random(seed), []
    for k in range(n):
        trips.leave(st, datetime.combine(start + timedelta(days=k), datetime.min.time()))
        out.append(trips.come_back(st, st.pets[0].nature, start + timedelta(days=k), rng))
    return out


# ── 內容 ──
def test_everything_in_the_book_can_be_drawn():
    who = (catalog.ADULT, "matcha", {})
    size = {trip_art.show("card", c.id, who).size for c in trip_book.CARDS}
    size |= {trip_art.show("thing", t.id, who).size for t in trip_book.THINGS} | {trip_art.show("story", "", who).size}
    size |= {trip_art.unseen(p.id).size for p in trip_book.PLACES}
    assert size == {(trip_art.WIDE, trip_art.TALL)}
    assert all(len(set(map(len, t.rows))) == 1 for t in trip_book.THINGS)


def test_every_line_is_said_only_once_in_the_book():
    texts = [c.text for c in trip_book.CARDS] + [t.text for t in trip_book.THINGS]
    texts += [line for lines in trip_book.STORIES.values() for line in lines]
    assert len(texts) == len(set(texts)) and all(texts)
    assert set(trip_book.STORIES) == set(trip_book.PLACE) and all(any(c.place == p and c.rare for c in trip_book.CARDS) for p in trip_book.PLACE)


@pytest.mark.parametrize("variety", [v.id for v in catalog.VARIETIES])
def test_every_kind_can_curl_up_stand_and_leave_a_pillow(variety):
    for stage in range(1, catalog.ADULT + 1):
        for pose in (poses.CURL, poses.STAND, poses.HOLD, poses.LOAF, poses.PILLOW):
            assert sprites.render(sprites.Look(stage, variety, "normal", pose=pose)).px


# ── 出門與回來 ──
def test_the_path_behind_the_ear_opens_on_the_tenth_trip():
    st = _state()
    found = _go(st, 10)
    assert all(f.place != "ear" for f in found[:9]) and found[9].place == "ear"           # 剛開放就去看

def test_a_trip_brings_back_one_thing():
    st = _state()
    trips.leave(st, datetime(2027, 3, 10, 9))
    assert not trips.leave(st, datetime(2027, 3, 10, 10))                  # 已經在外面
    found = trips.come_back(st, st.pets[0].nature, DAY, random.Random(1))
    assert found is not None and found.place == "scalp" and trips.waiting(st)[-1] == found
    assert st.trips["away"] == "" and st.trips["count"] == 1
    assert trips.come_back(st, st.pets[0].nature, DAY, random.Random(1)) is None   # 沒出門就沒東西


def test_at_most_three_wait_and_nothing_is_lost():
    st = _state()
    found = _go(st, 12)
    assert len(trips.waiting(st)) == 3
    kept = set(st.trips["cards"]) | set(st.trips["things"])
    assert {f.id for f in found if f.kind != "story"} <= kept              # 沒看的也收進圖鑑


def test_most_days_bring_something_new_for_two_months():
    """兩個月、每天兩趟：八成以上的日子有一件沒看過的。"""
    st, rng, new = _state(), random.Random(3), 0
    seen: set[tuple[str, str]] = set()
    for k in range(60):
        fresh = False
        for _ in range(2):
            day = DAY + timedelta(days=k)
            trips.leave(st, datetime.combine(day, datetime.min.time()))
            found = trips.come_back(st, st.pets[0].nature, day, rng)
            fresh |= (found.kind, found.id) not in seen
            seen.add((found.kind, found.id))
        new += fresh
    assert new >= 48, new


# ── 說跟你有關的話 ──
def test_only_true_things_are_said_once_a_day():
    st = _state()
    assert trips.memory_line(st, datetime(2027, 3, 10, 12), 1, random.Random(1)) == ""    # 還不認識你：不亂說
    for k in range(6, 0, -1):
        trips.session_ended(st, 1, datetime(2027, 3, 10 - k, 12, 30))
    trips.session_ended(st, 1, datetime(2027, 3, 10, 11, 58))
    line = trips.memory_line(st, datetime(2027, 3, 10, 11, 59), 1, random.Random(1))
    assert "早 30 分鐘" in line
    assert trips.memory_line(st, datetime(2027, 3, 10, 12), 1, random.Random(1)) == ""


def test_not_talking_about_me_also_forgets():
    st = _state()
    trips.session_ended(st, 1, datetime(2027, 3, 9, 12))
    trips.rubbed(st, True)
    trips.set_recall(st, False)
    assert st.trips["ends"] == [] and st.trips["rubs"] == [0, 0]
    trips.session_ended(st, 1, datetime(2027, 3, 10, 12))
    trips.rubbed(st, True)
    assert st.trips["ends"] == [] and st.trips["rubs"] == [0, 0]


# ── 存檔 ──
def test_trips_survive_a_restart_and_broken_files():
    st = _state()
    _go(st, 5)
    back = model.state_from_dict(st.to_dict(), DAY, random.Random(1))
    assert back.trips == st.trips
    assert trips.clean(None) == trips.fresh() and trips.clean({"cards": 3, "waiting": [["x"]], "count": "a"}) == trips.fresh()


# ── 桌面 ──
class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture()
def desk(tk_root, tmp_path):
    from cmuh_common.desk_pet.window import DeskPetController
    rooms: list = []
    clock = _Clock(datetime(2027, 3, 10, 8, 30))
    ctl = DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: list(rooms), now=clock, rng=random.Random(3))
    ctl.state.pets[0].stage = catalog.ADULT
    ctl.set_enabled(True)
    ctl.close_fortune()
    view = next(iter(ctl.views.values()))
    view.bubbles.clear()
    yield ctl, view, rooms, clock
    ctl.shutdown()


def _room(**kw):
    return RoomStatus(**{"room": "101", "slot": "早上", "doctor": "王醫師", "fetched": True, "light": "5", "waiting": 20, **kw})


def _poll(ctl, clock, hour, minute=0):
    clock.t = datetime(2027, 3, 10, hour, minute)
    ctl._poll_status()


def test_a_morning_from_leaving_to_showing_what_it_found(desk):
    ctl, v, rooms, clock = desk
    rooms.append(_room())
    _poll(ctl, clock, 9)
    for _ in range(100):                                                   # 慢吞吞的那幾隻要五秒左右
        v.step(.1, 0.0)
    assert ctl.quiet and v.state == "curl" and ctl.state.trips["away"]
    x, way = v.x, v.dir
    for _ in range(600):                                                   # 一分鐘：不走、不轉頭、不說話
        v.step(.1, 0.0)
    assert (v.x, v.dir, v.bubbles) == (x, way, []) and not v.animating
    ctl.pat(v)
    assert v.state == "pillow" and v.bubbles[0][0] == trips.NOTE
    rooms[:] = [_room(waiting=0, closed=True)]
    _poll(ctl, clock, 11, 50)
    assert not ctl.quiet and v.state == "dance"
    for _ in range(40):
        v.step(.1, 0.0)
    assert v.state == "back" and trips.waiting(ctl.state)
    ctl.pat(v)
    assert ctl.find_card is not None and not trips.waiting(ctl.state)
    ctl.close_find()
    assert ctl.find_card is None and v.state == "idle"


@pytest.mark.skipif(sys.platform != "win32", reason="視窗樣式只在 Windows")
def test_the_picture_never_takes_the_keyboard(desk):
    import ctypes
    from cmuh_common.desk_pet.overlay import GUARD
    ctl, v, _rooms, _clock = desk
    _go(ctl.state)
    assert ctl.show_find(v)
    hwnd = ctl.find_card.hwnd
    long = getattr(ctypes.windll.user32, "GetWindowLongPtrW", ctypes.windll.user32.GetWindowLongW)
    assert long(hwnd, -20) & 0x08000000 and hwnd in GUARD._hwnds and hwnd in ctl.own_hwnds()
    ctl.set_hidden(True)
    assert ctl.find_card is None and hwnd not in GUARD._hwnds


def test_one_failed_check_is_not_the_end_of_the_session(desk):
    ctl, _v, rooms, clock = desk
    rooms.append(_room())
    _poll(ctl, clock, 9)
    rooms[:] = [_room(fetched=False)]
    for minute in (5, 20, 40):
        _poll(ctl, clock, 9, minute)
    assert ctl.quiet and ctl.state.trips["count"] == 0
    rooms[:] = [_room(waiting=0, closed=True)]
    _poll(ctl, clock, 11, 30)
    assert not ctl.quiet and ctl.state.trips["count"] == 1


def test_a_computer_without_rooms_still_gets_trips_twice_a_day(desk, monkeypatch):
    ctl, _v, _rooms, _clock = desk
    mono = 1000.0
    ctl._has_rooms = False
    for _ in range(60 * 10):                                               # 開著十小時
        mono += 60
        ctl._alone_poll(mono)
    assert ctl.state.trips["count"] == trips.ALONE_MOST and not ctl.quiet


def test_the_album_of_trips_shows_only_what_came_back(desk):
    from cmuh_common.desk_pet.rooms import DexDialog
    ctl, _v, _rooms, _clock = desk
    _go(ctl.state, 8)
    dex = DexDialog(ctl, "trips")
    cards = dex._journeys()
    have = len(ctl.state.trips["cards"]) + len(ctl.state.trips["things"])
    assert len(cards) == len(trip_book.CARDS) + len(trip_book.THINGS)
    assert sum(not c.entry.locked for c in cards) == have
    dex.close() if hasattr(dex, "close") else dex.win.destroy()
