"""小蟎活著的樣子：看診中完全安靜、摸和抱的手感、學會的事、說的都是真的、不重複（使用者 2026-12-27）。"""
import json
import random
import re
import types
from collections import Counter
from datetime import date, datetime, timedelta

import pytest

from cmuh_common.desk_pet import acts, catalog, feel, life, life_view, lines, model, nature, poses, poses_play, sprites, trip_book, trips
from cmuh_common.desk_pet import window as w

NOON = datetime(2027, 3, 10, 12, 30)                        # 星期三
DAY = NOON.date()


def pet(**more):
    return model.Pet(**{"id": 1, "name": "豆豆", "stage": catalog.ADULT, "laid_on": "2026-10-01", "hatched_on": "2026-10-03", "nature": "cuddly", **more})


def state(*pets, **more):
    st = model.PetState(pets=list(pets) or [pet()], met_on="2026-10-01", owner="學長")
    st.life.update(more)
    return st


@pytest.fixture
def clock(monkeypatch):
    """假的時鐘：測試自己往前撥，和電腦快慢無關。"""
    at = [1000.0]
    fake = types.SimpleNamespace(monotonic=lambda: at[0])
    monkeypatch.setattr(w, "time", fake)
    monkeypatch.setattr("cmuh_common.desk_pet.toys.time", fake)
    return at


@pytest.fixture
def ctl(tk_root, tmp_path, monkeypatch, clock):
    monkeypatch.setattr(w, "cursor_pos", lambda: None)
    monkeypatch.setattr(w, "work_area", lambda: (0, 0, 1600, 900))
    monkeypatch.setattr(w, "window_top_below", lambda *_a: None)
    made = w.DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: NOON, rng=random.Random(4))
    made.state = state()
    made.state.fortune_seen = f"{DAY}|2"
    model.check_unlocks(made.state, DAY)
    made._sync_views()
    made._timers = dict.fromkeys(("status", "wa", "save", "social"), 1e18)
    made._life_start(clock[0])
    yield made
    made.shutdown()


def run(ctl, clock, secs, idle=1.0, dt=.05):
    """往前走幾秒，回傳這段時間說出口的話。"""
    said, was = [], {v: v._draw_bubble for v in ctl.views.values()}
    for v in was:
        v._draw_bubble = lambda text, v=v: (said.append(text) if text else None, was[v](text))[1]
    ctl.idle_seconds = lambda: idle
    for _ in range(round(secs / dt)):
        clock[0] += dt
        ctl._last_mono = clock[0] - dt
        ctl._tick()
        if ctl._after is not None:
            ctl.root.after_cancel(ctl._after)
            ctl._after = None
    for v in was:
        del v._draw_bubble
    return said


def rub(ctl, clock, secs):
    """游標在牠身上來回，一邊讓時間走。"""
    v = ctl.views[1]
    said = []
    for n in range(round(secs / .1)):
        v._stroked(clock[0], v.x + (30 if n % 6 < 3 else -30) * (n % 3 / 2))
        said += run(ctl, clock, .1)
    return said


# ── 看診中 ──

def test_coming_back_to_the_desk_during_clinic_says_nothing(ctl, clock):
    ctl.quiet = True
    run(ctl, clock, 2)
    ctl._track_away(700.0)
    ctl._track_away(1.0)
    assert not ctl.views[1].bubbles and run(ctl, clock, 4) == []
    ctl.quiet = False                                       # 沒看診就照常
    ctl._track_away(700.0)
    ctl._track_away(1.0)
    assert any("歡迎回來" in text for text, _secs in ctl.views[1].bubbles)


def test_nothing_moves_or_speaks_through_a_whole_clinic(ctl, clock):
    v = ctl.views[1]
    ctl.state.life["joke"]["on"] = False                    # 每個診次問一次的那句另外測
    ctl.state.life["learned"] = [s.id for s in life.SKILLS]
    v.pet.variety = "gold"
    ctl.state.unlock("varieties", "gold")
    ctl.quiet = True
    ctl._show_events([model.Event("unlock", None, "小窩多了一件東西")], unasked=True)
    run(ctl, clock, 6)
    assert v.state == "curl" and not v.animating
    x = v.x
    ctl.cursor = (int(v.x), int(v.y - 30))
    rub(ctl, clock, 3)
    said = run(ctl, clock, 1500, dt=.25)
    assert said == [] and (v.state, v.x) == ("curl", x) and not v.parts and ctl.state.life["strokes"] == 0
    ctl.quiet = False                                       # 看完了才說
    ctl._show_events([], unasked=True)
    assert [text for text, _s in v.bubbles] == ["小窩多了一件東西"]


