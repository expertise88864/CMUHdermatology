"""圖鑑加大：十種新品種、十四件衣物、整套搭配、提示（使用者 2026-12-28）。"""
from __future__ import annotations

import itertools
import random
from datetime import date, datetime

import pytest

from cmuh_common.desk_pet import book, catalog, furniture, goals, living, model, newcomers, poses, sprites, trip_book
from cmuh_common.desk_pet.sprites import Look

NEW = [v["id"] for v in newcomers.VARIETIES]
ITEMS = [i["id"] for i in (*newcomers.HATS, *newcomers.CLOTHES, *newcomers.FEET, *newcomers.BACKS)]
POSES = ["", poses.LOAF, *poses.DRAW]
SUMMER, WINTER = date(2026, 7, 6), date(2026, 12, 28)


def _filled(look: Look) -> set[int]:
    return {i for i, c in enumerate(sprites.render(look).px) if c}


def _adult(kind: str, n: int = 1) -> model.Pet:
    return model.Pet(id=n, name="小蟎", stage=catalog.ADULT, variety=kind)


def _state(*kinds: str) -> model.PetState:
    state = model.PetState()
    state.pets = [_adult("cream")]
    state.unlocked["varieties"] = list(kinds)
    return state


def _carry(state: model.PetState, place: str, count: int) -> None:
    things = [t for t in (*trip_book.CARDS, *trip_book.THINGS) if t.place == place]
    for n, thing in enumerate(things[:count]):
        state.trips["cards" if thing in trip_book.CARDS else "things"][thing.id] = [f"2026-10-{n + 1:02d}", "小蟎"]


# ── 長相 ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("pose", ["", "sit", "stand"])
def test_every_new_outline_is_its_own(pose):
    old = [v.id for v in catalog.VARIETIES if v.id not in NEW]
    shapes = {v: _filled(Look(catalog.ADULT, v, pose=pose)) for v in (*NEW, *old)}
    for a, b in itertools.product(NEW, shapes):
        assert a == b or len(shapes[a] ^ shapes[b]) >= 20, (a, b)


@pytest.mark.parametrize("variety", NEW)
@pytest.mark.parametrize("pose", POSES)
def test_nothing_new_is_cut_off(variety, pose):
    edge = sprites.palette_for(Look(catalog.ADULT, variety))["o"]
    for stage, frame in itertools.product((3, 4), range(5)):
        sp = sprites.render(Look(stage, variety, frame=frame, pose=pose, walk=not pose))
        rim = [sp.at(x, y) for y in range(sp.h) for x in (0, sp.w - 1)] + [sp.at(x, 0) for x in range(sp.w)]
        assert {c for c in rim if c} <= {edge}


@pytest.mark.parametrize("hat", [i.id for i in catalog.ALL_ITEMS if i.slot == "hat"])
@pytest.mark.parametrize("pose", ["sit", "stand", "dangle"])
def test_a_tall_hat_keeps_its_top_when_standing_up(hat, pose):
    colours = {**sprites.BASE_PAL, **(catalog.ITEM_BY_ID[hat].colors or {})}
    sp = sprites.render(Look(catalog.ADULT, "cream", hat=hat, pose=pose))
    top = {sp.at(x, 0) for x in range(sp.w)} - {None}
    whole = {colours.get(c) for c in catalog.ITEM_BY_ID[hat].rows[0]} - {None}
    assert top <= whole | {sprites.palette_for(Look(4, "cream"))["o"]}


@pytest.mark.parametrize("item", ITEMS)
def test_new_clothes_are_seen_in_every_way_of_standing(item):
    slot = catalog.ITEM_BY_ID[item].slot
    for pose in ("", "sit", "stand"):
        bare, worn = Look(catalog.ADULT, "cream", pose=pose), Look(catalog.ADULT, "cream", pose=pose, **{slot: item})
        assert sprites.render(bare).px != sprites.render(worn).px, pose


def test_things_on_the_back_never_hide_the_face():
    for back, pose in itertools.product((b["id"] for b in newcomers.BACKS), ("", "sit", "stand")):
        faces = [sprites.render(Look(catalog.ADULT, "cream", "wow", pose=pose, back=one)) for one in ("", back)]
        eyes = sprites.BASE_PAL["O"]
        assert sum(c == eyes for c in faces[0].px) <= sum(c == eyes for c in faces[1].px), (back, pose)


