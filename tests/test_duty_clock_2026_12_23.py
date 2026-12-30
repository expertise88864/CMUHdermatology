"""值班定時打卡（使用者 2026-12-23）。用假的打卡網頁和假的時鐘跑完整個晚上，不連線、不真的打卡。"""
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import pytest

from clock import duty_clock
from clock.again import Clicks
from clock.duty_clock import DutyClock, web_clock_text
from clock.duty_plan import IN, OUT, REST, WORK, Duty, Regular, card_texts, most_rounds, must_wait, new_duty, planned, shift_end, start_on
from clock.duty_portal import DutyPortal, DutyRefused, NotPressed, leave_page, web_time

WED = datetime(2026, 12, 23, 18, 0)
LEAST_WORK, LEAST_REST = timedelta(minutes=6), timedelta(minutes=30)     # 紀錄上不能少於這個


class _Web:
    """比電腦慢 30 秒的打卡網頁，寫進紀錄的時間再慢 `behind` 秒、只記到分鐘。

    紀錄上，下班離上班不到 6 分鐘、上班離上次下班不到 30 分鐘，就算測試失敗。"""

    behind = 36

    def __init__(self, now, ahead=-30.0):
        self.now, self.pc = now, now
        self.ahead_seconds, self.rows, self.presses = ahead, [], []
        self.records, self.refuse, self.down, self.selected = True, False, False, None
        self.said, self.logged_in, self.logged_out = "", now, 0

    @property
    def web_now(self):
        return self.pc + timedelta(seconds=self.ahead_seconds)

    def sleep(self, seconds):
        self.pc += timedelta(seconds=seconds)

    @contextmanager
    def session(self):
        if self.down:
            raise RuntimeError("連不上")
        yield self

    def login(self, _user, _password):
        if self.refuse:
            raise DutyRefused
        self.sleep(4)
        self.logged_in, self.selected = self.pc, None

    def ahead(self, _now):
        return timedelta(seconds=self.ahead_seconds)

    def swipes(self):
        return list(self.rows)

    def leave(self):
        self.selected = None

    def prepare(self, kind):
        self.selected = kind

    def press(self):
        at = self.web_now
        if self.logged_out:                                         # 閒置太久，按的時候才跳出來
            self.logged_out -= 1
            raise NotPressed("閒置時間過長，將被導向登入畫面！")
        assert self.selected and self.pc - self.logged_in <= timedelta(seconds=15), "停在網頁上太久才按，網頁不會有反應"
        if self.selected == IN and self.presses and self.presses[-1][1] == OUT:
            assert at - self.presses[-1][0] >= LEAST_REST, "離上次下班不到 30 分鐘"
        self.presses.append((at, self.selected))
        if self.records:
            row = (at - timedelta(seconds=self.behind)).replace(second=0, microsecond=0), self.selected
            if self.presses[:-1] and self.rows and self.rows[-1][1] != self.selected:
                assert row[0] - self.rows[-1][0] >= (LEAST_REST if self.selected == IN else LEAST_WORK), "紀錄上間隔不夠"
            self.rows.append(row)
        self.sleep(1)
        return self.said


@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setattr(duty_clock, "seal_text", lambda text: "dpapi1:" + text[::-1])
    monkeypatch.setattr(duty_clock, "unseal_text", lambda text: (text.removeprefix("dpapi1:")[::-1], True))
    monkeypatch.setattr(DutyClock, "_run_in_background", lambda self, duty: None)

    def build(web, regular=lambda _user, _now: []):
        notes = []
        clock = DutyClock(tmp_path / "duty.json", web.session, lambda title, lines: notes.append((title, lines)),
                          regular, now=lambda: web.pc, sleep=web.sleep)
        return clock, notes
    return build


def _run(clock, web, until=None):
    for _ in range(20000):
        if clock.duty is None or (until and web.pc >= until):
            return
        try:
            pause = clock.step()
        except DutyRefused:
            clock._give_up("帳號或密碼不對")
            return
        except RuntimeError:
            pause = 20
        web.sleep(pause)
    raise AssertionError("一直沒有結束")


def _times(web):
    return [f"{at:%H:%M} {kind}" for at, kind in web.rows]


# ── 時間規則 ─────────────────────────────────────────────────────────
def test_a_minute_more_than_the_rule_is_left_each_time():
    assert [f"{a:%H:%M} {b:%H:%M}" for a, b in planned(new_duty("A", WED, 3))] == ["18:00 18:07", "18:38 18:45", "19:16 19:23"]


def _at(day, clock, month=12):
    return datetime.fromisoformat(f"2026-{month}-{day:02d} {clock}")


@pytest.mark.parametrize("day, text, now, expected", [
    (23, "18:00", _at(23, "14:00"), WED),
    (23, "1800", _at(23, "18:00:50"), WED),                 # 電腦還沒到 18:01，來得及
    (23, "02：00", _at(22, "20:00"), _at(23, "02:00")),     # 選哪天就是哪天，不會變成 12/24
    (24, "02:30", _at(24, "01:00"), _at(24, "02:30")),
    (26, "08:00", _at(23, "14:00"), _at(26, "08:00")),      # 預約週六
    (26, "06:00", _at(23, "14:00"), _at(26, "06:00")),      # 週五的班到週六早上
    (28, "06:00", _at(23, "14:00"), _at(28, "06:00")),      # 週日的班到週一早上
])
def test_the_chosen_date_is_the_real_date(day, text, now, expected):
    assert start_on(date(2026, 12, day), text, now) == expected


@pytest.mark.parametrize("day, text", [
    (23, "17:59"), (23, "07:00"), (23, "08:00"), (26, "07:59"), (27, "07:00"), (28, "08:00"), (23, "25:00"), (23, "晚上六點"),
])
def test_other_times_are_refused(day, text):
    with pytest.raises(ValueError):
        start_on(date(2026, 12, day), text, _at(23, "14:00"))


def test_a_time_that_has_passed_is_refused():
    for text in ("02:00", "18:00"):
        with pytest.raises(ValueError, match="已經過了"):
            start_on(WED.date(), text, _at(23, "20:00"))


@pytest.mark.parametrize("day, start, end", [
    (23, "18:00", 24), (23, "02:00", 23), (26, "08:00", 27), (26, "02:00", 26), (27, "08:00", 28), (28, "00:00", 28)])
def test_the_last_one_ends_before_seven(day, start, end):
    first = _at(day, start)
    assert shift_end(first) == _at(end, "07:00")
    most = most_rounds(first)
    ends = [planned(Duty("A", first, shift_end(first), count))[-1][1] for count in (most, most + 1)]
    assert ends[0] <= shift_end(first) < ends[1]
    for count in (0, most + 1):
        with pytest.raises(ValueError):
            new_duty("A", first, count)