def test_a_stroke_or_an_act_stops_when_clinic_starts(ctl, clock):
    v = ctl.views[1]
    for begin in (lambda: v.play(acts.MOMENT["tea"]), lambda: rub(ctl, clock, 1.5)):
        ctl.quiet = False
        begin()
        assert v.state in ("act", "stroke")
        ctl.quiet = True
        run(ctl, clock, 5)
        assert v.state == "curl" and v.act is None


# ── 手感 ──

def test_the_spring_squashes_and_comes_to_rest_exactly():
    s = feel.Spring()
    s.kick(-.2)
    seen = []
    for _ in range(90):
        s.step(1 / 60)
        seen.append(s.tall)
    assert min(seen) < .92 and max(seen) > 1.0 and seen[-1] == 1.0 and not s.moving
    slow = feel.Spring()                                    # 慢節奏（一格 0.25 秒）也會停，不會越跳越高
    slow.kick(-.3)
    for _ in range(12):
        slow.step(.25)
        assert .76 <= slow.tall <= 1.2
    assert not slow.moving


def test_being_carried_swings_behind_the_hand():
    s = feel.Swing()
    for _ in range(12):
        s.step(.033, 900)
    assert s.at < -.5                                       # 往右走，身體落在左邊
    for _ in range(90):
        s.step(.033, 0)
    assert abs(s.at) < .1


def test_only_going_back_and_forth_counts_as_stroking():
    s = feel.Stroke()
    assert not any(s.move(n * .03, n * 12) for n in range(20))                   # 只是經過
    s = feel.Stroke()
    way = [0, 15, 30, 45, 30, 15, 0, 15, 30, 45]
    assert [s.move(n * .06, x) for n, x in enumerate(way)][-1]
    s = feel.Stroke()
    assert not any(s.move(n * .06, x % 3) for n, x in enumerate(range(60)))      # 手抖
    assert s.still(60 * .06 + 2)


def test_stroking_is_remembered_counts_as_pats_and_ends(ctl, clock):
    v = ctl.views[1]
    said = rub(ctl, clock, 3.2)
    assert v.state == "stroke" and ctl.state.life["strokes"] == 1 and v.pet.bond > 0
    assert set(said) <= set(lines.TOUCH["cuddly"]["stroke"]) and len(said) == 1  # 一次只說一句
    run(ctl, clock, 2)
    assert v.state == "idle" and ctl.state.stats["pats_total"] >= 1
    run(ctl, clock, 4)
    assert not v.animating


def test_long_stroking_shows_the_belly_only_after_it_has_learned_to(ctl, clock):
    v = ctl.views[1]
    rub(ctl, clock, 6)
    assert v.look().pose == poses.LOAF
    ctl.state.life["learned"] = ["roll"]
    assert v.look().pose == poses_play.BELLY
    v.pet.nature = "shy"
    assert v.look().pose != poses_play.BELLY


def carry(ctl, clock, up, to=0):
    v = ctl.views[1]
    at = types.SimpleNamespace(x=v.w / 2, x_root=v.x + 20, y_root=v.y - 20)
    v._press(at)
    for n in range(1, 21):
        clock[0] += .05
        v._motion(types.SimpleNamespace(x_root=at.x_root + to * n / 20, y_root=at.y_root - up * n / 20))
        run(ctl, clock, .05)
    held = v.look().pose
    run(ctl, clock, .5)
    return v, held


def test_being_lifted_hangs_from_the_hand_and_landing_softly_is_remembered(ctl, clock):
    v, held = carry(ctl, clock, 60, to=500)
    assert held == poses_play.DANGLE and ctl.state.life["lifts"] == 1
    hand = v.drag["samples"][-1]
    assert abs(v.x - hand[1]) < 30 and v.y > hand[2] + 40                        # 掛在手的下面
    v._release(types.SimpleNamespace(x=0))
    run(ctl, clock, 2)
    assert v.state == "idle" and ctl.state.life["soft"] == 1 and ctl.state.life["hard"] == 0
    assert life.spot(ctl.state, 1) == pytest.approx(v.x / 1600, abs=.01)
    ctl.state.life["learned"] = ["limp"]
    assert carry(ctl, clock, 60)[1] == poses_play.LIMP