def test_the_blanket_lies_flat_over_wings_and_shells():
    """背上的先放下：被子的高度和沒有背東西的一樣。"""
    look = Look(catalog.ADULT, "cream", "sleep", pose=poses.CURL)
    plain = living.inside("bed", look, furniture.DAY).tobytes()
    assert all(living.inside("bed", Look(catalog.ADULT, "cream", "sleep", pose=poses.CURL, back=back), furniture.DAY).tobytes() == plain for back in ("wings", "cape", "umbrella"))


def test_book_pictures_do_not_look_alike():
    for draw in (book.variety, book.waiting):
        assert len({draw(v.id).tobytes() for v in catalog.VARIETIES}) == len(catalog.VARIETIES)
    for have in (True, False):
        assert len({book.item(i.id, have).tobytes() for i in catalog.ALL_ITEMS}) == len(catalog.ALL_ITEMS)
    assert {book.variety(v.id).size for v in catalog.VARIETIES} == {(book.WIDE, book.TALL)}


def test_turning_goes_round_and_comes_back():
    look = book.favourite("deer")
    seen = [book.turned(look, n) for n in range(len(book._TURNS) + 1)]
    assert seen[0] == look and look in seen[1:] and len({s.pose for s in seen}) >= 6


# ── 怎麼得到 ──────────────────────────────────────────────────────────

def _care(**care: int) -> model.Pet:
    return model.Pet(id=1, name="小蟎", stage=3, variety="matcha", hatched_on="2026-12-10", care=dict.fromkeys(model.CARE_KEYS, 0) | care)


CARE = {"tiger": {"dances": 15}, "night": {"ev": 4, "missed": 1}, "gold": {"am": 1, "pm": 1, "ev": 1}, "sunny": {"am": 12, "pm": 3},
        "strawberry": {"pats": 30}, "dino": {"plays": 15}, "robot": {"games": 8}, "squirrel": {"snacks": 8}, "snail": {}}


@pytest.mark.parametrize("kind", CARE)
def test_every_kind_of_care_leads_somewhere(kind):
    """舊的五種一種都沒有因為新的而變成拿不到。"""
    pet = _care(**CARE[kind])
    if kind == "snail":
        pet.hatched_on = "2026-11-25"
    assert model.decide_adult(pet, lambda _v: False, WINTER) == kind


def test_the_one_not_seen_yet_comes_first_and_then_it_takes_longer():
    pet = _care(dances=15, pats=30, games=8)
    assert model.decide_adult(pet, {"tiger"}.__contains__, WINTER) == "robot"
    assert model.decide_adult(pet, {"tiger", "robot"}.__contains__, WINTER) == "strawberry"
    assert model.decide_adult(pet, {"tiger", "robot", "strawberry"}.__contains__, WINTER) == "matcha"
    pet.care["games"] = 40
    assert model.decide_adult(pet, lambda _v: True, WINTER) == "robot"


def test_playing_all_day_counts_only_up_to_the_daily_cap():
    pet = _care()
    for _ in range(30):
        model.add_bond(pet, "play", WINTER)
        model.add_bond(pet, "game", WINTER)
    assert pet.care["plays"] == model.BOND_DAILY_CAP["play"] and pet.care["games"] == model.BOND_DAILY_CAP["game"]


def test_a_season_egg_is_certain_once_and_comes_back_every_year():
    for month, kind in ((4, "butterfly"), (7, "icecream"), (10, "deer")):
        for year in (2027, 2028, 2031):
            assert goals.special_egg(_state("cream"), date(year, month, 6), random.Random(1)) == kind
    had = _state("cream", "icecream")
    eggs = [goals.special_egg(had, SUMMER, random.Random(n)) for n in range(300)]
    assert 10 <= eggs.count("icecream") <= 60 and set(eggs) == {"", "icecream"}
    assert goals.special_egg(model.PetState(), SUMMER, random.Random(1)) == ""                # 第一顆蛋不算


