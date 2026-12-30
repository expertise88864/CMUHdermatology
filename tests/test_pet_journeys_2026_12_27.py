"""小蟎的十個地方、地圖、朋友帶來的小東西、放在家具上、翻頁的相簿（使用者 2026-12-27）。"""
import json
import random
from datetime import date, datetime, timedelta

import pytest

from cmuh_common.desk_pet import (album, album_view, catalog, dig_book, furniture, guests, keepsakes, model, nest, rooms, sprites, trip_art, trip_book,
                                  trip_map, trips)
from cmuh_common.desk_pet.window import DeskPetController

DAY = date(2027, 3, 10)


def _state(**trip):
    st = model.new_state(DAY, random.Random(1))
    st.pets[0].stage = catalog.ADULT
    st.trips.update(trip)
    return st


def _travel(st, times, seed=3):
    rng, found = random.Random(seed), []
    for n in range(times):
        trips.leave(st, datetime(2027, 3, 10, 9))
        found.append(trips.come_back(st, st.pets[0].nature, DAY + timedelta(days=n), rng))
    return found


def _saved(st):
    return model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(1))


@pytest.fixture
def ctl(tk_root, tmp_path):
    made = DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: datetime(2027, 3, 10, 20, 30), rng=random.Random(2))
    made.state = _state()
    yield made
    for dialog in list(made._dialogs):
        dialog.destroy()
    made.shutdown()


# ── 十個地方 ──

def test_ten_places_each_with_plenty_to_bring_back():
    assert len(trip_book.PLACES) == 10 and set(trip_map.SPOTS) == set(trip_book.PLACE) == set(trip_art._DRAW) == set(guests.LOCAL)
    opens = [p.opens for p in trip_book.PLACES]
    assert opens == sorted(set(opens)) and opens[0] == 1
    for place in trip_book.PLACES:
        assert trips.total(place.id) >= 30 and len(trip_book.STORIES[place.id]) == 20


def test_no_two_postcards_look_the_same():
    who = (catalog.ADULT, "cream", {})
    pictures = [trip_art.picture(c.id, who).tobytes() for c in trip_book.CARDS] + [trip_art.unseen(p.id).tobytes() for p in trip_book.PLACES]
    assert len(set(pictures)) == len(pictures)


def test_a_new_place_is_visited_on_its_first_day_and_everything_is_found_in_the_end():
    st = _state()
    found = _travel(st, 600)
    for place in trip_book.PLACES:
        assert found[place.opens - 1].place == place.id
    assert all(trips.left_there(st.trips, p.id) == 0 for p in trip_book.PLACES)


def test_heard_stories_are_kept_and_never_counted_twice():
    st = _state()
    _travel(st, 300)
    heard = st.trips["heard"]
    assert len(heard) == len(set(heard)) > 40                               # 以前只記最近 40 則
    st.trips["heard"] = [*heard, heard[0], "scalp:99", "gone:1", "scalp:x", 7]
    assert _saved(st).trips["heard"] == heard


def test_there_is_something_new_on_most_workdays_for_half_a_year():
    """一天一節診，180 天：每一段都還常常有沒看過的。"""
    late = []
    for seed in range(12):
        st, rng, known, fresh = _state(), random.Random(seed), set(), []
        for n in range(180):
            day = DAY + timedelta(days=n)
            if day.weekday() > 4:
                continue
            trips.leave(st, datetime(2027, 3, 10, 9))
            found = trips.come_back(st, st.pets[0].nature, day, rng)
            fresh.append((found.kind, found.id) not in known or bool(guests.bring(st, day)))
            known.add((found.kind, found.id))
        late.append(sum(fresh[-40:]) / 40)
    assert sum(late) / len(late) > .75


# ── 地圖 ──

def test_the_map_opens_up_place_by_place():
    looks = [trip_map.picture(p.opens).tobytes() for p in trip_book.PLACES]
    assert len(set(looks)) == len(looks)
    assert all(0 <= s.x < trip_map.WIDE and 0 <= s.y < trip_map.TALL for s in trip_map.SPOTS.values())


