"""小蟎之間的交情、誰顧蛋、像誰、家族樹（使用者 2026-12-30）。"""
import json
import random
from datetime import date, timedelta

import pytest

from cmuh_common.desk_pet import album, birthmarks, catalog, duets, friends, kin, life, model, pair_view, profile, rooms, tricks
from cmuh_common.desk_pet import kin_view as V
from cmuh_common.desk_pet import window as W
from test_pet_games_2026_12_28 import DAY, clock, ctl, pet, run  # noqa: F401 — 同一套準備


def mite(n, stage=catalog.ADULT, **k):
    return model.Pet(id=n, name=catalog.NAMES[n], stage=stage, laid_on=f"2026-11-{n:02d}", hatched_on="2026-11-20" if stage else "", **k)


def home(*pets, family=()):
    return model.PetState(pets=list(pets), family=list(family), met_on="2026-10-01", next_id=50)


def reload(state):
    return model.state_from_dict(json.loads(json.dumps(state.to_dict())), DAY, random.Random(1))


# ── 交情 ──────────────────────────────────────────────────────────────

def test_what_a_pair_does_most_decides_what_they_become():
    for scene, kind in (("chase", "play"), ("nap", "nap"), ("teach", "teach"), ("race", "rival")):
        a, b = mite(1), mite(2)
        st = home(a, b)
        said = [friends.met(st, a, b, "greet" if n % 3 == 0 else scene, DAY + timedelta(n)) for n in range(friends.OLD)]
        assert said.count("new") == said.count("old") == 1 and said[friends.CLOSE - 1] == "new" and said[-1] == "old"
        assert friends.between(st, b, a)["kind"] == kind and friends.title(st, a, b)
        assert friends.title(st, a, b).endswith(friends.KIND[kind].name) or kind == "teach"


def test_only_greeting_never_makes_a_pair_and_one_day_is_not_enough():
    a, b = mite(1), mite(2)
    st = home(a, b)
    assert friends.title(st, a, b) == "" and st.life["pals"] == {}
    assert not any(friends.met(st, a, b, "greet", DAY + timedelta(n)) for n in range(30)) and not friends.between(st, a, b)["kind"]
    assert friends.met(st, a, b, "nap", DAY + timedelta(40)) == "new"          # 一做就有了
    c = mite(3)
    st.pets.append(c)
    assert not any(friends.met(st, a, c, "chase", DAY) for _ in range(50))
    assert friends.between(st, a, c)["n"] == friends.A_DAY and friends.between(st, a, c)["did"] == {"chase": 50}


def test_partners_do_their_own_thing_more_often_but_not_twice_in_a_row():
    a, b = mite(1, nature="shy"), mite(2, nature="glutton")
    st = home(a, b)

    def share(kind):
        st.life["pals"] = {"1-2": friends._new() | {"n": 20, "kind": kind}}
        rng, last, seen = random.Random(3), "", []
        for _ in range(3000):
            now = friends.choose(st, a, b, last, rng)
            assert now != last and now != "teach"                              # 誰都還不會
            seen.append(now)
            last = now
        return sum(friends.SCENE[s].kind == "rival" for s in seen) / len(seen)
    assert share("rival") > 2 * share("")


def test_a_teacher_only_teaches_what_the_other_can_learn():
    a, b = mite(1, tricks={"stand": 9, "walk": 9, "belly": 9}), mite(2)
    st = home(a, b)
    assert friends.lesson(a, b) == "stand" and friends.lesson(b, a) == ""       # 還不會站，不能學兩腳走
    while not friends.taught(st, a, b, "stand"):
        pass
    assert tricks.knows(b, "stand") and friends.lesson(a, b) == "walk"
    friends.met(st, a, b, "teach", DAY)
    st.life["pals"]["1-2"]["kind"] = "teach"
    assert (friends.title(st, b, a), friends.title(st, a, b)) == ("師父", "徒弟")
    told = [f.line for f in life.facts(st, b, W.datetime(2027, 1, 5, 12, 0))]
    assert f"「站起來」是{a.name}教我的" in told