def test_a_hard_drop_makes_it_ask_for_care_the_next_time_only(ctl, clock):
    v, _held = carry(ctl, clock, 600)
    v._release(types.SimpleNamespace(x=0))
    run(ctl, clock, 6)
    assert ctl.state.life["hard"] == 1 and v.pet.bond >= 0
    v.bubbles.clear()
    carry(ctl, clock, 60)[0]._release(types.SimpleNamespace(x=0))
    run(ctl, clock, 3)
    assert v.reminded
    v.bubbles.clear()
    ctl.lifted(v)
    assert all("放輕" not in text for text, _s in v.bubbles)


def test_next_time_it_starts_where_you_left_it(ctl):
    life.put_down(ctl.state, 1, .25)
    ctl.rebuild()
    assert ctl.views[1].x == pytest.approx(400, abs=2)


# ── 記得、學會 ──

def test_skills_come_one_at_a_time_and_stay():
    st = state(lifts=10, strokes=30, hand_fed=0)
    names = [life.learn(st).id for _ in range(3)]
    assert names == ["lean", "limp", "roll"] and life.learn(st) is None
    again = model.state_from_dict(json.loads(json.dumps(st.to_dict())), DAY, random.Random(1))
    assert again.life == st.life


def test_a_caught_ball_comes_back_once_it_knows_how(ctl, clock):
    v = ctl.views[1]
    for known in (False, True):
        ctl.state.life["learned"] = ["fetch"] if known else []
        ctl.throw_ball(v)
        ctl.ball.held_by, ctl.ball.hold_t = v, 0.0
        run(ctl, clock, 4)
        assert ctl.ball.returned is known
        assert (ctl.ball.held_by is None) is known and v.state != "ball"         # 丟回來以後等你撿，不追
        ctl.remove_ball()


def test_hide_and_seek_ends_without_a_word_when_clinic_starts(ctl, clock):
    v = ctl.views[1]
    ctl.start_hide(v)
    ctl._go_quiet(NOON)
    assert ctl.hide is None and v.hide_depth == 0 and v.state == "idle"
    ctl.HIDE_SECS = 1
    run(ctl, clock, 4)
    assert not v.bubbles and not v.bubble_text


def test_after_clinic_it_offers_a_toy_and_a_click_starts_the_game(ctl, clock):
    v = ctl.views[1]
    ctl._offer_soon()
    assert ctl._offer_at == 0                                                    # 還沒學會
    ctl.state.life["learned"] = ["bring"]
    ctl._offer_soon()
    run(ctl, clock, 10)
    assert v.state == "offer" and v.look().pose == poses.HOLD
    v.offered = "ball"
    ctl.pat(v)
    assert ctl.ball is not None and v.state != "offer"


def test_an_old_or_broken_save_still_opens():
    old = model.state_from_dict({"pets": [{"id": 1, "stage": 5}]}, DAY, random.Random(1))
    assert old.life == life.fresh()
    odd = life.clean({"lifts": "x", "strokes": -4, "sides": [1], "spots": {"1": 9, "2": .5}, "toys": {"ball": 3, "zzz": 1}, "days": {"ball": "昨天"},
                      "said": ["a"], "told": [1], "moments": {"tea": "2027-01-02"}, "learned": ["fetch", "fly"]})
    assert odd["lifts"] == 0 and odd["strokes"] == 0 and odd["sides"] == [0, 0, 0] and odd["spots"] == {"1": 1.0, "2": .5}
    assert odd["toys"] == {"ball": 3} and odd["days"] == {} and odd["said"] == [] and odd["moments"] == {"tea": "2027-01-02"} and odd["learned"] == ["fetch"]


# ── 說的都是真的 ──

def test_with_no_history_it_claims_nothing():
    st = state(pet(name=catalog.NAMES[0]))
    st.met_on = str(DAY)
    st.pets[0].hatched_on = str(DAY)
    assert [f for f in life.facts(st, st.pets[0], NOON) if f.yours] == []