# ── 一整晚 ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("ahead", [-30.0, -31.0, -55.0, 0.0, 20.0])
def test_a_whole_evening(make, ahead):
    web = _Web(datetime(2026, 12, 23, 17, 0), ahead)
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 3), "pw")
    _run(clock, web)
    kinds = [kind for _at, kind in web.rows]
    assert kinds == [IN, OUT] * 3
    if ahead == -30.0:
        assert _times(web) == ["18:00 上班", "18:07 下班", "18:38 上班", "18:45 下班", "19:16 上班", "19:23 下班"]
        assert web.presses[0][0] - timedelta(seconds=ahead) >= WED + timedelta(minutes=1)      # 電腦 18:01 才按
    for (at_in, _), (at_out, _) in zip(web.rows[::2], web.rows[1::2], strict=True):
        assert at_out - at_in >= WORK
    for (at_out, _), (at_in, _) in zip(web.rows[1::2], web.rows[2::2], strict=False):
        assert at_in - at_out >= REST
    assert not notes and not clock._file.exists()                    # 全程不跳通知


def test_the_longest_night_never_breaks_the_rules_or_passes_seven(make):
    web = _Web(datetime(2026, 12, 23, 17, 0))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, most_rounds(WED)), "pw")
    _run(clock, web)
    assert web.rows[-1][1] == OUT and web.rows[-1][0] <= datetime(2026, 12, 24, 7, 0)


def test_a_reservation_waits_for_its_day_and_survives_a_restart(make):
    web = _Web(_at(23, "14:00"))
    clock, _notes = make(web)
    clock.start(new_duty("A", _at(26, "08:00"), 2), "pw")
    assert clock.text() == "值班打卡 0/2 組，下一張 12/26 週六 08:00 上班"
    _run(clock, web, until=_at(25, "12:00"))
    assert not web.presses
    again, _notes = make(web)
    again.resume()
    _run(again, web)
    assert web.rows == [(_at(26, "08:00"), IN), (_at(26, "08:07"), OUT), (_at(26, "08:38"), IN), (_at(26, "08:45"), OUT)]


def test_a_web_clock_far_behind_is_waited_for(make):
    web = _Web(datetime(2026, 12, 23, 17, 50), ahead=-400.0)
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web)
    assert _times(web) == ["18:00 上班", "18:07 下班"]


def test_an_earlier_clock_out_on_the_page_delays_the_next_clock_in(make):
    web = _Web(datetime(2026, 12, 23, 17, 55))
    web.rows = [(datetime(2026, 12, 23, 7, 31), IN), (datetime(2026, 12, 23, 17, 50), OUT)]
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web)
    assert _times(web)[2:] == ["18:21 上班", "18:28 下班"]
    assert not notes


# ── 以打卡網頁的時間和實際紀錄為準（使用者 2026-12-26）──────────────
def _gaps(web):
    return [int((b[0] - a[0]).total_seconds() // 60) for a, b in zip(web.rows, web.rows[1:], strict=False)]


@pytest.mark.parametrize("late", [60, 100, 170, 400])
@pytest.mark.parametrize("known", [True, False])
def test_a_slow_computer_moves_the_next_card_with_it(make, late, known):
    """按下去之後電腦卡住，網頁晚了才收到：下一張從網頁實際記錄的時間往後算。"""
    web = _Web(_at(23, "17:58"), -48.0)
    clock, notes = make(web)
    if not known:
        web.ahead = lambda _now: None                               # 連網頁的時間都量不到
    real, slow = web.press, [late, 0, 0, late, late, 0]

    def press():
        web.sleep(slow.pop(0) if slow else 0)
        web.logged_in = web.pc
        return real()
    web.press = press
    clock.start(new_duty("A", WED, 3), "pw")
    _run(clock, web)
    assert [kind for _at_, kind in web.rows] == [IN, OUT] * 3 and not notes
    assert min(_gaps(web)[::2]) >= 6 and min(_gaps(web)[1::2]) >= 30


@pytest.mark.parametrize("jump", [-300, -45, 45, 300])
def test_a_corrected_computer_clock_does_not_shorten_the_gap(make, jump):
    """登入之後、按下去之前，Windows 把電腦的時鐘校正了：網頁的時間沒有變。"""
    web = _Web(_at(23, "17:58"), -48.0)
    clock, notes = make(web)
    leave, turns = web.leave, []

    def correct():
        leave()
        turns.append(1)
        if len(turns) in (2, 3):                                    # 第一組的下班、第二組的上班
            web.pc += timedelta(seconds=jump)
            web.ahead_seconds -= jump
            web.logged_in = web.pc
    web.leave = correct
    clock.start(new_duty("A", WED, 2), "pw")
    _run(clock, web)
    assert [kind for _at_, kind in web.rows] == [IN, OUT] * 2 and not notes
    assert min(_gaps(web)[::2]) >= 6 and min(_gaps(web)[1::2]) >= 30


def test_the_measured_48_seconds_are_part_of_the_plan(make):
    """使用者 2026-12-26 實測：網頁比電腦慢 48 秒左右。"""
    web = _Web(_at(23, "17:58"), -48.0)
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 2), "pw")
    _run(clock, web)
    pressed = [at - timedelta(seconds=-48) for at, _kind in web.presses]
    assert timedelta(seconds=93) <= pressed[0] - WED < timedelta(seconds=100)
    assert _times(web) == ["18:00 上班", "18:07 下班", "18:38 上班", "18:45 下班"]


def test_a_web_clock_that_cannot_be_read_keeps_the_last_difference(make):
    web = _Web(_at(23, "17:58"), -200.0)
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=_at(23, "18:05"))
    web.ahead = lambda _now: None
    _run(clock, web)
    assert clock._ahead == timedelta(seconds=-200) and _times(web) == ["18:00 上班", "18:07 下班"]


def test_the_clock_out_counts_from_the_later_of_two_clock_ins(make):
    web = _Web(_at(23, "17:59"))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=_at(23, "18:03"))
    web.rows.append((_at(23, "18:04"), IN))
    _run(clock, web)
    assert _times(web) == ["18:00 上班", "18:04 上班", "18:11 下班"]


def test_a_gap_that_is_too_short_is_always_pointed_out(make):
    """網頁自己記錯、差太近：不管是誰打的都要說。"""
    web = _Web(_at(23, "17:59"))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 2), "pw")
    _run(clock, web, until=_at(23, "18:03"))
    clock._done(clock.duty, OUT, _at(23, "18:05"), web.pc)
    clock._done(clock.duty, IN, _at(23, "18:34"), web.pc)
    assert "不到 6 分鐘" in notes[0][1][0] and "不到 30 分鐘" in notes[1][1][0]


# ── 固定打卡優先，兩邊分開 ───────────────────────────────────────────
def _left(kind, start, end, mine=True):
    return [Regular(kind, _at(23, start), _at(23, end), mine)]