def test_saved_friendships_come_back_and_broken_ones_are_left_out():
    a, b = mite(1), mite(2)
    st = home(a, b)
    for n in range(12):
        friends.met(st, a, b, "race", DAY + timedelta(n))
    friends.won(st, a, b)
    friends.taught(st, a, b, "nod")
    good = json.loads(json.dumps(st.life["pals"]))
    assert reload(st).life["pals"] == st.life["pals"] == friends.clean(good)
    row = good["1-2"]
    for bad in ({"2-1": row}, {"1": row}, {"0-2": row}, {"1-2": []}, {"1-2": {**row, "n": "x"}}, {"1-2": {**row, "day": "?"}}, {"1-2": {**row, "won": {"1": "?"}}}, [], None, "x"):
        assert friends.clean(bad) == {}
    odd = friends.clean({"1-2": {**row, "kind": "enemy", "did": {"fight": 3, "nap": 2}, "won": {"9": 4, "1": 2}, "taught": {"2:fly": 1, "2:nod": 9}}})["1-2"]
    assert odd["kind"] == "" and odd["did"] == {"nap": 2} and odd["won"] == {"1": 2} and odd["taught"] == {}
    assert friends.pals(home(a), a) == []                                       # 另一隻不在了


# ── 一起演 ────────────────────────────────────────────────────────────

def test_every_scene_has_two_parts_of_the_same_length():
    for scene in friends.SCENES:
        if scene.id in ("chase", "race"):
            continue
        for trick in tricks.TRICKS if scene.id == "teach" else ("",):
            duet = duets.build(scene.id, ("一", "二"), ("三", "四"), trick, random.Random(2))
            one, two = (sum(s.secs for s in act.steps) for act in (duet.first, duet.second))
            assert abs(one - two) <= 1.0 and 1.5 <= one <= 13, scene.id
            assert "一" in {s.say for s in (*duet.first.steps, *duet.second.steps)}
    d = duets
    said = [line for rows in (*d.WORDS.values(), d.STARE_END) for pair in rows for line in pair if line]
    said += [*d.TEACH, *d.TRIED, *d.GOOD, *d.DONE, *d.WARM, *d.RACE, *d.WON, *d.LOST]
    assert max(map(len, said)) <= 18 and not any(w in line for line in said for w in ("病", "藥", "看診", "輸了"))


@pytest.fixture
def pair(ctl):  # noqa: F811
    a, b = mite(1, nature="lively", tricks={"wave": 9}), mite(2, nature="sleepy")
    ctl.state = home(a, b)
    ctl.state.fortune_seen = "x"
    ctl._sync_views()
    va, vb = ctl.views[1], ctl.views[2]
    for v, x in ((va, 500.0), (vb, 600.0)):
        v.x, v.state, v.t, v.social_cd = x, "idle", 99, 0.0
    return ctl, va, vb


def _play(ctl, clock, va, vb, secs=16.0):  # noqa: F811
    """只推這兩隻；沒有人在用電腦。"""
    ctl.user_away = True
    for _ in range(round(secs * 20)):
        for v in (va, vb):
            v.step(.05, 0.0)


@pytest.mark.parametrize("scene", [s.id for s in friends.SCENES])
def test_each_scene_plays_to_the_end_and_is_remembered(pair, clock, scene):  # noqa: F811
    ctl_, va, vb = pair  # noqa: F841
    ctl_._perform(va, vb, scene)
    _play(ctl_, clock, va, vb)
    row = friends.between(ctl_.state, va.pet, vb.pet)
    assert row["did"] == {scene: 1} and row["n"] == 1 and va.goal is None and vb.goal is None
    assert scene != "teach" or vb.pet.tricks == {"wave": 1}
    assert scene != "race" or sum(row["won"].values()) == 1


