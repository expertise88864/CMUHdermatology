"""小蟎晚宴：題目一定推得出來、提示和判斷正確、案件簿、進度。"""
from __future__ import annotations

import json
from datetime import date, timedelta
from itertools import combinations
from types import SimpleNamespace

import pytest

from cmuh_common import game_launcher, game_records, game_saves, leisure_tab
from cmuh_common.tablegames import dinner, dinner_book

DAY = date(2026, 12, 30)


def _true(case, clue) -> bool:
    return bool(clue.worlds >> sum(1 << s for s, ate in enumerate(case.ate) if ate) & 1)


# ── 題目 ──
@pytest.mark.parametrize("level", list(dinner.LEVELS))
def test_every_case_can_be_reasoned_out_in_any_order(level):
    for n in range(8):
        case = dinner.make(f"t{n}", level)
        assert all(clue is None or _true(case, clue) for clue in case.clues)                 # 大家說的都是真話
        assert sum(clue is not None for clue in case.clues) >= 11 and 6 <= sum(case.ate) <= 9
        for order in (min, max):
            play = dinner.Play(case)
            while not play.solved:
                ready = play.ready()
                assert ready, (level, n)
                seat = order(ready)
                assert play.answer(seat, not case.ate[seat]) == "wrong" and play.answer(seat, case.ate[seat]) == "right"
            assert play.hint() is None and not play.ready()


def test_harder_cases_need_more_sentences_put_together():
    def together(level):
        steps = [n for k in range(12) for n in dinner.make(f"h{k}", level).effort]
        return sum(n > 1 for n in steps) / len(steps)
    assert together("easy") < .1 < together("normal") < together("hard")


def test_the_daily_case_is_the_same_all_day_and_different_tomorrow():
    dinner.make.cache_clear()
    first = dinner.daily(DAY)
    dinner.make.cache_clear()
    assert dinner.daily(DAY) == first and dinner.daily(DAY + timedelta(days=7)).names != first.names
    assert [dinner.daily_level(date(2026, 12, 28) + timedelta(days=n)) for n in range(5)] == ["easy", "easy", "normal", "normal", "hard"]


def test_what_a_sentence_allows():
    line, near = (0, 1, 2, 3), dinner.around(5)
    assert dinner.around(0) == (1, 4, 5) and len(near) == 8 and 5 not in near
    for eaten in (set(), {0}, {0, 1}, {0, 2}, {1, 2, 3}, {0, 1, 3}, {0, 1, 2, 3}):
        world = 1 << sum(1 << s for s in eaten)
        assert dinner._counts(line)[len(eaten)] & world and not dinner._counts(line)[(len(eaten) + 1) % 5] & world
        side_by_side = len(eaten) > 1 and max(eaten) - min(eaten) == len(eaten) - 1
        assert bool(dinner._touching(line) & world) == side_by_side
        assert bool(dinner._more(line, (4, 5, 6, 7)) & world) == bool(eaten)


def test_no_guessing_even_when_the_guess_is_right():
    play = dinner.Play(dinner.make("t1", "normal"))
    unknown = next(s for s in range(dinner.SEATS) if s not in play.known and s not in play.ready())
    before = list(play.known)
    assert play.answer(unknown, play.case.ate[unknown]) == "unsure" == play.answer(unknown, not play.case.ate[unknown]) and play.known == before


def test_the_hint_is_the_fewest_sentences_and_they_are_enough():
    play = dinner.Play(dinner.make("t2", "hard"))
    while not play.solved:
        hint = play.hint()
        assert hint is not None and hint.ate == play.case.ate[hint.seat] and hint.because and set(hint.because) <= set(play.known)

        def settles(seats, play=play, hint=hint):
            worlds = dinner._facts(play.case.ate, play.known)
            for seat in seats:
                worlds &= play.case.clues[seat].worlds
            return hint.seat in dinner.forced(worlds)
        assert settles(hint.because) and not any(settles(some) for some in combinations(hint.because, len(hint.because) - 1))
        play.answer(hint.seat, hint.ate)
    assert all(play.used_up(s) for s in range(dinner.SEATS))


def test_names_and_sentences():
    from cmuh_common.desk_pet import catalog
    assert len({g.name for g in dinner.GUESTS}) == len({g.variety for g in dinner.GUESTS}) == dinner.SEATS
    assert {g.variety for g in dinner.GUESTS} <= {v.id for v in catalog.VARIETIES}
    assert len(set(dinner.CHATTER)) == len(dinner.CHATTER) >= dinner.SEATS and len(set(dinner.ENDINGS)) == len(dinner.ENDINGS)
    case = dinner.daily(DAY)
    assert "{" not in case.ending and len({case.says(s) for s in range(dinner.SEATS)}) == dinner.SEATS