@pytest.mark.parametrize("kind, at, regulars, waits", [
    (IN, "20:50", _left(OUT, "21:00", "21:30"), False),         # 這一組 20:56 就打完
    (IN, "20:53", _left(OUT, "21:00", "21:30"), True),          # 下班會落在固定打卡的時段
    (OUT, "20:57", _left(OUT, "21:00", "21:30"), False),
    (OUT, "20:59", _left(OUT, "21:00", "21:30"), True),
    (OUT, "21:10", _left(OUT, "21:00", "21:30"), True),
    (OUT, "21:31", _left(OUT, "21:00", "21:30"), False),        # 固定打卡的時段過了
    (IN, "20:53", _left(OUT, "21:00", "21:30", mine=False), False),
    (IN, "20:59", _left(OUT, "21:00", "21:30", mine=False), True),      # 別人的也先打：瀏覽器只有一個
    (OUT, "07:00", _left(IN, "07:30", "08:00"), False),
    (OUT, "07:01", _left(IN, "07:30", "08:00"), True),          # 固定上班前 30 分鐘不能有下班
    (IN, "06:55", _left(IN, "07:30", "08:00"), True),
    (OUT, "07:01", _left(IN, "07:30", "08:00", mine=False), False),
    (IN, "18:00", [], False),
])
def test_the_regular_schedule_goes_first(kind, at, regulars, waits):
    assert must_wait(kind, _at(23, at), regulars) is waits


@pytest.mark.parametrize("start", ["20:30", "20:50", "20:54", "20:58", "21:00", "21:10"])
def test_the_regular_clock_out_is_made_as_if_the_duty_one_did_not_exist(make, start):
    """固定打卡看到時段內已經有下班紀錄就會跳過，所以它打完之前值班的下班不能落在裡面。"""
    web, done = _Web(_at(23, "20:20")), []
    real_sleep = web.sleep

    def sleep(seconds):                                             # 固定打卡自己跟著時間跑
        real_sleep(seconds)
        if web.pc >= _at(23, "21:01") and not done:
            assert not [at for at, kind in web.rows if kind == OUT and at >= _at(23, "21:00")]
            done.append(web.web_now.replace(second=0, microsecond=0))
            web.rows.append((done[0], OUT))

    web.sleep = sleep
    clock, notes = make(web, lambda _user, _now: [] if done else _left(OUT, "21:00", "21:30"))
    clock.start(new_duty("A", _at(23, start), 3), "pw")
    _run(clock, web)
    assert done and _at(23, "21:00") <= done[0] <= _at(23, "21:02")
    mine = [(at, kind) for at, kind in web.presses]
    assert [kind for _at_, kind in mine] == [IN, OUT] * 3 and not notes
    for at, kind in mine:                                           # 固定的下班之後也要隔 30 分鐘才上班
        assert kind == OUT or at < done[0] or at - done[0] >= REST


def test_an_open_clock_in_from_the_regular_schedule_does_not_stop_it(make):
    web = _Web(datetime(2026, 12, 23, 18, 20))
    web.rows = [(datetime(2026, 12, 23, 18, 10), IN)]
    clock, notes = make(web)
    clock.start(new_duty("A", datetime(2026, 12, 23, 18, 30), 1), "pw")
    _run(clock, web)
    assert _times(web)[1:] == ["18:30 上班", "18:37 下班"] and not notes


def test_what_is_left_of_the_regular_schedule(monkeypatch):
    import autoclock
    monkeypatch.setattr(autoclock, "load_config", lambda: [
        {"username": "A", "schedule": {"wed_pm_out": True, "wed_eve_out": True, "thu_am_in": True}},
        {"username": "B", "schedule": {"wed_eve_out": True}}, {"username": "C", "schedule": {"wed_eve_out": True}}])
    monkeypatch.setattr(autoclock, "_is_clock_done", lambda key, user: (key, user) == ("wed_pm_out", "A"))
    monkeypatch.setattr(autoclock, "_is_clock_click_pending", lambda _key, _user: False)
    monkeypatch.setattr(autoclock, "_is_auth_failed", lambda _key, user: user == "C")
    left = autoclock._regular_left_today("A", _at(23, "18:00"))
    assert left == _left(OUT, "21:00", "21:30") + _left(OUT, "21:00", "21:30", mine=False)
    assert autoclock._regular_left_today("A", _at(27, "18:00")) == []         # 週日沒有固定打卡


# ── 出錯的時候 ───────────────────────────────────────────────────────
def test_a_press_without_a_record_is_tried_three_times(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    web.records = False
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 3), "pw")
    _run(clock, web)
    times = [at for at, _kind in web.presses]
    assert len(times) == 3 and all(b - a >= timedelta(minutes=10) for a, b in zip(times, times[1:], strict=False))
    assert "按了 3 次" in notes[-1][1][0]


def test_a_press_that_was_lost_is_made_again(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    web.records = False
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 5))
    assert len(web.presses) == 1
    web.records = True
    _run(clock, web)
    assert [kind for _at_, kind in web.rows] == [IN, OUT] and web.rows[1][0] - web.rows[0][0] >= WORK and not notes


def test_a_clock_in_made_by_hand_is_used_instead_of_a_second_one(make):
    """沒打到，使用者自己去網頁打了上班：接著算 6 分鐘後下班，不會再打一張上班。"""
    web = _Web(datetime(2026, 12, 23, 18, 19))
    web.records, web.said = False, "請重新登入"
    clock, notes = make(web)
    clock.start(new_duty("A", _at(23, "18:20"), 2), "pw")
    _run(clock, web, until=_at(23, "18:23"))
    assert clock.text() == "值班打卡 0/2 組，18:21 已按上班，網頁還沒有紀錄（請重新登入）"
    web.rows.append((_at(23, "18:34"), IN))
    web.records = True
    _run(clock, web)
    assert _times(web) == ["18:34 上班", "18:41 下班", "19:12 上班", "19:19 下班"] and len(web.presses) == 4 and not notes


def test_a_page_that_logged_out_is_tried_again_at_once(make):
    """2026-12-23 實機：按下去那一刻網頁說閒置太久。確定沒打到，不必等 10 分鐘確認。"""
    web = _Web(datetime(2026, 12, 23, 18, 19))
    web.logged_out = 1
    clock, notes = make(web)
    clock.start(new_duty("A", _at(23, "18:20"), 1), "pw")
    _run(clock, web)
    assert [kind for _at_, kind in web.rows] == [IN, OUT] and web.rows[0][0] <= _at(23, "18:22") and not notes