def test_an_interrupted_scene_does_not_count(pair, clock):  # noqa: F811
    ctl_, va, vb = pair
    ctl_._perform(va, vb, "greet")
    ctl_.quiet = True
    _play(ctl_, clock, va, vb, 4)
    assert ctl_.state.life["pals"] == {}


def _gone(ctl_, v):
    """送回家族：畫面真的收掉了。"""
    ctl_.state.pets.remove(v.pet)
    ctl_.state.family.append(v.pet)
    ctl_._sync_views()
    assert v.pet.id not in ctl_.views


def _held(_ctl, v):
    v.state, v.act, v.goal = "drag", None, None


def _put_elsewhere(_ctl, v):
    v.state, v.act, v.goal, v.t, v.x = "idle", None, None, 99, v.x + 700


def _on_a_window(_ctl, v):
    v.state, v.act, v.goal, v.t, v.surface, v.y = "idle", None, None, 99, 77, v.y - 300


@pytest.mark.parametrize("what", [_gone, _held, _put_elsewhere, _on_a_window])
@pytest.mark.parametrize("who", [0, 1])
@pytest.mark.parametrize("scene", [s.id for s in friends.SCENES])
def test_a_scene_that_loses_one_of_the_two_does_not_count(pair, clock, scene, who, what):  # noqa: F811
    ctl_, *both = pair
    before = json.dumps(ctl_.state.life["pals"])
    ctl_._perform(*both, scene)
    _play(ctl_, clock, *both, .6)
    what(ctl_, both[who])
    ctl_.user_away = True
    for _ in range(400):
        for v in ctl_.views.values():
            if v.state != "drag":
                v.step(.05, 0.0)
    assert json.dumps(ctl_.state.life["pals"]) == before and both[1].pet.tricks == {}


@pytest.mark.parametrize("start", ["_seek", "_mind_egg"])
def test_walking_to_one_who_went_home_does_nothing(pair, clock, monkeypatch, start):  # noqa: F811
    ctl_, va, vb = pair
    vb.x, done = 1200.0, []
    monkeypatch.setattr(ctl_, "_interact", lambda *a, **k: done.append(a))
    if start == "_seek":
        ctl_._seek(va, vb)
        walker, other = vb, va
    else:
        vb.pet.stage = 0
        ctl_._mind_egg(va, vb, False)
        walker, other = va, vb
    assert walker.state == "goto"
    _gone(ctl_, other)
    ctl_.user_away = True
    while walker.state == "goto":
        walker.step(.05, 0.0)
    assert not done and not walker.bubbles and walker.state == "idle"


def test_nobody_starts_or_counts_anything_while_a_game_is_open(pair, clock, monkeypatch):  # noqa: F811
    ctl_, va, vb = pair
    done = []
    ctl_._perform(va, vb, "greet")
    ctl_.game = object()                                                        # 演到一半，第三隻開始玩遊戲
    _play(ctl_, clock, va, vb)
    assert ctl_.state.life["pals"] == {}
    for v, x in ((va, 500.0), (vb, 600.0)):
        v.x, v.state, v.t, v.social_cd = x, "idle", 99, 0.0
        v.bubbles.clear()
    monkeypatch.setattr(ctl_, "_interact", lambda *a, **k: done.append(a))
    ctl_._social()
    ctl_._beside(va)
    assert not done
    ctl_.game = None
    ctl_._beside(va)
    va.social_cd = vb.social_cd = 0.0
    ctl_._social()
    assert len(done) == 2


def test_no_part_of_the_controller_hides_a_method_of_another():
    """控制器由好幾個類別拼起來：名字一樣，後面那個就會被蓋掉。"""
    seen = {}
    for part in W.DeskPetController.__mro__[:-1]:
        for name, what in vars(part).items():
            if callable(what) and not name.startswith("__"):
                seen.setdefault(name, []).append(part.__name__)
    meant = {"_come_home", "_gesture", "_recall", "_take_offer", "open_dex"}      # 故意接手的
    assert {name: parts for name, parts in seen.items() if len(parts) > 1 and name not in meant} == {}