def test_facts_follow_the_records_and_are_told_once():
    st = state(lifts=17, sides=[9, 1, 0], toys={"frisbee": 6})
    told = {f.key: f.line for f in life.facts(st, st.pets[0], NOON)}
    assert told["lifts:0"] == "你抱過我 17 次了，我有在數" and "左邊" in told["side0:0"] and "飛盤" in told["toy:frisbee"]
    rng, said = random.Random(3), []
    for n in range(60):
        said.append(life.fact_line(st, st.pets[0], NOON + timedelta(days=n), rng))
    said = [s for s in said if s]
    assert len(said) == len(set(said))


def test_it_says_you_are_always_gentle_only_when_that_is_true():
    keys = [{f.key for f in life.facts(st, st.pets[0], NOON)} for st in (state(soft=20), state(soft=20, hard=1))]
    assert "soft" in keys[0] and "soft" not in keys[1]


def test_at_most_one_line_about_you_a_day_and_none_when_switched_off(ctl):
    st, rng = ctl.state, random.Random(5)
    st.life.update(lifts=40, strokes=40, sides=[9, 0, 0], toys={"ball": 9})
    yours = {f.line for f in life.facts(st, st.pets[0], NOON) if f.yours}
    told = [life.fact_line(st, st.pets[0], NOON, rng) for _ in range(30)]
    assert len([line for line in told if line in yours]) == 1
    ctl._recall(False)
    assert st.life["sides"] == [0, 0, 0] and st.life["toys"] == {} and st.life["lifts"] == 40
    st.life["told"] = []
    left = {life.fact_line(st, st.pets[0], NOON + timedelta(days=9), rng) for _ in range(30)}
    assert not left & yours


def test_no_line_guesses_about_you_or_touches_on_medicine():
    everything = [*(line for rows in lines.LEVELS.values() for line in rows), *(line for rows in lines.HABIT.values() for line in rows),
                  *(line for rows in lines.TOUCH.values() for some in rows.values() for line in some), *(s.say for a in acts.MOMENTS for s in a.steps if s.say),
                  *lines.MORNING, *lines.NOON, *lines.TEATIME, *lines.EVENING, *lines.LATE, *(line for rows in lines.WEEKDAY.values() for line in rows),
                  *(line for rows in lines.MONTH.values() for line in rows)]
    guess = re.compile("你剛剛|你今天|你昨天|今天很忙|好久|怎麼(這麼|都)|病人|看診|藥|皮膚|診斷|醫院")
    assert [line for line in everything if guess.search(line)] == []
    assert max(map(len, everything)) <= 30 and len(everything) > 420
    supply = [line for rows in (*lines.LEVELS.values(), *lines.HABIT.values()) for line in rows]
    assert len(supply) == len(set(supply))
    assert set(lines.TOUCH) == set(lines.HABIT) == {n.id for n in nature.NATURES} and len({frozenset(t) for t in lines.TOUCH.values()}) == 1


# ── 小動作和小事 ──

def test_every_act_can_be_drawn_and_every_moment_can_happen():
    st = state(sides=[9, 0, 0])
    st.stats["meals_total"] = 40
    st.trips["things"] = {trip_book.THINGS[0].id: "2027-01-05"}
    st.trips["cards"] = {trip_book.CARDS[0].id: "2027-01-05"}
    happened = set()
    for n in range(365):
        at = datetime(2027, 1, 1, 19) + timedelta(days=n)
        for act in acts.MOMENTS:
            words = act.when(acts.Scene(st, st.pets[0], at, 1, 1))
            if words is None:
                continue
            happened.add(act.id)
            for s in act.steps:
                assert "{" not in s.say.format(name="豆豆", owner="學長", legs="8", **words)
                if s.prop:
                    assert sprites.render_rows(acts.prop_rows(s.prop, words)).w
    assert happened | {"guest"} == set(acts.MOMENT) | {"guest"}
    marks = {s.mark for a in (*acts.MOMENTS, *acts.GESTURES) for s in a.steps if s.mark}
    assert marks <= set(catalog.PARTICLES) | set(acts.MARKS)
    for act in (*acts.MOMENTS, *acts.GESTURES, acts.WAVE):
        assert 1.5 <= act.secs <= 13, act.id
        for s in act.steps:
            for stage in (1, 3, catalog.ADULT):
                assert sprites.render(sprites.Look(stage=stage, pose=s.pose, mood=s.mood, frame=s.frame, gaze=s.gaze)).w