@pytest.mark.parametrize("on_click", [True, False])
def test_the_idle_message_means_nothing_was_pressed(monkeypatch, on_click):
    from types import SimpleNamespace

    from selenium.common.exceptions import UnexpectedAlertPresentException

    from clock import duty_portal
    text, accepted = "閒置時間過長，將被導向登入畫面！", []

    def click(*_a):
        if on_click:
            raise UnexpectedAlertPresentException("x", alert_text=text)

    alert = SimpleNamespace(text=text, accept=lambda: accepted.append(1))
    monkeypatch.setattr(duty_portal, "WebDriverWait", lambda *_a: SimpleNamespace(until=lambda _c: alert))
    portal = DutyPortal(SimpleNamespace(execute_script=click), None, None, None, None, ValueError)
    portal._button = None
    with pytest.raises(NotPressed):
        portal.press()
    assert bool(accepted) is not on_click


def test_leaving_the_page_gets_past_a_waiting_message():
    from types import SimpleNamespace

    from selenium.common.exceptions import UnexpectedAlertPresentException, WebDriverException
    asked, problems = [], [UnexpectedAlertPresentException("x")]

    def get(url):
        asked.append(url)
        if problems:
            raise problems.pop()

    leave_page(SimpleNamespace(get=get))
    assert asked == ["about:blank"] * 2
    problems.append(WebDriverException("x"))
    leave_page(SimpleNamespace(get=get))
    assert len(asked) == 3                                          # 瀏覽器壞了就不再試


@pytest.mark.parametrize("behind", [16, 24, 40])
def test_the_records_are_never_five_minutes_apart(make, behind):
    """2026-12-23 實機：網頁慢 46 秒，寫進紀錄的再慢一點，18:28 上班、18:33 下班只差 5 分鐘。"""
    web = _Web(_at(23, "17:58"), -46.0)
    web.behind = behind
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 21), "pw")
    _run(clock, web)                                                # 間隔不夠的話，假網頁自己會喊
    assert len(web.rows) == 42 and web.rows[0][0] == WED and web.rows[-1][0] <= _at(24, "07:00") and not notes


def test_a_clock_out_made_by_hand_is_used_instead_of_a_second_one(make):
    web = _Web(_at(23, "17:58"), -46.0)
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 2), "pw")
    _run(clock, web, until=_at(23, "18:04"))
    web.rows.append((_at(23, "18:07"), OUT))                        # 程式按之前，使用者自己先打了下班
    web.pc = _at(23, "18:08:30")
    _run(clock, web)
    assert [kind for _t, kind in web.rows] == [IN, OUT] * 2 and len(web.presses) == 3 and not notes
    assert web.rows[2][0] >= _at(23, "18:37")


def test_a_clock_in_made_by_hand_first_is_used(make):
    web = _Web(_at(23, "18:19"), -46.0)
    web.rows.append((_at(23, "18:20"), IN))
    clock, notes = make(web)
    clock.start(new_duty("A", _at(23, "18:20"), 1), "pw")
    _run(clock, web)
    assert _times(web)[0] == "18:20 上班" and [kind for _t, kind in web.rows] == [IN, OUT]
    assert web.rows[1][0] >= _at(23, "18:26") and not notes


def test_what_the_page_said_is_passed_on_when_it_gives_up(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    web.records, web.said = False, "請重新登入"
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web)
    assert "請重新登入" in "".join(notes[-1][1])


def test_an_unreadable_page_never_leads_to_a_second_press(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    web.records = False
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 2))
    web.down = True
    _run(clock, web, until=datetime(2026, 12, 23, 19, 30))
    assert len(web.presses) == 1
    web.down, web.records = False, True
    web.rows.append((WED, IN))                                      # 恢復後看得到：當時其實有打到
    _run(clock, web)
    assert [kind for _at_, kind in web.presses] == [IN, OUT]


def test_a_late_record_is_accepted_after_a_restart(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    web.records = False
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 2))
    again, _notes = make(web)
    again.resume()                                                  # 程式重開
    assert again.duty is not None and again.duty.clicked is not None and again._password == "pw"
    web.records = True
    web.rows.append((WED, IN))
    _run(again, web)
    assert _times(web) == ["18:00 上班", "18:07 下班"] and len(web.presses) == 2


def test_nothing_is_pressed_when_progress_cannot_be_saved(make, monkeypatch):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    monkeypatch.setattr(duty_clock, "atomic_write_json", lambda *_a: (_ for _ in ()).throw(RuntimeError("磁碟滿了")))
    _run(clock, web, until=datetime(2026, 12, 23, 20, 0))
    assert not web.presses and not notes and clock.duty.clicked is None


def test_a_wrong_password_stops_at_once(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    web.refuse = True
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web)
    assert not web.presses and "密碼不對" in notes[-1][1][0]


@pytest.mark.parametrize("back, groups", [
    (_at(23, "18:20"), 3), (_at(24, "02:00"), 3), (_at(24, "06:00"), 2), (_at(24, "06:58"), 0)])
def test_missed_groups_are_made_up_in_pairs(make, back, groups):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 3), "pw")
    web.pc = back                                                   # 這段時間網站連不上或電腦在睡
    _run(clock, web)
    assert [kind for _at_, kind in web.rows] == [IN, OUT] * groups and not notes
    assert all(back - timedelta(minutes=1) <= at <= _at(24, "07:00") for at, _kind in web.rows)
    for (at_in, _), (at_out, _) in zip(web.rows[::2], web.rows[1::2], strict=True):
        assert WORK <= at_out - at_in <= WORK + timedelta(minutes=1)


@pytest.mark.parametrize("now, enough", [("06:53", True), ("06:54", False)])
def test_a_web_clock_that_agrees_is_not_taken_for_an_unknown_one(make, now, enough):
    clock, _notes = make(_Web(_at(24, now)))
    clock._ahead = timedelta(0)
    assert (clock._if_pressed_now() + WORK <= _at(24, "07:00")) is enough


@pytest.mark.parametrize("back", [_at(23, "20:00"), _at(24, "07:05")])
def test_a_missing_clock_out_is_made_up(make, back):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 2))
    web.pc = back
    _run(clock, web)
    assert [kind for _at_, kind in web.rows] == [IN, OUT] and web.rows[1][0] >= back - timedelta(minutes=1) and not notes


def test_a_clock_out_is_not_made_up_inside_the_next_working_day(make):
    """早上固定的上班已經打了：再補下班，會變成把今天的班打下班。"""
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 2))
    web.pc = _at(24, "09:00")
    web.rows.append((_at(24, "07:31"), IN))
    _run(clock, web)
    assert len(web.presses) == 1 and "現在不要打下班" in "".join(notes[-1][1])


def test_turning_it_off_just_before_the_press(make):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    real = web.prepare
    web.prepare = lambda kind: (real(kind), clock.stop())
    _run(clock, web)
    assert not web.presses and not clock._file.exists()