def test_two_eggs_side_by_side_do_nothing(pair, monkeypatch):
    ctl_, va, vb = pair
    done = []
    monkeypatch.setattr(ctl_, "_interact", lambda *a, **k: done.append(a))
    va.pet.stage = vb.pet.stage = 0
    ctl_._beside(va)
    assert not done
    vb.pet.stage = catalog.ADULT
    ctl_._beside(va)
    assert len(done) == 1


def test_putting_two_together_starts_something_that_needs_no_walking(pair, monkeypatch):
    ctl_, va, vb = pair
    done = []
    monkeypatch.setattr(ctl_, "_perform", lambda a, b, scene, still=False: done.append((a, b, scene, still)))
    ctl_.user_away = False
    for _ in range(80):
        ctl_._beside(vb)
    assert {(a, b, still) for a, b, _s, still in done} == {(vb, va, True)} and not {"chase", "race"} & {d[2] for d in done}
    ctl_.quiet = True
    ctl_._beside(vb)
    ctl_.quiet, vb.x = False, 1500.0
    ctl_._beside(vb)
    assert len(done) == 80


def test_nap_partners_go_to_each_other_before_sleeping(pair, clock):  # noqa: F811
    ctl_, va, vb = pair
    vb.x = 1100.0
    assert not ctl_.tuck_in(va) and not ctl_.tuck_in(vb)                        # 還不是搭檔
    va.tucked = vb.tucked = False
    ctl_.state.life["pals"] = {"1-2": friends._new() | {"n": 12, "kind": "nap"}}
    assert not ctl_.tuck_in(va) and ctl_.tuck_in(vb) and vb.state == "goto"
    va.state = "sleep"
    ctl_.user_away = False                                                      # 閒置滿 30 分鐘才睡，那時已經不是「暫時離開」
    while vb.state == "goto":                                                   # 走到了就停，之後會自己散步
        for v in (va, vb):
            v.step(.05, 0.0)
    assert abs(va.x - vb.x) <= (va.extent()[0] + vb.extent()[0]) * duets.NEAR + 6 and not ctl_.tuck_in(vb)


def test_far_apart_one_walks_over_to_the_other(pair, clock, monkeypatch):  # noqa: F811
    ctl_, va, vb = pair
    vb.x = 1200.0
    done = []
    monkeypatch.setattr(ctl_, "_interact", lambda a, b, still=False: done.append(abs(a.x - b.x)))
    monkeypatch.setattr(ctl_.rng, "random", lambda: .5)
    ctl_._social()
    assert va.state == vb.state == "idle" and not done                          # 不是每一秒都去找
    monkeypatch.setattr(ctl_.rng, "random", lambda: 0.0)
    ctl_._social()
    assert {va.state, vb.state} == {"idle", "goto"} and va.social_cd > 60
    _play(ctl_, clock, va, vb, 60)
    assert len(done) == 1 and done[0] < 200


def test_becoming_partners_is_said_once_and_kept_in_the_album(pair):
    ctl_, va, vb = pair
    ctl_.state.life["pals"] = {"1-2": friends._new() | {"n": friends.CLOSE - 1, "did": {"nap": 8}}}
    ctl_._met(va, vb, "nap")
    photo = [p for p in ctl_.state.album if p["key"].startswith("pals:")]
    assert [p["text"] for p in photo] == [f"{va.pet.name}和{vb.pet.name}變成午睡搭檔"] and len(photo[0]["who"]) == 2
    assert album.picture(photo[0]).size and vb.pet.name in (va.bubble_text or str(va.bubbles))
    ctl_._met(va, vb, "nap")
    assert len([p for p in ctl_.state.album if p["key"].startswith("pals:")]) == 1


