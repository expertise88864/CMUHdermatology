"""每一隻小蟎都不一樣：天生的記號、自己的小秘密、小檔案；有空才拿玩具來找你（使用者 2026-12-30）。"""
from __future__ import annotations

import random
from collections import Counter
from datetime import date, datetime, timedelta

import pytest
from test_pet_life_2026_12_27 import NOON, clock, ctl, pet, run, state  # noqa: F401 — clock、ctl 是 fixture

from cmuh_common.desk_pet import acts, album, birthmarks, catalog, furniture, life, living, model, nature, nest, play_rules, poses, profile, quirks, sprites, traits_art, trip_art, trip_book, trips

DAY = NOON.date()
ANSWERS = ["snack:choco", "bubble", "cushion", "belly", "look", "bell", "scalp", "roll"]


# ── 天生的記號 ──

def test_the_mark_is_kept_for_life_and_old_pets_get_one_too():
    one = pet()
    old = one.to_dict()
    del old["mark"], old["found"]
    again = model.state_from_dict({"pets": [old]}, DAY, random.Random(1)).pets[0]
    assert birthmarks.valid(one.mark) and again.mark == one.mark == birthmarks.pick(1, "2026-10-01") and again.found == {}
    assert model.state_from_dict({"pets": [one.to_dict() | {"mark": "3214"}]}, DAY, random.Random(1)).pets[0].mark == birthmarks.pick(1, "2026-10-01")      # 眼睛沒有第 5 種以後、深淺沒有第 4 種
    kept = model.state_from_dict({"pets": [one.to_dict() | {"mark": "3213"}]}, DAY, random.Random(1)).pets[0]
    assert kept.mark == "3213"


@pytest.mark.parametrize("bad", ["", "9000", "000", "00000", "０000", None, 12, "0a00"])
def test_a_broken_mark_is_not_used(bad):
    assert not birthmarks.valid(bad)


def test_neighbours_of_the_same_kind_look_different():
    marks = [birthmarks.pick(n, "2026-12-01") for n in range(1, 61)]
    assert len(set(marks)) > 50
    drawn = set()
    for mark in marks[:20]:
        sprite = sprites.render(sprites.Look(catalog.ADULT, "cream", mark=mark))
        drawn.add(tuple(sprite.at(x, y) for x in range(sprite.w) for y in range(sprite.h)))
    assert len(drawn) >= 18


@pytest.mark.parametrize("pose", ["", acts.SIT, acts.STAND, acts.LOAF, acts.CURL, acts.BELLY, poses.HOLD])
@pytest.mark.parametrize("variety", [v.id for v in catalog.VARIETIES])
def test_marks_never_cover_the_eyes_or_change_the_outline(variety, pose):
    plain = sprites.render(sprites.Look(catalog.ADULT, variety, pose=pose))
    for mark in ("0000", "1100", "2200", "3300", "4400", "5500", "6000", "7200"):
        marked = sprites.render(sprites.Look(catalog.ADULT, variety, pose=pose, mark=mark))
        assert (marked.w, marked.h) == (plain.w, plain.h)
        for y in range(plain.h):
            for x in range(plain.w):
                assert (plain.at(x, y) is None) == (marked.at(x, y) is None)
                if plain.at(x, y) == "#ffffff" and variety == "cream":           # 眼睛裡的亮點還在
                    assert marked.at(x, y) == "#ffffff"


def test_an_egg_and_an_old_photo_have_no_mark(ctl):  # noqa: F811
    egg = pet(id=2, stage=0, hatched_on="")
    assert ctl.outfit_cache(egg)["mark"] == "" and ctl.outfit_cache(pet())["mark"] == pet().mark
    row = {"key": "a", "day": "2026-12-01", "text": "x", "wall": "skin", "who": [[4, "cream", {"mark": "3213", "hat": "party"}], [4, "cream", {"mark": "壞掉"}], [4, "cream", {}]]}
    who = album.clean([row])[0]["who"]
    assert who[0][2] == {"mark": "3213", "hat": "party"} and who[1][2] == who[2][2] == {}
    assert album.picture(album.clean([row])[0]).size and trip_art.picture(trip_book.CARDS[0].id, (4, "cream", {"mark": "3213"}))


def test_the_desk_pet_wears_its_mark(ctl):  # noqa: F811
    assert ctl.views[1].look().mark == ctl.state.pets[0].mark != ""


def test_busy_coats_only_get_socks():
    for v in catalog.VARIETIES:
        for body in range(len(birthmarks.BODIES)):
            words = birthmarks.words(f"0{body}00", v.id)
            if v.pattern or v.id in traits_art.BODY:
                assert not any(b in words for b in birthmarks.BODIES if b != "襪子")


# ── 小秘密 ──