def test_a_file_that_cannot_be_deleted_does_not_start_again(make, monkeypatch):
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    monkeypatch.setattr(type(clock._file), "unlink", lambda *_a, **_k: (_ for _ in ()).throw(PermissionError))
    clock.stop()
    again, _notes = make(web)
    again.resume()
    assert again.duty is None


def test_the_password_is_not_written_in_the_clear(make):
    web = _Web(datetime(2026, 12, 23, 17, 0))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "secret-pw")
    assert "secret-pw" not in clock._file.read_text(encoding="utf-8")


def test_progress_survives_saving():
    duty = new_duty("A", WED, 3)
    duty.last_in, duty.clicked, duty.before = WED, WED, [WED.isoformat()]
    assert Duty.from_dict(duty.to_dict()) == duty


# ── 網頁 ─────────────────────────────────────────────────────────────
def test_the_time_on_the_page():
    near = datetime(2026, 12, 23, 18, 1, 0)
    assert web_time("115年12月23日 18:00:30", near) == near - timedelta(seconds=30)
    assert web_time("115年12月23日 星期三 下午 06:00:30", near) == near - timedelta(seconds=30)
    assert web_time("115年12月23日 18時00分30秒", near) == near - timedelta(seconds=30)
    assert web_time("115年12月23日", near) is None and web_time("18:00", near) is None
    midnight = datetime(2026, 12, 24, 0, 0, 10)
    assert web_time("23:59:40", midnight) == midnight - timedelta(seconds=30)
    assert web_clock_text(timedelta(seconds=-30)) == "打卡網頁比電腦慢 30 秒"


@pytest.mark.parametrize("texts, received, expected", [
    (["115年12月23日 18:00:26"] * 2, _at(23, "18:00:56"), -30),                       # 停著的時間：和網頁送來的時候比
    (["115年12月23日 18:00:29", "115年12月23日 18:00:30"], _at(23, "18:00:56"), -30),  # 自己會走的時間：和現在比
])
def test_the_difference_is_measured_against_the_right_moment(monkeypatch, texts, received, expected):
    from types import SimpleNamespace

    from clock import duty_portal
    monkeypatch.setattr(duty_portal.time, "sleep", lambda _s: None)
    shown = iter(texts)
    driver = SimpleNamespace(find_element=lambda *_a: SimpleNamespace(text=next(shown)),
                             execute_script=lambda _s: received.timestamp() * 1000)
    portal = DutyPortal(driver, None, None, None, lambda key: ("id", key), ValueError)
    assert portal.ahead(lambda: _at(23, "18:01:00")) == timedelta(seconds=expected)


@pytest.mark.parametrize("rows", [None, [["1151223", "18:00", "上班"]], [["2026/12/23", "1800", "上班"]]])
def test_an_unreadable_table_is_not_an_empty_one(rows):
    driver = type("D", (), {"execute_script": lambda *_a: rows})()
    portal = DutyPortal(driver, None, None, None, None, ValueError)
    with pytest.raises(Exception, match="打卡紀錄"):
        portal.swipes()
    driver.__class__.execute_script = lambda *_a: [["1151223", "1800", " 上班 "]]
    assert portal.swipes() == [(WED, IN)]


# ── 小視窗和選單 ─────────────────────────────────────────────────────
class _Clock:
    def __init__(self, answer):
        self.answer, self.started, self.busy = answer, [], set()

    def check(self, *_a):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def start(self, duty, password):
        self.started.append((duty.username, duty.count, password))


class _group:
    """選單只看有哪些在打、哪些打完了。"""

    def __init__(self, *clocks):
        self.clocks, self.text = clocks, clocks[0].text

    running = property(lambda self: [(c, c.duty, "") for c in self.clocks if c.duty])
    lasts = property(lambda self: [(c, *c.last) for c in self.clocks if c.last])


def _dialog(tk_root, clock, done=None):
    import tkinter as tk

    from clock.duty_dialog import DutyDialog
    window = tk.Toplevel(tk_root)
    return DutyDialog(window, clock, {"A": "pw"}, lambda *a: done.append(a) if done is not None else None,
                      now=lambda: datetime(2026, 12, 23, 14, 0))


def _wait(dialog, until):
    import time
    end = time.monotonic() + 30
    while not until() and time.monotonic() < end:
        dialog.window.update()
        time.sleep(0.02)
    assert until()


def test_the_window_shows_the_plan_and_starts_only_after_logging_in(tk_root):
    clock, done = _Clock(timedelta(seconds=-31)), []
    dialog = _dialog(tk_root, clock, done)
    rows = [dialog.table.item(i, "values") for i in dialog.table.get_children()]
    assert [str(row[1])[-5:] + " " + str(row[2]) for row in rows] == ["18:00 18:07", "18:38 18:45", "19:16 19:23"]
    assert dialog._chosen() == ["A"]                                # 只有一個帳號：自動勾起來
    dialog.go.invoke()
    assert not clock.started
    _wait(dialog, lambda: bool(done))
    assert clock.started == [("A", 3, "pw")] and done[0][1] == "打卡網頁比電腦慢 31 秒"


@pytest.mark.parametrize("problem, words", [(DutyRefused("x"), "密碼不對"), (RuntimeError("x"), "連不上")])
def test_a_failed_login_does_not_start(tk_root, problem, words):
    clock = _Clock(problem)
    dialog = _dialog(tk_root, clock)
    dialog.go.invoke()
    _wait(dialog, lambda: words in str(dialog.note.cget("text")))
    assert not clock.started and not dialog.go.instate(["disabled"])
    dialog.window.destroy()


def test_any_account_can_be_typed(tk_root):
    clock, done = _Clock(None), []
    dialog = _dialog(tk_root, clock, done)
    dialog.ticks["A"].set(False)
    dialog.user.set("B23")
    assert not dialog.add_account() and "密碼" in str(dialog.note.cget("text"))
    dialog.password.set("own")
    dialog.go.invoke()                                              # 忘了按「加入」也算
    _wait(dialog, lambda: bool(done))
    assert clock.started == [("B23", 3, "own")]


def test_choosing_a_weekend_day_changes_the_first_time(tk_root):
    clock, done = _Clock(None), []
    dialog = _dialog(tk_root, clock, done)
    dialog.day.set(next(text for text in dialog._days if text.startswith("12/26")))
    assert dialog.rows[0].at.get() == "08:00"
    assert "12/26 週六" in str(dialog.table.item(dialog.table.get_children()[0], "values")[1])
    dialog.go.invoke()
    _wait(dialog, lambda: bool(done))
    assert done[0][0][0].start == _at(26, "08:00") and done[0][0][0].end == _at(27, "07:00")


