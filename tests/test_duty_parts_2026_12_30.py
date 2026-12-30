"""值班定時打卡分成好幾段、同時好幾個帳號（使用者 2026-12-30）。假的網頁和假的時鐘，不連線、不真的打卡。"""
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from test_duty_clock_2026_12_23 import _at, _Clock, _run, _wait, _Web, make  # noqa: F401

from clock import duty_clock
from clock.duty_clock import DutyClock
from clock.duty_group import DutyClocks
from clock.duty_plan import Duty, Part, Regular, card_texts, in_parts, part_at, planned, tail
from clock.duty_portal import DutyRefused

WED = datetime(2026, 12, 23, 18, 0)
TWO_HOURS = timedelta(hours=2)


def _plan(duty):
    return [f"{at:%H:%M} {off:%H:%M}" for at, off in planned(duty)]


# ── 時間 ─────────────────────────────────────────────────────────────
def test_the_next_part_starts_hours_after_the_last_clock_out():
    duty = in_parts("A", WED, [Part(2), Part(3, after=TWO_HOURS), Part(1, at=_at(24, "02:00"))])
    assert _plan(duty) == ["18:00 18:07", "18:38 18:45", "20:45 20:52", "21:23 21:30", "22:01 22:08", "02:00 02:07"]
    assert [duty.place(n) for n in range(6)] == [(1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (3, 1)]
    assert in_parts("A", WED, [Part(3)]) == Duty("A", WED, _at(24, "07:00"), 3)          # 一段就和以前一樣


@pytest.mark.parametrize("parts, words", [
    ([Part(2), Part(0, after=TWO_HOURS)], "至少要打 1 組"),
    ([Part(2), Part(1, at=_at(23, "18:50"))], "第 2 段最早要 19:16"),
    ([Part(2), Part(1, after=timedelta(hours=12, minutes=30))], "第 2 段在 07:00 以前來不及打"),
    ([Part(2), Part(9, after=timedelta(hours=8))], "第 2 段到 07:00 只來得及打 7 組"),
    ([Part(99)], "最多")])
def test_a_plan_that_does_not_fit_says_which_part(parts, words):
    with pytest.raises(ValueError, match=words):
        in_parts("A", WED, parts)


def test_a_time_of_a_later_part_is_in_the_same_shift():
    assert part_at(WED, "23:30") == _at(23, "23:30") and part_at(WED, "0200") == _at(24, "02:00")
    for text in ("17:00", "06:58", "25:00"):
        with pytest.raises(ValueError):
            part_at(WED, text)


def test_a_late_first_part_moves_only_what_counts_from_it(make):  # noqa: F811
    web = _Web(_at(23, "19:30"), -46.0)                       # 電腦晚開了一個半小時
    clock, _notes = make(web)
    clock.start(in_parts("A", WED, [Part(1), Part(1, after=TWO_HOURS), Part(1, at=_at(24, "02:00"))]), "pw")
    _run(clock, web)
    times = [at for at, _kind in web.rows]
    assert len(times) == 6 and times[0] >= _at(23, "19:28")
    assert timedelta(0) <= times[2] - times[1] - TWO_HOURS <= timedelta(minutes=2)
    assert times[4] == _at(24, "02:00")


@pytest.mark.parametrize("ahead", [-46.0, 0.0, 70.0])
def test_a_night_in_parts_goes_on_after_a_restart(make, ahead):  # noqa: F811
    web = _Web(_at(23, "17:50"), ahead)
    clock, _notes = make(web)
    clock.start(in_parts("A", WED, [Part(2), Part(2, after=TWO_HOURS)]), "pw")
    _run(clock, web, until=_at(23, "19:00"))
    assert "2/4 組（第 2 段）" in clock.text() and f"{web.rows[3][0] + TWO_HOURS:%H:%M} 上班" in clock.text()
    again, _notes = make(web)
    again.resume()
    assert again.duty == clock.duty and again.duty.parts[1].after == TWO_HOURS
    _run(again, web)
    times = [at for at, _kind in web.rows]
    assert len(times) == 8 and TWO_HOURS <= times[4] - times[3] <= TWO_HOURS + timedelta(minutes=3) and again.last[1] == "全部打完"


def test_the_cards_still_to_come_follow_the_parts():
    duty = in_parts("A", WED, [Part(1), Part(1, after=TWO_HOURS)])
    assert card_texts(duty) == [("18:00 下一張", "約 18:07"), ("約 20:07", "約 20:14")]


def test_progress_saved_before_there_were_parts_is_still_read():
    data = Duty("A", WED, _at(24, "07:00"), 3).to_dict()
    del data["parts"]
    assert Duty.from_dict(data) == Duty("A", WED, _at(24, "07:00"), 3)


def test_the_regular_schedule_is_looked_at_again_after_waiting_for_the_browser(make):  # noqa: F811
    """等別的帳號用完瀏覽器時，可能已經到了固定打卡的時間。"""
    web, regulars = _Web(_at(23, "17:59:50"), -46.0), []
    clock, _notes = make(web, lambda _user, _now: regulars)
    clock.start(in_parts("A", WED, [Part(1)]), "pw")
    real = web.session

    @contextmanager
    def busy():
        web.sleep(200)
        regulars[:] = [Regular("下班", _at(23, "18:04"), _at(23, "18:30"), False)]
        with real() as portal:
            yield portal

    clock._session = busy
    web.sleep(clock.step())
    web.sleep(clock.step())
    assert not web.presses and clock.duty.clicked is None


# ── 好幾個帳號 ───────────────────────────────────────────────────────
@pytest.fixture
def group(tmp_path, monkeypatch):
    monkeypatch.setattr(duty_clock, "seal_text", lambda text: "dpapi1:" + text[::-1])
    monkeypatch.setattr(duty_clock, "unseal_text", lambda text: (text.removeprefix("dpapi1:")[::-1], True))
    monkeypatch.setattr(DutyClock, "_run_in_background", lambda self, duty: None)

    def build(session=None):
        notes = []
        return DutyClocks(tmp_path, session, lambda title, lines: notes.append(lines), lambda _u, _n: [], lambda: None), notes
    return build


def _duty(name, start=WED):
    return in_parts(name, start, [Part(1), Part(1, after=TWO_HOURS)])


def test_every_account_has_its_own_progress_and_survives_a_restart(group, tmp_path):
    clocks, notes = group()
    assert not clocks.text() and not clocks.running
    clocks.start(_duty("A12345"), "one")
    assert clocks.text() == "值班打卡 0/2 組（第 1 段），下一張 " + clocks.running[0][0].text()[-8:]
    clocks.start(_duty("B67890", _at(23, "18:30")), "two")
    assert clocks.text() == "值班打卡 2 個帳號，下一張 18:00" and clocks.busy == {"A12345", "B67890"}
    with pytest.raises(RuntimeError, match="已經在打"):
        clocks.start(_duty("A12345"), "one")
    assert sorted(p.name for p in tmp_path.glob("duty_clock*")) == ["duty_clock-2.json", "duty_clock.json"]

    again, notes = group()
    again.resume()
    assert [duty.username for _c, duty, _w in again.running] == ["A12345", "B67890"]
    again.running[1][0]._give_up("帳號或密碼不對")
    assert notes[0][0] == "帳號 …90：" and "B67890" not in str(notes)
    assert again.busy == {"A12345"} and not (tmp_path / "duty_clock-2.json").exists()
    again.start(_duty("C11111"), "three")                       # 用空出來的位置，不會一直長出新檔案
    assert len(again._clocks) == 2


def test_an_account_stopped_while_it_waits_never_touches_the_next_one(tmp_path, monkeypatch):
    """甲正用著瀏覽器、乙在排隊時停掉乙、換成丙：乙的執行緒醒來不可以拿丙的密碼登入，也不可以把丙停掉。"""
    monkeypatch.setattr(duty_clock, "seal_text", lambda text: "dpapi1:" + text[::-1])
    monkeypatch.setattr(duty_clock, "must_wait", lambda *_a: False)
    first_in, let_go, tried, notes = threading.Event(), threading.Event(), [], []

    class _Portal:
        def login(self, user, password):
            tried.append((user, password))
            if user == "A12345":
                first_in.set()
                let_go.wait(20)
            raise duty_clock.DutyRefused if user == "B67890" else RuntimeError("不必真的打")

    @contextmanager
    def session():
        yield _Portal()

    clocks = DutyClocks(tmp_path, session, lambda _t, lines: notes.append(lines), lambda _u, _n: [], lambda: None)
    queued, in_turn = threading.Event(), clocks._in_turn

    def waits():
        if first_in.is_set():
            queued.set()
        return in_turn()

    monkeypatch.setattr(clocks, "_in_turn", waits)
    now = datetime.now().replace(second=0, microsecond=0) - timedelta(minutes=2)
    for one in ("A12345", "B67890"):
        clocks.start(in_parts(one, now, [Part(1)]), "pw-" + one)
        assert first_in.wait(20)
    second = clocks._clocks[1]
    deadline = time.monotonic() + 20
    while not queued.is_set() and time.monotonic() < deadline:
        time.sleep(.01)
    second.stop()
    clocks.start(in_parts("C11111", now, [Part(1)]), "pw-C11111")
    assert not second.free and len(clocks._clocks) == 3         # 乙那條還卡著，位置先不拿來用
    let_go.set()
    second._worker.join(20)
    assert not second._worker.is_alive() and second.free
    assert "C11111" in clocks.busy and all(password == "pw-" + user != "pw-B67890" for user, password in tried)
    for one, _duty, _why in clocks.running:
        one.stop()
        one._worker.join(20)


def test_a_late_refusal_does_not_stop_the_next_duty(group):
    clocks, notes = group()
    clocks.start(_duty("B67890"), "two")
    clock, old, _why = clocks.running[0]
    clock.stop()
    clocks.start(_duty("C11111"), "three")
    clock._give_up("帳號或密碼不對", old)
    assert clocks.busy == {"C11111"} and not notes
    assert not clock._log_in(SimpleNamespace(login=lambda *_a: pytest.fail("不可以登入")), old)


def test_only_results_of_the_same_shift_are_shown_together(group):
    clocks, _notes = group()
    for name in ("A12345", "B67890"):
        clocks.start(_duty(name), "pw")
    for one in clocks.running:
        one[0].stop()
    again, _notes = group()
    assert [duty.username for _c, duty, _w in again.lasts] == ["…45", "…90"]
    again.start(_duty("C11111", _at(24, "18:00")), "pw")
    again.running[0][0].stop()
    assert [tail(duty.username) for _c, duty, _w in again.lasts] == ["…11"]


def test_accounts_use_the_browser_one_after_the_other(group):
    inside, most = [], []

    @contextmanager
    def session():
        inside.append(1)
        most.append(len(inside))
        threading.Event().wait(0.02)
        yield _Web(WED)
        inside.pop()

    clocks, _notes = group(session)
    threads = [threading.Thread(target=clocks.check, args=("A", "x")) for _ in range(5)]
    for one in threads:
        one.start()
    for one in threads:
        one.join(20)
    assert most == [1] * 5


# ── 視窗 ─────────────────────────────────────────────────────────────
def _dialog(tk_root, clock, done, **more):
    import tkinter as tk

    from clock.duty_dialog import DutyDialog
    return DutyDialog(tk.Toplevel(tk_root), clock, {"A": "pw", "B": "pw2", "C": "pw3"}, lambda *a: done.append(a), now=lambda: _at(23, "14:00"), **more)


def _rows(dialog):
    return [" ".join(str(v)[-5:] for v in dialog.table.item(i, "values")).strip() for i in dialog.table.get_children()]


def test_parts_and_accounts_are_chosen_in_the_window(tk_root, tmp_path):
    clock, done = _Clock(None), []
    clock.busy = {"C"}
    dialog = _dialog(tk_root, clock, done, remember=tmp_path / "parts.json")
    assert dialog._chosen() == []
    dialog.rows[0].count.set("2")
    dialog.add.invoke()
    assert _rows(dialog) == ["第 1 段", "1 18:00 18:07", "2 18:38 18:45", "第 2 段", "1 20:45 20:52", "2 21:23 21:30"]
    dialog.rows[1].how.set("指定時間")
    dialog.rows[1].at.set("23:00")
    dialog.window.update()
    assert _rows(dialog)[4] == "1 23:00 23:07"
    dialog.add.invoke()
    dialog.remove_part(dialog.rows[2])
    dialog.go.invoke()
    assert "請勾" in dialog.note.cget("text") and not clock.started
    for name in "AB":
        dialog.ticks[name].set(True)
    assert "2 個帳號" in dialog.note.cget("text")
    dialog.go.invoke()
    _wait(dialog, lambda: bool(done))
    assert clock.started == [("A", 4, "pw"), ("B", 4, "pw2")] and len(done[0][0]) == 2
    text = (tmp_path / "parts.json").read_text(encoding="utf-8")
    assert "pw" not in text

    dialog = _dialog(tk_root, _Clock(None), done, remember=tmp_path / "parts.json")       # 下次先填好上次的分段
    assert _rows(dialog)[4] == "1 23:00 23:07" and dialog.rows[0].at.get() == "18:00"
    dialog.window.destroy()


@pytest.mark.parametrize("how, value, words", [("minutes", "20", "至少要 31 分鐘"), ("minutes", "x", "請填數字"), ("at", "19", "18:00 這樣")])
def test_a_part_that_cannot_be_used_is_explained(tk_root, how, value, words):
    dialog = _dialog(tk_root, _Clock(None), [])
    dialog.add_part()
    row = dialog.rows[1]
    row.hours.set("0")
    if how == "at":
        row.how.set("指定時間")
    getattr(row, how).set(value)
    assert words in dialog.note.cget("text") and not dialog.table.get_children()
    dialog.window.destroy()


def test_one_wrong_password_starts_nobody(tk_root):
    class Clock(_Clock):
        def check(self, name, _password):
            if name == "B":
                raise DutyRefused
            return None

    clock = Clock(None)
    dialog = _dialog(tk_root, clock, [])
    for name in "AB":
        dialog.ticks[name].set(True)
    dialog.go.invoke()
    _wait(dialog, lambda: "B 的帳號或密碼不對" in dialog.note.cget("text"))
    assert not clock.started
    dialog.window.destroy()


def test_a_broken_memory_of_the_parts_is_ignored(tk_root, tmp_path):
    (tmp_path / "parts.json").write_text('{"parts": "壞掉"}', encoding="utf-8")
    dialog = _dialog(tk_root, _Clock(None), [], remember=tmp_path / "parts.json")
    assert len(dialog.rows) == 1 and len(dialog.table.get_children()) == 3
    dialog.window.destroy()


def test_the_progress_window_changes_between_accounts(tk_root, group):
    import tkinter as tk

    from clock.duty_status import DutyStatus
    clocks, _notes = group()
    clocks.start(_duty("A12345"), "pw")
    clocks.start(_duty("B67890", _at(23, "19:00")), "pw")
    stopped = []
    view = DutyStatus(tk.Toplevel(tk_root), clocks.running, stop=stopped.append)
    assert "18:00" in view.head.cget("text") and [str(view.table.item(i, "values")[0]) for i in view.table.get_children()] == ["第 1 段", "1", "第 2 段", "1"]
    view.who.set(1)
    view._choose()
    assert "19:00" in view.head.cget("text")
    view.stop.invoke()
    assert stopped == [clocks.running[1][0]]
    view.window.destroy()