def test_every_place_on_the_map_can_be_chosen(ctl):
    _travel(ctl.state, 40)
    dex = rooms.DexDialog(ctl, "trips")
    dex.win.update()
    for place, spot in trip_map.SPOTS.items():
        assert dex.map.at((spot.x + .5) * dex.map._k, (spot.y + .5) * dex.map._k) == place
        dex._visit(place)
        assert {c.id for c in dex.found._entries if not c.id.startswith("season:")} == {f"card:{c.id}" for c in trip_book.CARDS if c.place == place} | {f"thing:{t.id}" for t in trip_book.THINGS if t.place == place}
    dex._visit("scalp")
    dex.kept.value.set("heard")
    dex._fill()
    said = " ".join(w.cget("text") for w in dex.notes.body.winfo_children())
    for n, line in enumerate(trip_book.STORIES["scalp"]):
        assert (line in said) == (f"scalp:{n}" in ctl.state.trips["heard"])
    dex._wish()
    assert ctl.state.trips["wish"] == "scalp" and "已經" in dex.wish.cget("text")
    dex._wish()
    assert ctl.state.trips["wish"] == ""
    dex._visit("sole")                                                      # 還沒去過：不能建議
    assert str(dex.wish.cget("state")) == "disabled"


# ── 朋友和伴手禮 ──

def test_friends_from_the_road_come_once_you_know_their_place():
    st = _state()
    assert guests.friends(st) == list(guests.GUESTS)
    st.trips["things"] = {t.id: "2027-03-01" for t in trip_book.THINGS if t.place == "hand"}
    st.trips["cards"] = {c.id: "2027-03-01" for c in trip_book.CARDS if c.place == "hand"}
    assert [g.id for g in guests.friends(st)] == ["hasty", "steady", "clever", "hand"]
    assert "hand" in {g.id for n in range(90) if (g := guests.visiting(st, DAY + timedelta(days=n)))}


def test_gifts_wait_at_the_door_and_come_only_once():
    st = _state()
    guests.bring(st, DAY)
    later = DAY + timedelta(days=30)                                        # 一個月沒開小窩
    came = guests.bring(st, later)
    assert 1 <= len(came) <= 3 and guests.bring(st, later) == []
    assert all(one.gift.id in st.trips["gifts"] and one.gift in keepsakes.GIFTS[one.guest.id] for one in came)
    for n in range(31, 200):
        guests.bring(st, DAY + timedelta(days=n))
    assert {g.id for g in keepsakes.GIFTS["hasty"]} <= set(st.trips["gifts"])          # 沒開的日子沒有少拿
    assert _saved(st).trips["gifts"] == st.trips["gifts"]


def test_every_keepsake_has_a_picture_a_story_and_a_giver():
    assert set(keepsakes.GIFTS) == set(guests.BY_ID) | set(guests.LOCAL)
    for name in keepsakes.ALL:
        one = keepsakes.find(name)
        assert one.name and one.text and len(set(map(len, one.rows))) == 1 and keepsakes.origin(name)
        thing = nest.thing(name)
        most = 13 if name.startswith("dig:") else 10                             # 挖出來的老東西大一點，放在櫃子上面或地上
        assert thing is not None and 3 <= thing.size[0] <= most and 3 <= thing.size[1] <= most
    assert keepsakes.find("gift:gone") is None and keepsakes.find("bed") is None and nest.thing("trip:gone") is None


# ── 擺小東西 ──

def _with_shelf():
    st = _state(things={t.id: "2027-03-01" for t in trip_book.THINGS})
    st.unlocked["furniture"] += ["ledge", "cabinet", "shelf"]
    assert nest.put(st, "cabinet")
    return st


def _at(st, name):
    return next(row[1:] for row in st.nest["items"] if row[0] == name)


def test_small_things_rest_on_furniture_and_move_with_it():
    st = _with_shelf()
    name = keepsakes.key("trip", "curl")
    assert nest.put(st, name) and not nest.put(st, name) and nest.under(st.nest, [name, *_at(st, name)]) == "cabinet"
    x, y = _at(st, name)
    cx, cy = _at(st, "cabinet")
    nest.move(st, "cabinet", cx - 20, cy + 6)
    nx, ny = _at(st, "cabinet")
    assert _at(st, name) == [x + nx - cx, y + ny - cy] and nest.riders(st, "cabinet") == [name]
    assert nest.depth(["cabinet", nx, ny], st.nest) < nest.depth([name, *_at(st, name)], st.nest)
    assert _saved(st).nest == st.nest
    nest.take_away(st, "cabinet")                                           # 櫃子收走：東西留在地上
    assert _at(st, name)[1] >= furniture.FLOOR + 3 and nest.under(st.nest, [name, *_at(st, name)]) == ""