def test_the_answers_never_change():
    """養了很久的不能突然換口味：清單的內容或順序改了，這裡會先壞。"""
    assert [len(k.options) for k in quirks.KINDS] == [6, 8, 8, 4, 12, 8, 4, 12]
    assert [quirks.of(pet(), k.id) for k in quirks.KINDS] == ANSWERS


def test_every_answer_exists_in_the_program():
    assert set(quirks.KIND["snack"].options) == set(catalog.SNACKS) and all(catalog.FOOD_BY_ID[k].name == n for k, n in quirks.KIND["snack"].options.items())
    assert set(quirks.KIND["toy"].options) <= set(acts.OFFERS) and all(life.TOYS[k] == n for k, n in quirks.KIND["toy"].options.items())
    assert all(furniture.BY_ID[k].name == n and k in living.USES for k, n in quirks.KIND["spot"].options.items())
    assert set(quirks.KIND["sleep"].options) == set(acts.ASLEEP) and set(quirks.KIND["habit"].options) <= set(acts.GESTURE) and set(quirks.KIND["fear"].options) <= set(acts.PROPS)
    assert all(next(p.name for p in trip_book.PLACES if p.id == k) == n for k, n in quirks.KIND["place"].options.items())
    for kind in quirks.KINDS:
        spread = Counter(quirks.of(pet(id=n), kind.id) for n in range(1, 400))
        assert len(spread) == len(kind.options)
        assert all(len(line.format(thing=t)) <= 24 for t in kind.options.values() for line in (kind.said, kind.later))


def test_a_secret_is_told_once_and_saved():
    one = pet()
    assert quirks.find(one, "toy", DAY) and quirks.find(one, "toy", DAY + timedelta(days=1)) == "" and one.found == {"toy": DAY.isoformat()}
    assert quirks.clean({"toy": "2026-12-30", "zzz": "2026-12-30", "snack": "昨天", "spot": 3}) == {"toy": "2026-12-30"} and quirks.clean([1]) == {}
    st = state(one)
    assert any(f.key == "quirk1:toy" for f in life.facts(st, one, NOON)) and not any(f.key == "quirk1:snack" for f in life.facts(st, one, NOON))


def test_all_flavours_come_round_in_two_days():
    day = datetime(2026, 12, 30, 9)
    assert {quirks.served(day + timedelta(days=d), slot) for d in range(2) for slot in range(3)} == set(quirks.FLAVOURS)


def test_a_snack_of_the_favourite_flavour_is_noticed(ctl, monkeypatch):  # noqa: F811
    v = ctl.views[1]
    monkeypatch.setattr(model, "snack_status", lambda *_a: (True, ""))
    monkeypatch.setattr(quirks, "served", lambda *_a: next(f for f in quirks.FLAVOURS if f != quirks.of(v.pet, "snack")))
    ctl.snack()
    assert "snack" not in v.pet.found and v.food["kind"] != quirks.of(v.pet, "snack")
    monkeypatch.setattr(quirks, "served", lambda *_a: quirks.of(v.pet, "snack"))
    ctl.snack()
    assert v.pet.found["snack"] == DAY.isoformat()


def test_it_sleeps_in_its_own_way(ctl):  # noqa: F811
    v = ctl.views[1]
    ctl.toggle_sleep(v)
    assert v.look().pose == acts.ASLEEP[quirks.of(v.pet, "sleep")] and v.look().mood == "sleep" and "sleep" in v.pet.found


def test_toys_habits_and_fears_are_found_by_watching(ctl, clock):  # noqa: F811
    v = ctl.views[1]
    v.pet.laid_on = next(d for n in range(200) if quirks.of(pet(laid_on=(d := str(date(2026, 1, 1) + timedelta(days=n)))), "toy") == "bubble")
    ctl.blow_bubbles(v)
    assert "toy" in v.pet.found
    ctl._here, ctl.rng = True, random.Random(1)
    ctl.rng.random = lambda: quirks.FEAR_ODDS / 2
    ctl._gesture(v)
    assert v.act.id == "startled" and "fear" in v.pet.found
    v.act, v.state, v.last_act = None, "idle", ""
    ctl.rng.random = lambda: quirks.FEAR_ODDS + .01
    ctl._gesture(v)
    assert v.act.id == quirks.of(v.pet, "habit") and "habit" in v.pet.found


def test_nothing_is_found_while_nobody_is_there(ctl):  # noqa: F811
    v = ctl.views[1]
    ctl._here = False
    for odds in (quirks.FEAR_ODDS / 2, quirks.FEAR_ODDS + .01):
        ctl.rng.random = lambda odds=odds: odds
        v.act, v.state, v.last_act = None, "idle", ""
        ctl._gesture(v)
    assert v.pet.found == {}


