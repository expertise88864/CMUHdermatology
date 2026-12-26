"""小蟎相簿：什麼事會留照片、不重複、存讀檔、畫得出來。"""
import json
import random
from datetime import date, datetime, timedelta

import pytest

from cmuh_common.desk_pet import album, catalog, model

DAY = date(2026, 12, 7)


def _dress(state, pet, today):
    return model.effective_outfit(state, pet, today)


def _state(day=DAY):
    return model.new_state(day, random.Random(1))


def _keep(st, day, *events):
    return album.keep(st, day, events, _dress)


def _keys(st):
    return [p["key"] for p in st.album]


def _fed():
    return model.Event("fed", None, "", "sebum")


def test_first_photo_and_nothing_twice():
    st = _state()
    assert _keep(st, DAY) and _keys(st) == ["meet"] and st.album[0]["who"][0][0] == 0
    assert not _keep(st, DAY)


def test_a_pet_from_before_the_album_gets_its_hatching_day_back():
    st = _state()
    st.pets[0].stage, st.pets[0].hatched_on = 3, "2026-12-08"
    _keep(st, date(2026, 12, 20))
    assert [(p["key"], p["day"]) for p in st.album] == [("meet", "2026-12-07"), (f"grow:{st.pets[0].id}:1", "2026-12-08")]


def test_growing_up_through_the_real_rules():
    st, rng, day = _state(), random.Random(5), DAY
    while f"egg:{st.pets[0].id}" not in _keys(st) and day < DAY + timedelta(days=60):
        for hour, slot in ((10, 1), (15, 2)):
            now = datetime(day.year, day.month, day.day, hour)
            model.tick_meals(st, now, {slot})
            _food, events = model.feed(st, now, rng)
            _keep(st, day, *events)
        day += timedelta(days=1)
    pid = st.pets[0].id
    assert {f"grow:{pid}:{n}" for n in range(1, catalog.ADULT + 1)} <= set(_keys(st))
    assert next(p for p in st.album if p["key"] == f"egg:{pid}")["who"][1][0] == 0


def test_holiday_photo_is_replaced_by_the_one_of_the_day():
    st = _state()
    _keep(st, date(2026, 12, 21))
    assert not _keep(st, date(2026, 12, 21))                              # 沒吃飯不拍
    assert _keep(st, date(2026, 12, 21), _fed()) and st.album[-1]["text"] == "準備過聖誕節"
    assert not _keep(st, date(2026, 12, 22), _fed())
    assert _keep(st, date(2026, 12, 24), _fed()) and [p["text"] for p in st.album if p["key"].startswith("feast")] == ["一起過聖誕節"]
    assert not _keep(st, date(2026, 12, 25), _fed())


def test_days_together_and_birthday_wait_for_a_day_off():
    st = _state(date(2026, 1, 5))
    st.pets[0].stage, st.pets[0].hatched_on = 4, "2026-01-06"
    _keep(st, date(2026, 2, 5))                                           # 第 32 天才開電腦
    assert "days:30" in _keys(st) and st.album[-1]["day"] == "2026-02-05"
    _keep(st, date(2026, 5, 30))                                          # 過了四十幾天：不補
    assert "days:100" not in _keys(st)
    _keep(st, date(2027, 1, 8), _fed())
    assert {"days:365", f"birthday:{st.pets[0].id}:2027"} <= set(_keys(st))


def test_coming_names_the_nearest_thing():
    st = _state()
    _keep(st, DAY)
    assert album.coming(st, DAY) == "再 17 天：一起過聖誕節"
    assert album.coming(st, date(2026, 12, 26)) == "再 10 天：一起生活 30 天"


def test_old_ones_make_room_but_the_first_stays():
    st = _state()
    _keep(st, DAY)
    for n in range(album.KEEP + 5):
        album._add(st, album._photo(f"bond:{n}:2", (DAY + timedelta(days=n)).isoformat(), "x", [[4, "cream", {}]]))
    assert len(st.album) == album.KEEP and st.album[0]["key"] == "meet" and st.album[-1]["key"] == f"bond:{album.KEEP + 4}:2"


def test_saved_and_read_back_and_broken_rows_dropped():
    st = _state()
    _keep(st, date(2026, 12, 24), _fed())
    again = model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(2))
    assert again.album == st.album
    good = st.album[0]
    bad = [None, 3, {}, dict(good, day="x"), dict(good, who=[]), dict(good, who=[[9, "cream", {}]]), dict(good, who=[[1, "nope", {}]]), dict(good, who=[[1, "cream", 5]])]
    assert album.clean([*bad, good, dict(good, wall="?")]) == [good, dict(good, wall="skin")]
    assert album.clean("x") == []


@pytest.mark.parametrize("key, who", [("meet", 1), ("grow:1:1", 1), ("grow:1:4", 1), ("egg:1", 2), ("bond:1:5", 1), ("days:100", 3), ("birthday:1:2027", 1),
                                      *((f"feast:{h.id}:2027", 3) for h in catalog.HOLIDAYS)])
def test_every_kind_can_be_drawn(key, who):
    from cmuh_common.desk_pet import showcase
    row = [[0 if key == "meet" or key.startswith("egg") and n else 1 if key == "grow:1:1" else 4, "cream", {"hat": "grad"}] for n in range(who)]
    image = album.picture(album._photo(key, "2027-01-01", "", row))
    assert image.size == (showcase.WIDE, showcase.TALL) and image.tobytes() != showcase.floor("skin").tobytes()


@pytest.mark.parametrize("key, who", [("egg:1", 1), ("egg:1", 3), ("feast:bogus:2026", 1), ("feast", 2), ("", 1), ("grow", 3)])
def test_odd_rows_from_the_file_still_draw(key, who):
    rows = album.clean([album._photo(key, "2026-12-07", "x", [[4, "cream", {}]] * who)])
    assert album.picture(rows[0]).size == (48, 42)


def test_patting_in_the_nest_keeps_the_photo_when_the_pet_is_not_on_the_desktop(tk_root, tmp_path):
    from cmuh_common.desk_pet import rooms, talk
    from cmuh_common.desk_pet import window as w
    ctl = w.DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: datetime(2026, 12, 7, 10), rng=random.Random(3))
    pet = ctl.state.pets[0]
    pet.stage, pet.bond = 4, talk.BOND_LEVELS[1] - 1
    nest = rooms.NestWindow(ctl)
    try:
        nest.pat(next(one for one in nest.residents if one.pet is pet))
        assert f"bond:{pet.id}:2" in _keys(ctl.state)
    finally:
        nest.win.destroy()


def test_controller_and_window(tk_root, tmp_path):
    from cmuh_common.desk_pet import rooms
    from cmuh_common.desk_pet import window as w
    ctl = w.DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: datetime(2026, 12, 7, 10), rng=random.Random(3))
    ctl._show_events([])
    assert _keys(ctl.state) == ["meet"] and ctl._dirty
    dex = rooms.DexDialog(ctl, "album")
    try:
        tk_root.update()
        assert dex.name.cget("text") == "第一次見面" and dex.how.cget("text") == "2026/12/07" and "一起過聖誕節" in dex.fact.cget("text")
        dex.tabs.value.set("varieties")
        dex.show()
        tk_root.update()
        assert dex.shelf.winfo_ismapped() and not dex.photos.winfo_ismapped()
    finally:
        dex.win.destroy()