def test_a_dropped_thing_falls_onto_what_is_below():
    st = _with_shelf()
    name = keepsakes.key("trip", "curl")
    nest.put(st, name)
    cx, cy = _at(st, "cabinet")
    nest.move(st, name, cx, 12)
    assert nest.settle(st, name) == (cx, cy - 28)                           # 櫃子上面
    nest.move(st, name, 10, 12)
    assert nest.settle(st, name) == (10, furniture.FLOOR + 3)               # 下面沒有東西：掉到地板
    nest.move(st, name, 10, 66)
    assert nest.settle(st, name) == (10, 66)


def test_everything_fits_at_once():
    st = _with_shelf()
    st.trips["gifts"] = {g: "2027-03-01" for g in keepsakes.GIFT}
    st.life["play"]["dig"]["done"] = {r.id: "2027-03-01" for r in dig_book.RELICS}
    assert all(nest.put(st, name) for name in keepsakes.ALL)
    for name, x, y in st.nest["items"]:
        assert 0 < x < furniture.ROOM_W and 0 < y < furniture.ROOM_H, name
    assert _saved(st).nest == st.nest
    assert nest.picture(st.nest, [], 2, light=furniture.NIGHT, clock=(22, 0))[0].size == (furniture.ROOM_W * 2, furniture.ROOM_H * 2)


def test_what_you_do_not_have_is_dropped_when_loading():
    st = _state()
    st.nest["items"] += [["trip:curl", 40, 60], ["gift:duck", 50, 60], ["gift:gone", 50, 60]]
    st.trips["things"] = {"curl": "2027-03-01"}
    assert [row[0] for row in _saved(st).nest["items"]] == ["bed", "rug", "cushion", "trip:curl"]


# ── 晚宴、大圖和光 ──

def test_solved_dinners_and_finished_murals_show_at_home():
    st = _state()
    st.wins = {"dinner": 5, "mural_garden": 1}
    got = {t.id for _k, t in nest.earned(st, DAY)}
    assert {"feast", "cases", "mural_garden", "garden"} <= got and "deep" not in got
    assert st.nest["solved"] == 5 == _saved(st).nest["solved"]
    assert len({furniture.picture("feast", n).tobytes() for n in range(6)}) == 6
    assert len({furniture.picture("cases", n).tobytes() for n in range(19)}) == 19
    st.wins = {}
    nest.earned(st, DAY)
    assert st.nest["solved"] == 5                                           # 紀錄讀不到時不會變回去


def test_every_top_is_inside_its_furniture():
    for name, tops in furniture.TOPS.items():
        wide, tall = furniture.BY_ID[name].size
        assert all(-wide / 2 - 1 <= left < right <= wide / 2 + 1 and 0 < up <= tall + 1 for left, right, up in tops), name


def test_the_sun_moves_and_lamps_light_what_is_near():
    morning, evening = (furniture.glow_spot("window", furniture.DAY, 60, 24, hour)[0].tobytes() for hour in (8, 16))
    assert morning != evening
    items = [["lamp", 100, 55], ["plant", 110, 55], ["bed", 24, 53]]
    assert furniture.near_light(items, 110, 55, furniture.NIGHT) == furniture.NEAR and furniture.near_light(items, 24, 53, furniture.NIGHT) == furniture.NIGHT
    assert furniture.near_light(items, 110, 55, furniture.DAY) == furniture.DAY


# ── 小窩的視窗 ──

def _press(room, name, x, y):
    k, (tx, ty) = room.k, _at(room.state, name)
    where = {"x": round(tx * k), "y": round((ty - 1) * k)}
    room.room.event_generate("<Button-1>", **where)
    if (x, y) != (0, 0):
        room.room.event_generate("<B1-Motion>", x=where["x"] + x * k, y=where["y"] + y * k)
    room.room.event_generate("<ButtonRelease-1>", x=where["x"] + x * k, y=where["y"] + y * k)