@pytest.mark.parametrize("start, count", [("17:00", "3"), ("18:00", "99"), ("18:00", ""), ("", "3")])
def test_a_wrong_plan_cannot_be_started(tk_root, start, count):
    clock = _Clock(None)
    dialog = _dialog(tk_root, clock)
    dialog.rows[0].at.set(start)
    dialog.rows[0].count.set(count)
    dialog.go.invoke()
    assert not dialog.table.get_children() and not dialog.go.instate(["disabled"])
    dialog.window.destroy()


def test_the_menu_text_follows_the_state(make):
    from clock.duty_menu import DutyMenu
    web = _Web(datetime(2026, 12, 23, 17, 0))
    clock, _notes = make(web)
    menu = DutyMenu(_group(clock), list, lambda *_a: None)
    assert not menu.on() and not menu.ended()
    clock.start(new_duty("A", WED, 3), "pw")
    assert menu.on() and menu.label() == "值班打卡進度與停止（0/3 組，下一張 18:00 上班）"
    menu._ask_and_stop(clock)
    assert clock.duty is None and not menu.on() and menu.ended()


@pytest.mark.parametrize("answer, still_on", [(7, True), (6, False)])
def test_closing_between_in_and_out_asks_first(make, monkeypatch, answer, still_on):
    from types import SimpleNamespace

    from clock import duty_menu
    asked = []
    box = SimpleNamespace(MessageBoxW=lambda _h, text, *_a: asked.append(text) or answer)
    monkeypatch.setattr(duty_menu, "ctypes", SimpleNamespace(windll=SimpleNamespace(user32=box)))
    web = _Web(datetime(2026, 12, 23, 17, 59))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 2))
    duty_menu.DutyMenu(_group(clock), list, lambda *_a: None)._ask_and_stop(clock)
    assert "18:00 的上班還沒有打下班" in asked[0] and (clock.duty is not None) is still_on


def test_the_browser_is_borrowed_and_always_given_back(monkeypatch):
    import autoclock
    from types import SimpleNamespace
    left = []
    monkeypatch.setattr(autoclock, "_get_or_create_clock_driver", lambda: SimpleNamespace(get=left.append))
    pool = autoclock._persistent_driver_pool
    with pytest.raises(RuntimeError, match="中途"), autoclock._duty_session():
        assert pool["in_use"] and autoclock._active_clock_task_age()[0] == "duty"     # 重啟要求會等它做完
        raise RuntimeError("中途")
    assert left == ["about:blank"]
    assert not pool["in_use"] and autoclock._active_clock_task_age()[0] is None
    monkeypatch.setattr(autoclock, "_get_or_create_clock_driver", lambda: None)
    with pytest.raises(RuntimeError, match="Chrome"), autoclock._duty_session():
        pass


def test_the_log_can_be_opened_from_the_menu(monkeypatch):
    import autoclock
    opened, told = [], []
    monkeypatch.setattr(autoclock.subprocess, "Popen", opened.append)
    monkeypatch.setattr(autoclock, "notify_clock_failure", lambda title, lines: told.append((title, lines)))
    autoclock.open_log()
    assert opened == [["notepad.exe", str(autoclock.LOG_FILE)]] and not told
    monkeypatch.setattr(autoclock.subprocess, "Popen", lambda _a: (_ for _ in ()).throw(OSError))
    autoclock.open_log()
    assert str(autoclock.LOG_FILE) in told[0][1][0]


# ── 進度視窗、失敗原因 ───────────────────────────────────────────────
def test_every_card_says_what_happened(make):
    web = _Web(_at(23, "17:58"), -46.0)
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 3), "pw")
    assert card_texts(clock.duty) == [("18:00 下一張", "約 18:07"), ("約 18:38", "約 18:45"), ("約 19:16", "約 19:23")]
    _run(clock, web, until=_at(23, "18:04"))
    web.rows.append((_at(23, "18:07"), OUT))                        # 使用者自己打的
    web.pc = _at(23, "18:08:30")
    _run(clock, web, until=_at(23, "18:20"))
    duty = clock.duty
    assert card_texts(duty) == [("18:00 已記錄", "18:07 自己打的"), ("18:38 下一張", "約 18:45"), ("約 19:16", "約 19:23")]
    duty.clicked = _at(23, "18:39")
    assert card_texts(duty)[1] == ("18:39 已按，等網頁紀錄", "約 18:45")
    assert card_texts(duty, ended=True)[1:] == [("18:39 已按，沒有看到紀錄", "沒有打"), ("沒有打", "沒有打")]


def test_cards_that_no_longer_fit_and_cards_from_an_older_version():
    duty = new_duty("A", _at(24, "06:00"), 2)
    duty.last_in = _at(24, "06:20")
    assert card_texts(duty) == [("已記錄", "06:27 下一張"), ("來不及打", "來不及打")]       # 舊版沒有記每一張的時間
    old = {k: v for k, v in duty.to_dict().items() if k != "cards"}
    assert Duty.from_dict(old).cards == []


def test_the_result_of_the_last_shift_is_kept_without_the_account(make, tmp_path):
    web = _Web(_at(23, "17:58"), -46.0)
    clock, _notes = make(web)
    clock.start(new_duty("SECRET", WED, 1), "pw-secret")
    _run(clock, web)
    text = (tmp_path / "duty_last.json").read_text(encoding="utf-8")
    assert "SECRET" not in text and "secret" not in text and "…ET" in text        # 好幾個帳號時分得出是誰的
    duty, why = make(web)[0].last                                   # 重開程式也看得到
    assert why == "全部打完" and card_texts(duty, ended=True) == [("18:00 已記錄", "18:07 已記錄")]
    (tmp_path / "duty_last.json").write_text('{"why": 1}', encoding="utf-8")
    assert make(web)[0].last is None


@pytest.mark.parametrize("message, words", [
    ("unknown error: net::ERR_NAME_NOT_RESOLVED", "這台電腦連不到院內網路（ERR_NAME_NOT_RESOLVED）"),
    ("unknown error: net::ERR_CONNECTION_RESET", "打卡網頁沒有回應（ERR_CONNECTION_RESET）")])
def test_the_real_reason_of_a_failed_login_is_told(monkeypatch, message, words):
    from types import SimpleNamespace

    from selenium.common.exceptions import WebDriverException

    import autoclock
    from clock.trouble import plain

    def get(_url):
        raise WebDriverException(message)

    monkeypatch.setattr(autoclock, "exponential_backoff_sleep", lambda *_a, **_k: None)
    with pytest.raises(RuntimeError, match="多次登入失敗") as failed:
        autoclock.login(SimpleNamespace(get=get, refresh=lambda: None), None, "A", "pw")
    assert plain(failed.value) == words and words in str(failed.value)