def test_natures_choose_differently():
    for kind in nature.BY_ID:
        rng, last, seen = random.Random(1), "", Counter()
        for _ in range(400):
            act = acts.gesture(kind, last, rng)
            assert act.id != last
            last = act.id
            seen[last] += 1
        best = {a.id: a.love.get(kind, a.base) for a in acts.GESTURES}
        assert best[seen.most_common(1)[0][0]] >= 4, kind
    assert max(acts.WALK.values()) <= 1.3


def test_at_most_one_moment_a_day_and_the_same_one_waits_two_months():
    st, rng, last = state(), random.Random(7), {}
    st.life["sides"] = [5, 0, 0]
    for n in range(260):
        at = NOON + timedelta(days=n)
        found = acts.moment(acts.Scene(st, st.pets[0], at), rng)
        if found is None:
            continue
        act = found[0].id
        assert act not in last or (at - last[act]).days >= acts.AGAIN
        last[act] = at
        st.life["moments"][act] = at.date().isoformat()


def test_a_moment_plays_in_place_while_you_are_there_and_only_once_that_day(ctl, clock):
    v = ctl.views[1]
    ctl._plan_moment()
    ctl._moment_at, x = 1.0, v.x
    ctl._timers.update(chat=1e9, gesture=1e9)
    v.t = 5.0
    run(ctl, clock, 3)
    assert v.state == "act" and list(ctl.state.life["moments"].values()) == [str(DAY)]
    run(ctl, clock, 14)
    assert v.state == "idle" and v.x == x
    ctl._life_start(clock[0])
    ctl._plan_moment()
    assert ctl._moment_at < 0


def test_touching_it_ends_the_act(ctl, clock):
    v = ctl.views[1]
    v.play(acts.MOMENT["tea"])
    run(ctl, clock, 1)
    ctl.pat(v, "head")
    assert v.state == "idle" and v.act is None


def test_it_does_not_talk_to_an_empty_room(ctl, clock):
    ctl._timers["chat"] = 0.0
    ctl._timers["gesture"] = 1e9
    ctl._moment_day, ctl._moment_at = str(DAY), -1.0
    assert run(ctl, clock, 5, idle=600.0) == []
    ctl.views[1].state = "idle"
    assert len(run(ctl, clock, 5, idle=1.0)) == 1


def test_eyes_follow_food_and_the_mouth_opens_once_it_has_learned(ctl):
    v = ctl.views[1]
    v.dir = 1
    _half, tall = v.extent()
    ctl.token = types.SimpleNamespace(x=v.x + 30, y=v.y - tall - 40, drag={}, destroy=lambda: None)
    v.gaze_t = 0
    v._watch(.05)
    assert v.gaze == "up" and v.look().mood != "chomp"
    ctl.state.life["learned"] = ["beg"]
    assert v.look().mood == "chomp"
    ctl.token = None


# ── 好幾個月 ──

def test_half_a_year_of_small_talk_hardly_repeats():
    """120 個上班日、一天 8 句：同一句再出現至少隔十天。"""
    for seed, kind in enumerate(("shy", "lively", "sleepy")):
        st, rng = state(pet(nature=kind, bond=90)), random.Random(seed)
        day, when = DAY, {}
        for _ in range(120):
            day += timedelta(days=3 if day.weekday() == 4 else 1)
            for hour in (12, 12, 12, 13, 17, 17, 18, 18):
                line = life.chat_line(st, st.pets[0], datetime(day.year, day.month, day.day, hour, 10), rng)
                assert line and "{" not in line
                assert line not in when or (day - when[line]).days >= 10, line
                when[line] = day
            st.stats["meals_total"] += 2
        assert len(when) > 180


def test_recall_marker_is_shared_with_the_trip_line():
    st = state(lifts=40)
    st.trips["ends"] = [[str(DAY - timedelta(days=n)), 1, "12:40"] for n in range(1, 6)]
    first = trips.memory_line(st, NOON, 1, random.Random(1))
    yours = {f.line for f in life.facts(st, st.pets[0], NOON) if f.yours}
    if first:
        assert not {life.fact_line(st, st.pets[0], NOON, random.Random(n)) for n in range(20)} & yours