def test_click_tells_where_it_is_from_and_dragging_puts_it_down(ctl):
    st = ctl.state
    st.trips["things"], st.pets = {"curl": "2027-03-01"}, st.pets[:1]
    st.unlocked["furniture"].append("ledge")
    st.nest["items"] = [["ledge", 40, 20], ["trip:curl", 120, 66]]
    room = rooms.NestWindow(ctl)
    room.win.update()
    room.residents.clear()
    room.draw()
    _press(room, "trip:curl", 0, 0)
    assert trip_book.THING["curl"].text in room.note.cget("text") and _at(st, "trip:curl") == [120, 66]
    _press(room, "trip:curl", -80, -56)
    assert _at(st, "trip:curl") == [40, 15] and nest.riders(st, "ledge") == ["trip:curl"]
    _press(room, "ledge", 30, 3)
    assert _at(st, "trip:curl")[0] == 70
    room.tabs.value.set("small")
    room._shelf()
    assert [e.id for e in room.shelf._entries if not e.locked] == ["trip:curl"]
    room.pick("trip:curl")
    assert not nest.placed(st.nest, "trip:curl")


def test_the_room_says_who_came_by(ctl):
    ctl.state.trips["door"] = (DAY - timedelta(days=12)).isoformat()
    room = rooms.NestWindow(ctl)
    came = [guests.person(keepsakes.GIVER[g]).name for g in ctl.state.trips["gifts"]]
    assert came and all(name in room.note.cget("text") for name in came)
    for _ in range(60):
        room._tick()


# ── 相簿 ──

def test_the_album_opens_at_the_newest_page_and_turns(ctl):
    st = ctl.state
    st.album = [album._photo(f"bond:1:{n}", (date(2026, 10, 1) + timedelta(days=n * 5)).isoformat(), f"第 {n} 張", [[4, "cream", {}]]) for n in range(19)]
    dex = rooms.DexDialog(ctl, "album")
    dex.win.update()
    book = dex.photos
    assert isinstance(book, album_view.AlbumBook) and dex.chosen["album"] == "bond:1:18"
    shown, each = [s.key for s in book.slots], book.per_page * 2
    first = 18 // each * each
    assert shown == [f"bond:1:{n}" for n in range(first, 19)] and "19 張" in book.where.cget("text")
    for _ in range(9):
        book.turn(-1)
    front = [f"bond:1:{n}" for n in range(min(each, 19))]
    assert [s.key for s in book.slots] == front and str(book.back.cget("state")) == "disabled"
    slot = book.slots[2]
    book._clicked(slot.x + 5, slot.y + 5)
    assert dex.chosen["album"] == "bond:1:2" and dex.name.cget("text") == "第 2 張"
    assert [s.key for s in book.slots] == front                             # 點了照片不會跳頁
    book.turn(1)
    assert each >= 19 or [s.key for s in book.slots] == [f"bond:1:{n}" for n in range(each, min(each * 2, 19))]


def test_the_tabs_count_the_same_as_the_pages(ctl):
    _travel(ctl.state, 25)
    ctl.state.unlocked["items"] += ["crown", "coat"]
    dex = rooms.DexDialog(ctl)
    for kind in ("varieties", "stages", "items", "foods", "trips"):
        cards = [c for c in (dex._journeys() if kind == "trips" else dex._cards(kind)) if not c.entry.id.startswith("season:")]      # 季節的樣子是多的，不算
        assert dex._count(kind) == (sum(not c.entry.locked for c in cards), len(cards)), kind


def test_a_postcard_shows_the_same_mite_far_away():
    near, far = (trip_art.picture("lake", (4, variety, {})).tobytes() for variety in ("cream", "matcha"))
    assert near != far and sprites.Look(4, "matcha")


def test_gifts_say_they_count_feats_and_ranks():
    """換禮物的數字是成就加段位；每一件寫的數字就是真正要的數字。"""
    items = {i.id: i for i in catalog.ALL_ITEMS}
    for name, (need, _title) in furniture.GIFTS.items():
        thing = furniture.BY_ID.get(name)
        assert (thing.how if thing else items[name].unlock) == f"遊戲成就加段位滿 {need}" and (thing is None or thing.need == need)