def test_trouble_is_shown_and_cleared(make, monkeypatch):
    web = _Web(_at(23, "18:01"))
    clock, _notes = make(web)
    web.down = True
    clock.start(new_duty("A", WED, 1), "pw")
    seen = []

    def wait(_pause):
        seen.append(clock.trouble)
        web.down = False
        if len(seen) == 2:
            clock.stop()

    monkeypatch.setattr(clock._wake, "wait", wait)
    clock._run(clock.duty)
    assert "RuntimeError" in seen[0][1] and seen[1] is None


def _status(tk_root, clock, **more):
    import tkinter as tk

    from clock.duty_status import DutyStatus
    return DutyStatus(tk.Toplevel(tk_root), [(clock, clock.duty, "")], **more)


def test_the_progress_window_follows_the_clock(tk_root, make):
    web = _Web(_at(23, "17:58"), -46.0)
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 2), "pw")
    view = _status(tk_root, clock, stop=lambda one: one.stop())

    def rows():
        return [tuple(str(v) for v in view.table.item(i, "values")) for i in view.table.get_children()]

    assert rows()[0] == ("1", "18:00 下一張", "約 18:07") and "下一張" in view.head.cget("text")
    assert "18:01:31" in view.more.cget("text") or "18:01:30" in view.more.cget("text")
    _run(clock, web, until=_at(23, "18:10"))
    clock.trouble = _at(23, "18:10"), "打卡網頁沒有回應（ERR_CONNECTION_RESET）"
    view._again()
    assert rows()[0] == ("1", "18:00 已記錄", "18:07 已記錄") and "完成 1／2 組" in view.count.cget("text")
    assert "18:10 打卡網頁沒有回應" in view.more.cget("text") and "會自動再試" in view.more.cget("text")
    view.stop.invoke()
    assert clock.duty is None and rows()[1] == ("2", "沒有打", "沒有打") and "已結束" in view.head.cget("text")
    assert view.stop.instate(["disabled"])
    view.window.destroy()


def test_an_open_clock_in_is_pointed_out_after_stopping(make):
    from clock.duty_status import progress
    web = _Web(_at(23, "17:58"), -46.0)
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 2), "pw")
    _run(clock, web, until=_at(23, "18:04"))
    duty = clock.duty
    clock.stop()
    head, more, careful = progress(clock, duty, clock.last[1])
    assert "已結束" in head and "18:00 的上班還沒有下班" in more and careful


def test_the_menu_opens_the_progress_while_it_runs(make, monkeypatch):
    from clock.duty_menu import DutyMenu
    web = _Web(_at(23, "17:58"))
    clock, _notes = make(web)
    menu, opened = DutyMenu(_group(clock), list, lambda *_a: None), []
    monkeypatch.setattr(menu, "_start", lambda work: opened.append(work.__name__))
    menu.clicked()
    clock.start(new_duty("A", WED, 1), "pw")
    menu.progress_clicked()
    menu.last_clicked()
    assert opened == ["_ask_and_start", "_show_progress", "_show_last"]


def test_choosing_another_entry_changes_the_open_window(make):
    from clock.duty_menu import DutyMenu
    clock, _notes = make(_Web(_at(23, "17:58")))
    menu, opened = DutyMenu(_group(clock), list, lambda *_a: None), []

    class Window:                                                   # 只記下選單對視窗做了什麼
        def after(self, _ms, call, *args):
            self.next = lambda: call(*args)

        def destroy(self):
            opened.append("closed")

        def deiconify(self):
            opened.append("raised")

        lift = focus_force = lambda self: None

        def mainloop(self):
            for work in (menu._show_last, menu._show_progress):     # 同一項，再來是另一項
                threading.Thread(target=menu._once, args=(work,)).start()
                while menu._asked != work:
                    pass
                self.next()

    def last():
        opened.append("last")
        menu._run(Window())

    menu._show_last, menu._show_progress = last, lambda: opened.append("progress")
    menu._once(menu._show_last)
    assert opened == ["last", "raised", "closed", "progress"] and not menu._open.locked()


# ── 2026-12-24 補審 ──────────────────────────────────────────────────
def test_a_finished_night_is_not_continued_after_a_crash(make):
    web = _Web(_at(23, "17:58"))
    clock, _notes = make(web)
    duty = new_duty("A", WED, 1)
    duty.last_in, duty.last_out, duty.done = _at(23, "18:00"), _at(23, "18:07"), 1
    clock.start(duty, "pw")
    web.pc = _at(23, "18:50")
    _run(clock, web)
    assert not web.presses and clock.last[1] == "全部打完"


def test_a_late_clock_out_does_not_end_a_newer_shift_of_the_same_night(make):
    web = _Web(_at(23, "17:59"))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 3), "pw")
    _run(clock, web, until=_at(23, "18:03"))
    web.pc = _at(23, "22:00")
    web.rows.append((_at(23, "21:01"), IN))
    _run(clock, web)
    assert len(web.presses) == 1 and "21:01 已經有新的上班紀錄" in notes[-1][1][0]
    from clock.duty_status import progress
    assert "現在不要打下班" in progress(clock, *clock.last)[1]
    assert DutyClock(clock._file, web.session, lambda *_a: None).last[0].newer_in == _at(23, "21:01")


def test_the_same_clock_in_recorded_twice_still_gets_its_clock_out(make):
    web = _Web(_at(23, "17:59"))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=_at(23, "18:03"))
    web.rows.insert(0, (_at(23, "18:01"), IN))
    _run(clock, web)
    assert _times(web)[-1].endswith(OUT) and clock.last[1] == "全部打完"


def test_a_login_that_takes_too_long_does_not_open_a_round_that_cannot_end(make):
    web = _Web(_at(24, "06:45"))
    clock, _notes = make(web)
    duty = new_duty("A", WED, 1)
    clock.start(duty, "pw")
    real = web.prepare
    web.prepare = lambda kind: (real(kind), web.sleep(10 * 60))      # 電腦睡著
    _run(clock, web)
    assert not web.presses and "來不及" in clock.last[1]


def test_a_clock_in_made_by_hand_exactly_thirty_minutes_later_is_used(make):
    web = _Web(_at(23, "17:59"))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 2), "pw")
    _run(clock, web, until=_at(23, "18:12"))
    out = web.rows[-1][0]
    web.rows.append((out + LEAST_REST, IN))
    web.pc = out + LEAST_REST + timedelta(minutes=1)
    _run(clock, web)
    assert [what for _at_, what in web.rows] == [IN, OUT, IN, OUT] and len(web.presses) == 3


def test_a_clock_out_made_too_early_by_hand_is_pointed_out(make):
    web = _Web(_at(23, "17:59"))
    clock, notes = make(web)
    clock.start(new_duty("A", WED, 1), "pw")
    _run(clock, web, until=_at(23, "18:03"))
    web.rows.append((web.rows[0][0] + timedelta(minutes=5), OUT))
    web.pc = _at(23, "18:06")
    _run(clock, web)
    assert len(web.presses) == 1 and "不到 6 分鐘" in notes[0][1][0]