# ── 視窗 ──
@pytest.fixture
def play(tk_root, tmp_path):
    from cmuh_common.tablegames.dinner_ui import DinnerWindow
    made = []

    def build(today=DAY, saves=False):
        w = DinnerWindow(tk_root, records_path=str(tmp_path / "r.json"), today=lambda: today)
        if saves:
            w.keep_progress(str(tmp_path / "s.json"))
        made.append(w)
        return w
    yield build
    for w in made:
        if w.exists():
            w.close()


def _texts(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text" and w.cv.itemcget(i, "state") != "hidden"]


def _finish(w, leave=0):
    while len(w.game.known) < dinner.SEATS - leave:
        hint = w.game.hint()
        w.pick = hint.seat
        w.answer(hint.ate)


def _middle(w, seat):
    x, y = w._at(seat)
    return x + 40, y + 30


def test_click_a_guest_and_say_what_they_did(play):
    w = play()
    hint = w.game.hint()
    w.click_at(*_middle(w, hint.seat))
    assert w.pick == hint.seat and {"偷吃了", "沒偷吃"} <= set(_texts(w))
    x, y = w._at(hint.seat)
    w.click_at(x + (50 if not hint.ate else 140), y + 118)                                      # 說反了
    assert hint.seat not in w.game.known and w.marked == hint.because and "對不起來" in w.msg.cget("text")
    w.click_at(x + (50 if hint.ate else 140), y + 118)
    assert hint.seat in w.game.known and w.pick == -1 and not w.marked


def test_a_sentence_lights_up_the_seats_it_is_about(play):
    w = play()
    seat = w.game.known[0]
    x, y = _middle(w, seat)

    def lit():
        return sum(w.cv.type(i) == "rectangle" and w.cv.itemcget(i, "state") != "hidden" for i in w.cv.find_withtag(f"about{seat}"))
    assert lit() == 0
    w.hover._at = x * w.s + w.ox, y * w.s + w.oy
    w.hover.again()
    assert lit() == len(w.game.case.clues[seat].about)
    w.hover._at = -1.0, -1.0
    w.click_at(x, y)
    assert w.look == seat and lit() == len(w.game.case.clues[seat].about)                        # 點一下會留著


def test_hint_first_the_sentences_then_the_guest(play):
    w = play()
    w.hint()
    told = w.told
    assert w.marked == told.because and w.pick == -1 and w.game.case.names[told.seat] + "一定" not in w.msg.cget("text")
    w.hint()
    assert w.pick == told.seat and "一定" in w.msg.cget("text") and w.hints == 1
    w.answer(told.ate)
    assert w.told is None and told.seat in w.game.known


def test_keys(play):
    w = play()
    w.move(1)
    assert 0 in (w.pick, w.look) or w.pick >= 0
    start = w.pick if w.pick >= 0 else w.look
    for step in (4, 4, 4, 4, 1, 1, 1, 1):
        w.move(step)
    assert (w.pick if w.pick >= 0 else w.look) == start
    w.pick = -1
    w.answer(True)                                                                              # 沒選人：不會怎樣
    assert len(w.game.known) == len(w.game.case.start)


def test_a_solved_day_goes_into_the_book_once(play, tmp_path):
    w = play()
    _finish(w)
    data = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert data["dinner"]["win"] == 1 and data["dinner_book"][DAY.isoformat()]["hints"] == 0 and w.fx.title == "破案了！"
    assert game_records.daily_seconds(lambda name: str(tmp_path / {"game_records.json": "r.json"}.get(name, name)), "dinner", DAY.isoformat()) < 0
    w.open_day(DAY)
    _finish(w)
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["dinner"]["win"] == 1   # 重看不重複記
    w.toggle_book()
    said = _texts(w)
    assert "2026 年 12 月" in said and "自己破案" in said and "今天" in said
    w.turn_page(1)
    assert "2027 年 1 月" in _texts(w)
    w.turn_page(-1)
    w.open_day(date(2026, 12, 3))                                                               # 補舊案子
    assert w.key == "2026-12-03" and not w.reading
    assert not play().dated                                                                     # 今天的破了，再打開就是多玩一件
    w.another("hard")
    _finish(w)
    data = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert data["dinner"]["win"] == 2 and len(data["dinner_book"]) == 1 and "都是真話" in " ".join(w.fx.badges)


def test_putting_it_away_and_coming_back(play, tmp_path):
    w = play(saves=True)
    w.save_progress()
    assert not game_saves.saved(str(tmp_path / "s.json"))                                       # 只是打開看看：不留
    _finish(w, leave=3)
    known, key = list(w.game.known), w.key
    w.another("easy")
    _finish(w, leave=5)
    w.win.destroy()
    again = play(saves=True)
    again.switch_to("dinner:more")
    assert not again.dated and len(again.game.known) == dinner.SEATS - 5
    again.play_daily()
    assert again.key == key and again.game.known == known                                        # 今天的那件也還在
    _finish(again)
    assert "dinner:daily" not in dict(game_saves.saved(str(tmp_path / "s.json"))) or again.save_progress() is None
    assert "dinner:daily" not in dict(game_saves.saved(str(tmp_path / "s.json")))


def _press(w, text):
    item = next(i for i in w.cv.find_all() if w.cv.type(i) == "text" and w.cv.itemcget(i, "text") == text)
    x, y = w.cv.coords(item)
    w._click(SimpleNamespace(x=x, y=y))


def test_a_new_case_by_mistake_can_be_taken_back(play, tmp_path):
    w = play(saves=True)
    assert "回到剛才那件" not in _texts(w)
    w.another("easy")
    assert "回到剛才那件" not in _texts(w)                              # 剛才那件還沒動過，沒有好回去的
    _finish(w, leave=4)
    key, known = w.key, list(w.game.known)
    w.another()
    w.another("hard")                                                 # 連按兩次也一樣
    w.save_progress()
    x, y = _middle(w, w.game.known[0])
    w._click(SimpleNamespace(x=x * w.s + w.ox, y=y * w.s + w.oy))      # 只是看看誰說了什麼
    _press(w, "回到剛才那件")
    assert (w.key, w.level, w.game.known) == (key, "easy", known) and "回到剛才那件" not in _texts(w)
    w.save_progress()
    assert dict(game_saves.saved(str(tmp_path / "s.json")))["dinner:more"]["state"]["known"] == known
    w.another()
    w.hint()
    assert "回到剛才那件" not in _texts(w)                              # 新的動過了
    _finish(w, leave=4)
    w.another("hard")
    assert "回到剛才那件" in _texts(w)
    w.pick = next(n for n in range(dinner.SEATS) if n not in w.game.known and n not in w.game.ready())
    w.answer(True)                                                    # 還看不出來的也算動過，按鈕要跟著收起來
    assert "回到剛才那件" not in _texts(w)


def test_reading_an_old_case_keeps_todays_progress(play, tmp_path):
    def slots():
        return dict(game_saves.saved(str(tmp_path / "s.json")))
    w = play(saves=True)
    _finish(w, leave=4)
    today = list(w.game.known)
    old = date(2026, 12, 3)
    w.open_day(old)                                                                             # 只看看
    w.save_progress()
    assert slots()["dinner:daily"]["state"]["known"] == today
    _finish(w, leave=6)                                                                         # 舊案子也做一半
    then = list(w.game.known)
    w.play_daily()
    w.save_progress()
    assert w.key == DAY.isoformat() and w.game.known == today
    assert slots()["dinner:2026-12-03"]["state"]["day"] == ""                                   # 「繼續上次」列得出來
    w.open_day(old)
    assert w.key == "2026-12-03" and w.game.known == then
    _finish(w)
    w.save_progress()
    assert "dinner:2026-12-03" not in slots() and slots()["dinner:daily"]["state"]["known"] == today


def test_yesterdays_half_done_case_is_kept_but_is_not_todays(play, tmp_path):
    w = play(saves=True)
    _finish(w, leave=4)
    known = list(w.game.known)
    w.win.destroy()
    later = date(2026, 12, 31)
    again = play(today=later, saves=True)
    assert again.key == later.isoformat() and len(again.game.known) == len(again.game.case.start)
    assert set(dict(game_saves.saved(str(tmp_path / "s.json")))) == {f"dinner:{DAY.isoformat()}"}
    again.open_day(DAY)
    assert again.key == DAY.isoformat() and again.game.known == known


def test_a_broken_save_or_book_opens_a_fresh_case(play, tmp_path):
    (tmp_path / "s.json").write_text(json.dumps({"dinner:daily": {"rev": game_saves.REV, "at": 1, "note": "", "state": {"key": "2026-12-30", "level": "?", "known": [99]}}}), encoding="utf-8")
    (tmp_path / "r.json").write_text(json.dumps({dinner_book.KEY: {"2026-12-01": 3, "x": {}}}), encoding="utf-8")
    w = play(saves=True)
    assert w.key == DAY.isoformat() and len(w.game.known) == len(w.game.case.start)
    w.toggle_book()
    assert "最近的結局" in _texts(w)


def test_lines_break_after_punctuation(play):
    from cmuh_common import game_table
    w = play()
    for case in (dinner.make(f"t{n}", "normal") for n in range(6)):
        for seat in range(dinner.SEATS):
            lines = game_table.wrap(w, case.says(seat), 11, 166).split("\n")
            assert len(lines) <= 3 and not any(line[0] in "，。：？" for line in lines), lines
            assert "".join(lines).replace(" ", "") == case.says(seat).replace(" ", "")


def test_it_is_on_the_leisure_page_and_the_card_game_moved_down():
    assert "dinner" in game_launcher.DAILY and any("dinner" in games for _title, games in leisure_tab.GROUPS)
    assert "deduction" in leisure_tab.MORE and set(leisure_tab.MORE) | {g for _t, games in leisure_tab.GROUPS for g in games} == set(game_launcher.GAMES)