# ── 誰顧大的 ──────────────────────────────────────────────────────────

def test_a_new_egg_is_kept_by_the_layer_and_its_best_friend():
    a, b, c = mite(1), mite(2), mite(3)
    st = home(a, b, c)
    assert kin.volunteers(st, a) == [1]
    friends.met(st, a, c, "nap", DAY)
    assert kin.volunteers(st, a) == [1, 3]
    a.adult_meals = catalog.LAY_EVERY - 1
    model._grow(st, a, DAY, random.Random(2))
    assert st.family[-1].kin == [1, 3] and reload(st).family[-1].kin == [1, 3]


def test_you_choose_one_or_two_grown_ones_until_it_hatches():
    a, b, small, egg = mite(1), mite(2), mite(3, 2), mite(4, 0)
    st = home(a, small, egg, family=[b])
    assert [p.id for p in kin.able(st)] == [1, 2]
    assert not kin.ask(st, egg, []) and not kin.ask(st, egg, [3, 4, 99]) and egg.kin == []
    assert kin.ask(st, egg, [2, 2, 1, 3]) and egg.kin == [2, 1]
    egg.stage = 1
    assert not kin.ask(st, egg, [1]) and egg.kin == [2, 1]


def test_marks_come_from_the_keepers_but_nobody_is_a_copy():
    a, b = mite(1, mark="0000"), mite(2, mark="1111")
    same = own = 0
    for n in range(3, 1203):
        baby = model.Pet(id=n, name="x", stage=1, laid_on=(date(2026, 1, 1) + timedelta(n)).isoformat(), kin=[1, 2])
        st = home(a, b, baby)
        kin.settle(st, baby)
        first = baby.mark
        kin.settle(st, baby)
        assert baby.mark == first and birthmarks.valid(first) and first not in ("0000", "1111")
        same += sum(c in "01" for c in first)
        own += 4
    assert .75 < same / own < .97
    alone = mite(5, 1, kin=[])
    before = alone.mark
    kin.settle(home(a, alone), alone)
    assert alone.mark == before == birthmarks.pick(alone.id, alone.laid_on)


def test_hatching_says_who_it_looks_like_and_the_photo_has_the_keepers():
    a, b, egg = mite(1, mark="2222"), mite(2, mark="3333"), mite(3, 0, kin=[1, 2])
    st = home(a, b, egg)
    egg.growth = catalog.STAGES[0].need - 1
    event = model._grow(st, egg, DAY, random.Random(1))[0]
    assert egg.stage == 1 and kin.story(st, egg) == f"第二代，{a.name}和{b.name}顧大的"
    like = [(text, who) for text, who in kin.likeness(st, egg) if who]
    assert event.text == (f"孵出來了！{like[0][0]}像{like[0][1]}" if like else "孵出來了！")
    names = {p.name: p for p in (a, b)}
    assert all(text in birthmarks.features(names[who].mark, names[who].variety) for text, who in like)
    st.album = [album._photo("meet", "2026-10-01", "第一次見面", [album._pose(a, stage=0)])]
    album.keep(st, DAY, [event], model.effective_outfit)
    assert next(len(p["who"]) for p in st.album if p["key"] == "grow:3:1") == 3
    assert any(line.endswith("顧的") for line in (f.line for f in life.facts(st, egg, W.datetime(2027, 1, 5, 12, 0))))


