"""每個診次問一次要不要聽笑話，按「聽」才講（使用者 2026-12-28）。"""
from __future__ import annotations

import os
import random
import re
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common.desk_pet import catalog, jokes, life, life_view, model, riddles
from cmuh_common.desk_pet import window as W
from cmuh_common.floating_clinic import RoomStatus

MORNING = datetime(2027, 3, 10, 9, 0)                       # 星期三


def room(slot="上午", **more):
    return RoomStatus(**{"room": "101", "slot": slot, "doctor": "王醫師", "fetched": True, "light": "5", **more})


@pytest.fixture(autouse=True)
def only_jokes(monkeypatch):
    """問的是笑話還是謎題本來是隨機的；猜謎的測試自己改。"""
    monkeypatch.setattr(life_view, "RIDDLE_ODDS", 0.0)


@pytest.fixture
def ctl(tk_root, tmp_path, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(W, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(W, "window_top_below", lambda *_a: None)
    monkeypatch.setattr(W, "free_edges", lambda _wa: (True, True))
    monkeypatch.setattr(W, "work_area", lambda: (0, 0, 1920, 1040))
    box = SimpleNamespace(now=MORNING, rooms=[room()], idle=1.0)
    made = W.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: list(box.rooms), now=lambda: box.now, rng=random.Random(5))
    made.state.pets[:] = [model.Pet(id=1, name="豆豆", stage=catalog.ADULT, hatched_on="2026-10-03"), model.Pet(id=2, name="阿蟎", stage=catalog.ADULT, hatched_on="2026-10-03")]
    made.state.fortune_seen = f"{MORNING.date()}|2"
    made.idle_seconds = lambda: box.idle
    made.set_enabled(True)
    made.box, made.clock = box, clock
    made.state.life["tale"]["day"] = MORNING.date().isoformat()
    yield made
    made.shutdown()


def drawn(ctl, minutes, step=.25):
    """往前走幾分鐘，回傳畫出來的泡泡。"""
    out = []
    for v in ctl.views.values():
        real = type(v)._draw_bubble
        v._draw_bubble = lambda text, v=v, real=real: (out.append((v, text)) if text else None, real(v, text))[1]
    for _ in range(round(minutes * 60 / step)):
        ctl.clock[0] += step
        ctl.box.now += timedelta(seconds=step)
        ctl._tick()
        if ctl._after is not None:
            ctl.root.after_cancel(ctl._after)
            ctl._after = None
    for v in ctl.views.values():
        del v._draw_bubble
    return out


def asked(rows):
    return [v for v, text in rows if text == v.asked]


def until_asked(ctl, limit=60):
    for _ in range(limit * 4):
        if rows := asked(drawn(ctl, .25)):
            return rows[0]
    raise AssertionError("沒有問")


def button(v, what):
    what = {True: "yes", False: "no"}.get(what, what)
    left, top, right, bottom, _what = next(a for a in v.answers if a[4] == what)
    return SimpleNamespace(x_root=500, y_root=500, x=(left + right) / 2, y=(top + bottom) / 2)


def click(v, e):
    v._press(e)
    v._release(e)


def press(v, yes):
    click(v, button(v, yes))


def on_sign(v):
    left, top, right, bottom = v.cv.bbox(v._joke_items[1])
    return SimpleNamespace(x_root=500, y_root=500, x=(left + right) / 2, y=(top + bottom) / 2)


def on_pet(v):
    return SimpleNamespace(x_root=500, y_root=500, x=v.w / 2, y=v.h - 8)


def signs(ctl):
    return [v for v in ctl.views.values() if v._joke_items]


def told(ctl):
    return len(ctl.state.life["joke"]["said"])


def test_the_book_of_jokes_is_fit_for_a_clinic_screen():
    every = [line for joke in jokes.JOKES for line in joke]
    assert len(jokes.JOKES) == len({j[0] for j in jokes.JOKES}) >= 100 and all(2 <= len(j) <= 6 for j in jokes.JOKES)
    assert max(map(len, every)) <= 26
    rude = re.compile("病人|生病|看診|癌|藥|胖子|醜|白痴|自殺|屎|禿")
    assert [line for line in every if rude.search(line)] == []


def test_every_joke_and_riddle_comes_from_somewhere():
    """使用者 2026-12-29：自己編的不好笑，只收網路上有人分享的；每一則都要寫出處。"""
    with open(os.path.join(os.path.dirname(__file__), "..", "docs", "pet_joke_sources.md"), encoding="utf-8") as f:
        known = {line[2:].split(" <http")[0] for line in f if line.startswith("- ") and " <http" in line}
    assert known == {j[0] for j in jokes.JOKES} | {r.ask for r in riddles.RIDDLES}


def test_no_joke_comes_back_before_all_were_told():
    st, rng = model.PetState(pets=[model.Pet(id=1, name="豆豆")]), random.Random(2)
    seen = [jokes.pick(st, rng) for _ in range(len(jokes.JOKES))]
    assert len(set(seen)) == len(jokes.JOKES)
    assert jokes.pick(st, rng) not in seen[-jokes._AGAIN:]
    kept = life.clean(st.life)["joke"]
    assert kept == st.life["joke"]
    for bad in (None, {}, {"on": True, "asked": "", "said": ["x"]}):
        assert life.clean({"joke": bad})["joke"] == jokes.fresh()


def test_asks_once_a_session_and_tells_only_after_yes(ctl):
    v = until_asked(ctl)
    assert ctl.quiet and v.state == "curl" and not told(ctl) and [a[4] for a in v.answers] == ["yes", "no"]
    press(v, True)
    said = [text for _v, text in drawn(ctl, 1)]
    joke = next(j for j in jokes.JOKES if j[0] == said[0])
    assert tuple(said[:len(joke)]) == joke and set(said[len(joke):]) <= set(jokes.AFTER) and told(ctl) == 1
    assert not asked(drawn(ctl, 70)) and not signs(ctl)                        # 同一個診次不再問


def test_the_longest_joke_is_told_to_its_last_line(ctl, monkeypatch):
    longest = max(jokes.JOKES, key=len)
    monkeypatch.setattr(jokes, "pick", lambda *_a: longest)
    v = until_asked(ctl)
    press(v, True)
    assert len(longest) == 6 and tuple(text for _v, text in drawn(ctl, 1))[:6] == longest


def test_no_means_no(ctl):
    v = until_asked(ctl)
    press(v, False)
    assert v.bubble_t <= 0 and not v.answers
    assert not drawn(ctl, 1) and not told(ctl) and not signs(ctl)


def test_a_busy_doctor_finds_a_small_sign(ctl):
    v = until_asked(ctl)
    drawn(ctl, 1)
    assert signs(ctl) == [v] and v.cv.itemcget(v._joke_items[2], "text") == life_view.JOKE_SIGN and not told(ctl)
    ctl.pat(v)                                              # 選單的「摸摸」、點到牠身上，都不是要聽笑話
    click(v, on_pet(v))
    assert signs(ctl) == [v] and not told(ctl)
    click(v, on_sign(v))
    assert told(ctl) == 1 and not signs(ctl)
    ctl.state.life["joke"]["asked"] = ""
    ctl._joke_wait = 0.0
    drawn(ctl, 2)
    assert signs(ctl)
    ctl.box.rooms = [room(closed=True, light="")]
    drawn(ctl, 3)
    assert not ctl.quiet and not signs(ctl)                 # 看完就收掉


def test_a_clinic_notice_and_the_joke_sign_stand_side_by_side(ctl):
    del ctl.state.pets[1:]
    ctl._sync_views()
    (v,) = ctl.views.values()
    drawn(ctl, .1)
    v.sign("右鍵餵我")
    assert until_asked(ctl) is v                            # 立著別的牌子也照樣問
    drawn(ctl, 1)
    ctl.notice(v, "剩 5 位", "剩 5 位")
    assert signs(ctl) == [v] and v._sign == "剩 5 位"
    left, right = v.cv.bbox(v._sign_items[1]), v.cv.bbox(v._joke_items[1])
    assert left[2] < right[0]                               # 兩塊沒有疊在一起
    click(v, on_sign(v))
    assert told(ctl) == 1 and v._sign == "剩 5 位"


@pytest.mark.parametrize("yes", [True, False])
def test_the_button_pressed_counts_even_when_time_runs_out(ctl, yes):
    v = until_asked(ctl)
    e = button(v, yes)
    v._press(e)
    v.bubble_t = .1
    v.step(.2, ctl.clock[0])
    assert not v.answers and signs(ctl) == [v]
    v._release(e)
    assert told(ctl) == yes and not signs(ctl)


def test_a_click_brings_the_next_line(ctl):
    v = until_asked(ctl)
    press(v, True)
    first = [text for _v, text in drawn(ctl, .02)]
    click(v, on_pet(v))
    second = [text for _v, text in drawn(ctl, .02)]
    assert (first[0], second[0]) in {(j[0], j[1]) for j in jokes.JOKES}


def test_the_next_session_asks_again_and_the_switch_stops_it(ctl):
    press(until_asked(ctl), False)
    ctl.box.now, ctl.box.rooms = MORNING.replace(hour=14), [room("下午")]
    until_asked(ctl)
    ctl.set_jokes(False)
    ctl.box.now, ctl.box.rooms = MORNING.replace(hour=18), [room("晚上")]
    assert not asked(drawn(ctl, 60)) and not signs(ctl)


def test_nobody_is_asked_when_no_one_is_there_or_off_duty(ctl):
    ctl.box.idle = 600.0
    assert not asked(drawn(ctl, 60))
    ctl.box.idle, ctl.box.now, ctl.box.rooms = 1.0, MORNING.replace(day=13, hour=9), []       # 星期六，沒有診
    assert not asked(drawn(ctl, 60))


def test_the_book_of_riddles_fits_the_bubble_and_gives_nothing_away():
    rows = riddles.RIDDLES
    assert len(rows) == len({r.ask for r in rows}) >= 40
    for r in rows:
        assert len(r.ask) <= 34 and len(r.hint) <= 30 and 1 <= len(r.answer) <= 2 and max(map(len, r.answer)) <= 34, r
        assert max(map(len, W.two_lines(r.ask).split("\n"))) <= 18, r              # 變成三行就蓋到牠的臉
        said = re.split("[。，！？（]", r.answer[0])[0]
        assert said and said not in r.hint, r


def shown(ctl):
    return [text for _v, text in drawn(ctl, .02)]


def test_a_riddle_waits_for_you(ctl, monkeypatch):
    monkeypatch.setattr(life_view, "RIDDLE_ODDS", 1.0)
    v = until_asked(ctl)
    assert v.asked in riddles.ASK and [a[4] for a in v.answers] == ["yes", "no"]
    press(v, True)
    now = shown(ctl)
    r = next(r for r in riddles.RIDDLES if [r.ask] == now)
    press(v, "hint")
    assert shown(ctl) == [r.hint]
    press(v, "ask")
    assert shown(ctl) == [r.ask]
    drawn(ctl, 1.2)                                         # 忙別的去了：留牌子，不說破
    assert signs(ctl) == [v] and v.cv.itemcget(v._joke_items[2], "text") == life_view.RIDDLE_LEFT and v.riddle is r
    click(v, on_sign(v))
    assert shown(ctl) == [r.ask] and not signs(ctl)
    press(v, "answer")
    assert shown(ctl) == [r.answer[0]] and v.riddle is None and not told(ctl) and len(ctl.state.life["joke"]["seen"]) == 1
    assert not asked(drawn(ctl, 60))


def test_no_riddle_after_no_and_a_sign_when_nobody_answered(ctl, monkeypatch):
    monkeypatch.setattr(life_view, "RIDDLE_ODDS", 1.0)
    v = until_asked(ctl)
    drawn(ctl, 1)
    assert v.cv.itemcget(v._joke_items[2], "text") == life_view.RIDDLE_SIGN
    click(v, on_sign(v))
    assert v.riddle is not None and shown(ctl) == [v.riddle.ask]
    drawn(ctl, 1.2)
    ctl.box.rooms = [room(closed=True, light="")]
    drawn(ctl, 3)
    assert not signs(ctl) and v.riddle is None              # 看完診，沒看答案的那題也收掉


@pytest.mark.parametrize("pets", [1, 2])
def test_the_question_of_the_session_leaves_an_open_riddle_alone(ctl, pets):
    del ctl.state.pets[pets:]
    ctl._sync_views()
    drawn(ctl, .1)
    v = ctl.views[1]
    ctl.ask_riddle(v)
    r = v.riddle
    drawn(ctl, 1.2)
    assert signs(ctl) == [v]
    ctl._joke_wait = 0.0
    rows = asked(drawn(ctl, .2))
    assert v not in rows and len(rows) == pets - 1
    if rows:                                                # 另一隻問的，聽牠的笑話也不會動到這一題
        press(rows[0], True)
        drawn(ctl, .5)
    assert v in signs(ctl) and v.riddle is r
    click(v, on_sign(v))
    assert v.bubble_text == "" and shown(ctl)[-1] == r.ask
    press(v, "answer")
    assert asked(drawn(ctl, .5)) == ([v] if pets == 1 else [])                # 看完答案才輪到這一節的那一問


def test_the_answer_comes_by_itself_outside_a_session(ctl):
    ctl.box.rooms = [room(closed=True, light="")]
    drawn(ctl, 3)
    v = next(iter(ctl.views.values()))
    assert not ctl.quiet
    ctl.ask_riddle(v)
    r = v.riddle
    said = [text for w, text in drawn(ctl, 4) if w is v]
    assert said[0] == r.ask and r.answer[0] in said and v.riddle is None and not signs(ctl)


def test_the_answer_button_counts_even_when_time_runs_out(ctl):
    v = next(iter(ctl.views.values()))
    drawn(ctl, .5)
    ctl.ask_riddle(v)
    drawn(ctl, .02)
    r, e = v.riddle, button(v, "answer")
    v._press(e)
    v.bubble_t = .1
    v.step(.2, ctl.clock[0])
    v._release(e)
    assert shown(ctl) == [r.answer[0]] and not signs(ctl)


def test_riddles_go_round_like_jokes_and_old_saves_still_load():
    st, rng = model.PetState(pets=[model.Pet(id=1, name="豆豆")]), random.Random(3)
    assert len({riddles.pick(st, rng).ask for _ in riddles.RIDDLES}) == len(riddles.RIDDLES)
    assert life.clean(st.life)["joke"] == st.life["joke"]
    old = {"on": False, "asked": "2026-12-28|0", "said": [1, 2]}
    assert life.clean({"joke": old})["joke"] == {**old, "seen": []}
    st.life["joke"]["said"][:] = [1, 2]
    jokes.pick(st, rng)
    assert len(st.life["joke"]["said"]) == 1                # 已經拿掉的笑話不佔位子


def test_a_sign_held_while_the_session_ends_is_still_that_riddle(ctl, monkeypatch):
    v = until_asked(ctl)
    ctl.ask_riddle(v)
    r = v.riddle
    v.joke_sign(life_view.RIDDLE_LEFT)
    left, top, right, bottom = v.cv.bbox(v._joke_items[1])
    e = SimpleNamespace(x_root=500, y_root=500, x=(left + right) / 2, y=(top + bottom) / 2)
    monkeypatch.setattr(ctl, "tell_joke", lambda _v: pytest.fail("變成講笑話"))
    monkeypatch.setattr(ctl, "ask_riddle", lambda _v: pytest.fail("換成別的題目"))
    v.bubbles.clear()
    v._draw_bubble(None)
    v._press(e)
    ctl._joke_sign_off()                                    # 收工或換節
    assert v.riddle is None
    v._release(e)
    assert v.riddle is r and r.ask in (v.asked, v.bubble_text)