def test_a_record_that_appears_after_stopping_is_kept_for_the_result(make):
    web = _Web(_at(23, "17:59"))
    clock, _notes = make(web)
    duty = new_duty("A", WED, 1)
    clock.start(duty, "pw")
    real = web.press

    def press():
        said = real()
        clock.stop()
        return said

    web.press = press
    _run(clock, web)
    kept = DutyClock(clock._file, web.session, lambda *_a: None).last[0]
    assert kept.clicked is None and len(kept.cards) == 1 and not clock._file.exists()


def test_the_last_try_does_not_promise_another(make):
    from clock.duty_status import progress
    clock, _notes = make(_Web(_at(23, "17:59")))
    duty = new_duty("A", WED, 1)
    duty.clicked = _at(23, "18:01")
    assert "再按一次" in progress(clock, duty)[1]
    duty.tries = 2
    assert "再按一次" not in progress(clock, duty)[1] and "停止" in progress(clock, duty)[1]


def test_changing_the_form_while_logging_in_starts_nothing(tk_root):
    clock, done = _Clock(timedelta(seconds=-31)), []
    dialog = _dialog(tk_root, clock, done)
    dialog.go.invoke()
    dialog.rows[0].count.set("1")
    _wait(dialog, lambda: "改了內容" in dialog.note.cget("text"))
    assert not clock.started and not done
    dialog.go.invoke()
    _wait(dialog, lambda: bool(done))
    assert clock.started == [("A", 1, "pw")]


# ── 平常的自動打卡 ───────────────────────────────────────────────────
def test_the_regular_clock_presses_again_only_when_the_page_had_logged_out(monkeypatch):
    from datetime import time

    import autoclock
    from test_clock_action_state_2026_09_24 import _FakePortal

    class Portal(_FakePortal):
        def accept_alert(self, *_a):
            if self.submits == 1:
                raise NotPressed("閒置時間過長")
            return "刷卡失敗，請洽資訊室"

    told, today = [], {}
    for name in ("_clock_click_pending", "_page_said", "_told_not_recorded"):
        monkeypatch.setattr(autoclock, name, dict(today))
    monkeypatch.setattr(autoclock, "_clock_state_persistence_enabled", True)
    monkeypatch.setattr(autoclock, "_save_clock_state", lambda: True)
    monkeypatch.setattr(autoclock, "_clock_window_passed", lambda *_a, **_k: False)
    monkeypatch.setattr(autoclock.time_module, "sleep", lambda _s: None)
    monkeypatch.setattr(autoclock, "notify_clock_failure", lambda title, lines, *_a: told.append((title, lines)))
    monkeypatch.setattr(autoclock, "_clicks", Clicks())
    monkeypatch.setattr(autoclock, "_clock_now", lambda: datetime(2026, 12, 23, 17, 5))
    portal = Portal()
    portal.reads = iter([[]] * 5)
    args = (None, None, {"username": "A", "password": "x"}, False, time(17, 0), time(17, 30))
    for _minute in range(3):
        autoclock._perform_clock_action_locked(*args, task_label="wed_pm_out", portal=portal)
    assert portal.submits == 2                                      # 第一下沒打到才再按；第二下不確定，要隔 10 分鐘
    assert len(told) == 1 and "17:15 還是沒有" in told[0][1][1] and "刷卡失敗" in told[0][1][2]


def test_the_regular_clock_presses_again_after_ten_minutes_without_a_record(monkeypatch):
    """使用者定案（2026-12-23）：隔 10 分鐘、確定沒有紀錄才再按，一個時段最多 3 次。"""
    from datetime import time

    import autoclock
    from test_clock_action_state_2026_09_24 import _FakePortal

    told, now = [], [datetime(2026, 12, 23, 17, 1)]
    for name in ("_clock_click_pending", "_page_said", "_told_not_recorded", "_clock_done"):
        monkeypatch.setattr(autoclock, name, {})
    monkeypatch.setattr(autoclock, "_clicks", Clicks())
    monkeypatch.setattr(autoclock, "_clock_state_persistence_enabled", True)
    monkeypatch.setattr(autoclock, "_save_clock_state", lambda: True)
    monkeypatch.setattr(autoclock, "_clock_now", lambda: now[0])
    monkeypatch.setattr(autoclock.time_module, "sleep", lambda _s: None)
    monkeypatch.setattr(autoclock, "notify_clock_failure", lambda title, lines, *_a: told.append(lines[1]))
    portal, pressed = _FakePortal(), []
    account = {"username": "A", "password": "x"}

    def each_minute(swipes=()):
        while now[0] < datetime(2026, 12, 23, 17, 30):
            before = portal.submits
            portal.reads = iter([list(swipes)] * 9)
            autoclock._perform_clock_action_locked(None, None, account, False, time(17, 0), time(17, 30),
                                                   task_label="wed_pm_out", portal=portal)
            if portal.submits > before:
                pressed.append(f"{now[0]:%H:%M}")
            now[0] += timedelta(minutes=1)

    each_minute()
    assert pressed == ["17:01", "17:11", "17:21"]
    assert len(told) == 2 and "17:11 還是沒有" in told[0] and "不會再按" in told[1] and "17:30 以前" in told[1]

    # 網頁記的時間比電腦慢：16:59 那一筆就是 17:01 按的，不能再按
    pressed.clear()
    autoclock._clock_click_pending.clear()
    monkeypatch.setattr(autoclock, "_clicks", Clicks())
    now[0] = datetime(2026, 12, 23, 17, 1)
    autoclock._mark_clock_click_pending("wed_pm_out", "A")
    now[0] += timedelta(minutes=1)
    told.clear()
    autoclock._told_not_recorded.clear()
    each_minute([("1659", "下班")])
    assert pressed == [] and len(told) == 1 and "不會再按" in told[0]         # 不可以答應會再按


def test_clicks_survive_a_restart_and_ignore_broken_entries():
    now, key = datetime(2026, 12, 23, 17, 1), ("wed_pm_out", "A")
    before, after = Clicks(), Clicks()
    before.add(key, now)
    saved = before.dump(now)
    after.load([*saved, ["x"], ["k", "u", "bad", 1], ["k", "u", None, 1], 5], now + timedelta(minutes=3))
    assert after.next_at(key, now) == now + timedelta(minutes=10)
    assert after.due(key, now + timedelta(minutes=9)) is None and after.due(key, now + timedelta(minutes=10))
    assert after.next_at(("k", "u"), now) is None
    after.undo(key)                                                 # 這一次確定沒按到，不算次數
    assert after.pressed_at(key, now) is None
    assert before.next_at(key, now + timedelta(days=1)) is None     # 昨天的不算