def test_trips_and_friends_bring_their_eggs():
    state = _state("cream")
    assert goals.special_egg(state, WINTER, random.Random(1)) == ""
    _carry(state, "lash", 8)
    assert goals.special_egg(state, WINTER, random.Random(1)) == "whale"
    state.pets.append(_adult("whale", 2))
    assert goals.special_egg(state, WINTER, random.Random(3)) in ("", "whale")


def test_every_old_variety_can_still_be_laid():
    state = _state(*(v.id for v in catalog.VARIETIES))
    state.stats["rainbow_given"] = True
    laid = {model.egg_lineage(state, date(2027, 1, 4) if n % 2 else SUMMER, random.Random(n)) for n in range(1500)}
    assert set(catalog.COMMON_POOL) | set(catalog.RARE_POOL) <= laid


def test_every_new_item_can_be_reached_and_has_words():
    counted = {*goals.ITEMS, "frog"}
    for item in ITEMS:
        assert item in counted and catalog.ITEM_BY_ID[item].unlock
    for day, comes in ((date(2027, 5, 3), True), (date(2028, 6, 1), True), (WINTER, False)):
        state = _state()
        model.check_unlocks(state, day)
        assert bool(state.has("items", "frog")) is comes


# ── 舊存檔 ────────────────────────────────────────────────────────────

def test_an_old_save_keeps_everything():
    state = _state("cream", "tiger")
    state.unlocked["items"] = ["mask", "crown"]
    state.pets[0].outfit["hat"] = "crown"
    raw = state.to_dict()
    for pet in raw["pets"]:
        pet["outfit"].pop("back")
        for key in ("plays", "games", "snacks"):
            pet["care"].pop(key)
    again = model.state_from_dict(raw, WINTER, random.Random(1))
    assert again.pets[0].variety == "cream" and again.pets[0].outfit == {"hat": "crown", "cloth": "", "feet": "", "acc": "", "back": ""}
    assert {"cream", "tiger"} <= set(again.unlocked["varieties"]) and {"mask", "crown"} <= set(again.unlocked["items"])
    assert again.pets[0].care["plays"] == 0


# ── 整套和提示 ────────────────────────────────────────────────────────

def test_sets_use_real_clothes_one_per_place():
    for _name, names in newcomers.SETS:
        slots = [catalog.ITEM_BY_ID[name].slot for name in names]
        assert len(names) >= 3 and len(set(slots)) == len(slots)


def test_hints_say_how_far_it_is():
    state = _state("cream")
    state.stats["dances_total"] = 45
    way = goals.item(state, "tophat", WINTER)
    assert way.short == "45/60" and way.done == .75
    assert goals.variety(state, "butterfly", WINTER).short == "再 63 天"
    assert goals.variety(state, "butterfly", date(2027, 3, 1)).short == "就是現在"
    best = goals.nearest(state, WINTER)
    assert best is not None and 0 < best[2].done < 1 and not state.has(best[0], best[1])


def test_every_missing_entry_has_a_hint_that_can_be_shown():
    state = _state()
    for v in catalog.VARIETIES:
        way = goals.variety(state, v.id, WINTER)
        assert 0 <= way.done <= 1 and len(way.short) <= 8
    for i in catalog.ALL_ITEMS:
        assert len(goals.item(state, i.id, WINTER).short) <= 8


def test_the_first_one_comes_from_the_album_only():
    state = _state("cream")
    assert book.first(state, "cream") == ""
    state.album.append({"key": "grow:1:4", "day": "2026-10-03", "text": "豆豆長成原味蟎", "who": [[4, "cream", {}]], "wall": "skin"})
    assert book.first(state, "cream") == "第一隻：豆豆，2026/10/03 長大。" and book.first(state, "tiger") == ""


def test_groups_hold_every_variety_once():
    found = [v.id for group in book.KINDS if group != "all" for v in book.varieties(group)]
    assert sorted(found) == sorted(v.id for v in catalog.VARIETIES)


def test_a_whole_set_is_put_on_and_taken_off():
    state = _state("cream")
    pet, names = state.pets[0], newcomers.SETS[1][1]
    state.unlocked["items"] = list(names)
    for name in names:
        assert model.set_outfit(state, pet, catalog.ITEM_BY_ID[name].slot, name)
    assert set(names) <= set(model.effective_outfit(state, pet, datetime(2026, 12, 1).date()).values())