def test_it_goes_to_its_own_corner_and_place_more_often():
    items = [["rug", 0, 0], ["cushion", 0, 0], ["bed", 0, 0], ["plant", 0, 0]]
    picks = Counter(living.choose(items, (), "curious", furniture.DAY, random.Random(n), "plant") for n in range(600))
    assert picks["plant"] > 2 * max(picks[k] for k in ("rug", "cushion", "bed"))

    def went(fond: str) -> int:
        st, n = state(), 0
        for seed in range(400):
            st.trips = trips.fresh() | {"count": 40, "away": "x"}
            n += trips.come_back(st, "lively", DAY, random.Random(seed), fond).place == "ear"
        return n
    assert went("ear") > went("") * 1.15


def test_the_profile_shows_what_is_known_and_how_to_learn_the_rest(ctl, tk_root):  # noqa: F811
    v = ctl.views[1]
    quirks.find(v.pet, "spot", DAY)
    rows = {name: (words, known) for name, words, known in profile.rows(v.pet, DAY)}
    assert rows["小窩裡最愛的位子"][1] and quirks.text(v.pet, "spot") in rows["小窩裡最愛的位子"][0]
    assert not rows["有點怕"][1] and quirks.text(v.pet, "fear") not in rows["有點怕"][0]
    ctl.open_profile(1)
    tk_root.update_idletasks()
    ctl._dialogs[-1].destroy()


# ── 有空才來找你 ──

def test_it_comes_once_in_each_free_period(ctl, clock):  # noqa: F811
    v = ctl.views[1]
    ctl.state.life["learned"] = ["bring"]
    ctl._offer_soon()
    run(ctl, clock, 9)
    assert v.state == "offer" and ctl.state.life["play"]["offered"]
    ctl.wake_fast()
    v.state, v.t = "idle", 1.0
    ctl._calm = 9999.0
    ctl._offer_soon()
    assert ctl._offer_at == 0


def test_it_can_be_told_not_to_come(ctl):  # noqa: F811
    ctl.state.life["learned"] = ["bring"]
    ctl._offer_soon()
    ctl.set_offers(False)
    assert ctl._offer_at == 0
    ctl._offer_soon()
    assert ctl._offer_at == 0 and life.clean(ctl.state.life)["play"]["offer"] is False


def test_it_looks_first_and_plays_alone_when_you_are_busy(ctl, clock):  # noqa: F811
    assert acts.asking(.1)[3] == "you" and acts.asking(1.2)[3] == "back" and acts.asking(2.5)[0] == poses.HOLD
    assert not any(acts.asking(s / 4)[1] == "sad" for s in range(320))
    v = ctl.views[1]
    v.state, v.t, v.offered = "offer", .2, "cups"
    run(ctl, clock, .5)
    assert v.state == "act" and v.act.id == "alone"
    assert all(step.mood != "sad" and not step.say for step in v.act.steps)


@pytest.mark.parametrize("toy", list(acts.OFFERS))
def test_every_toy_it_can_bring_can_be_played(ctl, toy):  # noqa: F811
    v = ctl.views[1]
    v.state, v.t, v.offered = "offer", 60.0, toy
    ctl.pat(v)
    assert v.state != "offer" and ctl.state.life["toys"].get(toy) == 1
    ctl.end_game()


# ── 名字、輪班、紀錄 ──

def test_there_are_many_names_and_the_first_ones_stay():
    assert len(set(catalog.NAMES)) == 150 and all(1 <= len(n) <= model.NAME_MAX for n in catalog.NAMES)
    assert catalog.NAMES[:4] == ("小蟎", "豆豆", "阿蟎", "米粒")


def test_the_whole_family_takes_turns_in_the_nest():
    st = state()
    st.family = [pet(id=n, stage=0 if n == 9 else 4) for n in range(2, 10)]
    seen = {p.id for d in range(8) for p in nest.resting(st, DAY + timedelta(days=d))}
    assert seen == set(range(2, 9)) and all(len(nest.resting(st, DAY + timedelta(days=d))) == 3 for d in range(8))
    st.family = st.family[:2]
    assert nest.resting(st, DAY) == st.family


def test_the_menu_shows_the_best_so_far():
    play = play_rules.fresh()
    assert [play_rules.menu_name(play, k) for k in play_rules.GAMES] == list(play_rules.GAMES.values())
    play |= {"cups": 6, "stack": 11, "tug": 3}
    assert play_rules.menu_name(play, "cups") == "猜杯子（猜到第 6 級）" and play_rules.menu_name(play, "tug") == "拔河（贏過 3 次）"
    assert play_rules.clean({"tug": -2, "offer": False, "offered": 5}) == play_rules.fresh() | {"offer": False, "offered": "5"}


def test_natures_are_untouched():
    assert pet(nature="").nature == nature.pick(1, "2026-10-01")


def test_things_held_in_the_paws_never_replace_each_other():
    """猜杯子的杯子以前蓋掉了「喝茶」的茶杯。"""
    from cmuh_common.desk_pet import acts, play_art
    assert acts.PROPS["cup"][0] == ".Z..Z.." and acts.PROPS["cups"] == play_art.CUP
    assert all(prop in acts.PROPS for prop in acts.OFFERS.values())