def test_generations_follow_the_longest_line_and_a_broken_save_does_not_hang():
    a, b, c, d = mite(1), mite(2, kin=[1]), mite(3, kin=[2, 1]), mite(4, kin=[3])
    st = home(a, b, c, family=[d])
    assert [kin.generation(st, p) for p in (a, b, c, d)] == [1, 2, 3, 4]
    assert kin.elders(st, c) == [a] and kin.children(st, a) == [b, c]
    a.kin = [4]                                                                 # 繞一圈
    assert 1 <= kin.generation(st, a) <= 60 and kin.looks_like(st, a) is not None
    assert [kin.ordinal(n) for n in (1, 10, 12, 20, 34)] == ["第一代", "第十代", "第十二代", "第二十代", "第三十四代"]
    for bad in ([4, "2", True, -1, 5, 5, 6], ):
        assert kin.clean(bad, 4) == [5, 6]
    assert kin.clean("12", 1) == kin.clean(None, 1) == []


# ── 視窗 ──────────────────────────────────────────────────────────────

def _texts(widget):
    for child in widget.winfo_children():
        if child.winfo_class() in ("TLabel", "TButton"):
            yield str(child.cget("text"))
        yield from _texts(child)


def test_the_tree_shows_one_pet_at_a_time_and_moves_when_you_click(pair):
    ctl_, va, vb = pair
    va.pet.kin, kids = [2], [mite(n, 1, kin=[1]) for n in range(5, 13)]
    ctl_.state.family = kids
    tree = V.TreeWindow(ctl_, 1)
    try:
        tree.win.update()
        shown = {t for i in tree.canvas.find_all() for t in tree.canvas.gettags(i) if t.startswith("pet")}
        assert {"pet1", "pet2", "pet12"} <= shown and "pet5" not in shown and "顧大了 8 隻" in tree.story.cget("text")
        assert any("更早還有" in tree.canvas.itemcget(i, "text") for i in tree.canvas.find_all() if tree.canvas.type(i) == "text")
        tree.look(12)
        assert tree.shown == 12 and catalog.NAMES[12] in tree.name.cget("text") and "第三代" in tree.story.cget("text")
        tree.look(999)
        assert tree.shown == 1
    finally:
        tree.win.destroy()


def test_choosing_keepers_keeps_the_last_two(pair):
    ctl_, _va, _vb = pair
    ctl_.state.pets.append(egg := mite(3, 0, kin=[1]))
    ctl_.state.family = [mite(4)]
    ctl_._sync_views()
    window = V.KeeperWindow(ctl_, 3)
    assert set(window.marks) == {1, 2, 4} and window.picked == [1] and "可能會有" in window.maybe.cget("text")
    for n in (2, 4):
        window.marks[n].set(True)
        window._pick(n)
    assert window.picked == [2, 4] and not window.marks[1].get()
    for n in (2, 4):
        window.marks[n].set(False)
        window._pick(n)
    assert str(window.ok.cget("state")) == "disabled"
    window.marks[4].set(True)
    window._pick(4)
    window._done()
    assert egg.kin == [4] and not window.win.winfo_exists()


def test_profile_and_family_page_lead_to_the_tree(pair):
    ctl_, va, vb = pair
    friends.met(ctl_.state, va.pet, vb.pet, "nap", DAY)
    rows = {name: text for name, text, _k in profile.rows(va.pet, DAY, ctl_.state)}
    assert rows["家人"] == "第一代" and rows["朋友"] == f"{vb.pet.name}（剛認識，1 次）"
    ctl_.state.family = [mite(4, 0)]
    dex = rooms.DexDialog(ctl_, "family")
    try:
        words = list(_texts(dex.family.body))
        assert words.count("家族樹") == 2 and words.count("誰來顧") == 1
    finally:
        dex.win.destroy()


def test_a_keeper_sits_with_its_egg_and_others_just_pat_it(pair):
    ctl_, va, vb = pair
    ctl_.state.pets.append(mite(3, 0, kin=[1]))
    ctl_._sync_views()
    egg = ctl_.views[3]
    egg.x, egg.y = 550.0, va.y
    for big, acts_ in ((va, True), (vb, False)):
        ctl_._interact(big, egg, still=True)
        assert (big.state == "act") is acts_
    assert pair_view.SOCIAL_SECS[0] >= 120