def test_a_number_too_big_does_not_lose_the_pet():
    data = json.loads('{"pets": [{"id": 1, "stage": 5, "name": "小蟎"}], "life": {"lifts": 1e999, "strokes": 4, "sides": [1e999, 0, 0], "toys": {"ball": 1e999}, "said": [1e999]}}')
    st = model.state_from_dict(data, DAY, random.Random(1))
    assert st.pets[0].name == "小蟎" and st.life["strokes"] == 4
    assert (st.life["lifts"], st.life["sides"], st.life["toys"], st.life["said"]) == (0, [0, 0, 0], {}, [])


def test_clinic_starts_in_the_middle_of_a_visit_or_a_game(ctl, clock):
    """正走過去找別隻、叼著球：開診就停，不走完、不丟回來、不說話。"""
    v, said = ctl.views[1], []
    ctl._go_quiet(NOON)
    v.walk_to(v.x + 200, then=lambda: said.append("貼貼"))
    x = v.x
    assert run(ctl, clock, 8, dt=.25, idle=60.0) == [] and (v.state, v.x, v.goal, said) == ("curl", x, None, [])
    ctl.quiet, ctl.state.life["learned"] = False, ["fetch"]
    v.state = "idle"
    ctl.throw_ball(v)
    ctl.ball.held_by, ctl.ball.hold_t = v, 1.2
    ctl.blow_bubbles(v)
    ctl._go_quiet(NOON)
    assert ctl.ball is None and not ctl.bubbles
    ctl.throw_ball(v)                                                                       # 看診中自己從選單丟的：陪玩，但不會自己再丟一次
    ctl.ball.held_by, ctl.ball.hold_t = v, 1.4
    v.bubbles.clear()
    ctl._fetch()
    assert ctl.ball.held_by is v and not v.bubbles


def test_one_session_ends_while_another_goes_on(ctl):
    """上午拖到下午還在看：下午看完一節只立牌子，不說話、不跳舞。"""
    v = ctl.views[1]
    v.bubbles.clear()
    ctl.quiet, v.state = True, "curl"
    ctl._session_over(v, "上午診看完了", 1, True)
    assert v._sign and not v.bubbles and v.state == "curl"
    ctl._session_over(v, "上午診看完了", 1, False)
    assert v.bubbles


def test_skill_menu_says_what_it_knows(ctl):
    import tkinter as tk
    menu = tk.Menu(ctl.root, tearoff=0)
    ctl.state.life["learned"] = ["lean"]
    ctl._life_menu(menu)
    assert menu.entrycget(0, "label") == f"牠學會的事（1/{len(life.SKILLS)}）"
    menu.destroy()


def test_the_first_months_dates():
    st = state(pet(hatched_on="2027-02-10"))
    assert any("滿月" in f.line for f in life.facts(st, st.pets[0], NOON))
    assert acts.MOMENT["candle"].when(acts.Scene(st, st.pets[0], NOON)) == {"n": "1"}
    assert life_view.CHAT_SECS[0] >= 600 and isinstance(date.today(), date)


@pytest.mark.parametrize("kind", ("lively", "sleepy", "curious"))
def test_whatever_it_was_doing_it_curls_up_when_clinic_starts(ctl, clock, kind):
    """看診中不走、不追游標、不探頭、不找別隻：沒有人在電腦前（15 秒以上沒動）也一樣。"""
    v = ctl.views[1]
    v.pet.nature = kind
    for state, secs in (("idle", .45), ("idle", 3.4), ("walk", 8.0), ("chase", 4.0), ("peek_go", 0.0)):
        ctl.quiet, v.state, v.t = True, state, secs
        assert run(ctl, clock, 3, dt=.25, idle=60.0) == [] and v.state == "curl", (state, secs)
    x = v.x
    v.state, v.t, v.tease_cd, ctl.state.tease = "idle", 1.4, 0.0, True                      # 剛吃完看診時的一餐
    ctl._cursor_hist = [(clock[0], int(v.x) - 90, int(v.y) - 20), (clock[0], int(v.x) + 90, int(v.y) - 20)] * 3
    ctl._track_cursor(clock[0])
    assert v.state == "idle"
    assert run(ctl, clock, 60, dt=.25, idle=60.0) == [] and (v.state, v.x) == ("curl", x)
