# -*- coding: utf-8 -*-
"""打卡狀態燈號（`cmuh_common.clock_status`）：實際執行，不連打卡網站、不開 Chrome。"""
import base64
import json
import queue
import sys
import threading
import types
from concurrent.futures import Future
from datetime import date

import pytest

from cmuh_common import clock_status as cs
from cmuh_common.bounded_executor import RejectedExecutionError

GREEN, RED, GRAY, YELLOW = "#00C853", "#D50000", "gray", "yellow"


class _Canvas:
    def __init__(self):
        self.colors, self.texts = {}, {}

    def itemconfig(self, tag, fill=None, outline=None, text=None):
        if text is not None:
            self.texts[tag] = text
            return
        assert fill == outline
        self.colors[tag] = fill


class _Root:
    def __init__(self):
        self.timers, self.cancelled = {}, []

    def after(self, ms, fn):
        key = f"after#{len(self.timers)}"
        self.timers[key] = (ms, fn)
        return key

    def after_cancel(self, key):
        self.cancelled.append(key)


class _Pool:
    """背景執行緒池的替身：先記下工作，由測試決定何時執行。"""

    def __init__(self, reject=False):
        self.jobs, self.reject = [], reject

    def submit(self, fn):
        future = Future()
        if self.reject:
            future.set_exception(RejectedExecutionError("full"))
        else:
            self.jobs.append(fn)
        return future


class _App(cs.ClockStatusMixin):
    def __init__(self, reject=False):
        self.root, self.clock_canvas = _Root(), _Canvas()
        self.ui_queue, self.bg_executor = queue.Queue(), _Pool(reject)
        self.light_in, self.light_out = 1, 2
        self.text_in, self.text_out = 3, 4
        self.val_out_of_hospital = False
        self._clock_status_worker_running = False
        self._clock_status_generation = 0
        self._clock_status_retry_count = 0
        self._clock_status_retry_after_id = None

    def drain(self):
        """照主程式的做法把訊息交給燈號；回傳處理了哪些內容。"""
        seen = []
        while not self.ui_queue.empty():
            message = self.ui_queue.get_nowait()
            seen.append(message.status_data)
            self._on_clock_status_message(message.status_data, message.generation)
        return seen

    @property
    def lights(self):
        return self.clock_canvas.colors.get(1), self.clock_canvas.colors.get(2)

    @property
    def words(self):
        return self.clock_canvas.texts.get(3), self.clock_canvas.texts.get(4)


@pytest.fixture
def credentials(tmp_path, monkeypatch):
    path = tmp_path / "credentials.json"
    monkeypatch.setattr(cs, "get_conf_path", lambda name: str(tmp_path / name))

    def save(user, password):
        path.write_text(json.dumps({
            "u": base64.b64encode(user.encode()).decode(),
            "p": base64.b64encode(password.encode()).decode()}), encoding="utf-8")
    save("tester", "secret")
    return types.SimpleNamespace(path=path, save=save)


def _answer(monkeypatch, *results):
    calls, left = [], list(results)

    def fake(user, password):
        calls.append((user, password))
        value = left.pop(0)
        if isinstance(value, Exception):
            raise value
        return value
    monkeypatch.setattr(cs, "_get_swipe_status_from_web", fake)
    return calls


# ── 查詢一輪 ────────────────────────────────────────────────────────────────

def test_a_query_turns_yellow_then_shows_the_result(credentials, monkeypatch):
    calls = _answer(monkeypatch, {"上班": True, "下班": None})
    app = _App()

    app.update_clock_status_from_web()
    assert app.drain() == ["querying"] and app.lights == (YELLOW, YELLOW)
    assert app._clock_status_worker_running

    app.bg_executor.jobs[0]()
    app.drain()
    assert calls == [("tester", "secret")]
    assert app.lights == (GREEN, GRAY)
    assert not app._clock_status_worker_running


@pytest.mark.parametrize("data,lights", [
    ({"上班": True, "下班": True}, (GREEN, GREEN)),
    ({"上班": False, "下班": None}, (RED, GRAY)),
    ({"上班": None, "下班": False}, (GRAY, RED)),
])
def test_light_colours(data, lights):
    app = _App()
    app._update_clock_status_ui(data)
    assert app.lights == lights


def test_an_unexpected_payload_leaves_the_lights_alone():
    app = _App()
    app._update_clock_status_ui(["not", "a", "dict"])
    assert app.lights == (None, None)


def test_a_second_request_while_one_is_running_is_ignored(credentials):
    app = _App()
    app.update_clock_status_from_web()
    app.update_clock_status_from_web()
    assert len(app.bg_executor.jobs) == 1


def test_a_stuck_query_is_replaced_and_its_late_result_is_dropped(credentials, monkeypatch):
    _answer(monkeypatch, {"上班": True, "下班": True}, {"上班": False, "下班": False})
    discarded = []
    monkeypatch.setattr(cs, "_discard_status_driver", lambda *a: discarded.append(a))
    app = _App()
    app.update_clock_status_from_web()
    app._clock_status_worker_started_at -= cs._CLOCK_WORKER_MAX_AGE_SEC + 1

    app.update_clock_status_from_web()
    assert discarded == [()], "要先丟掉卡住的 Chrome，新的一輪才不會跟著卡住"
    old, new = app.bg_executor.jobs
    new()
    app.drain()
    assert app.lights == (GREEN, GREEN)
    old()                       # 卡住的那輪晚到
    app.drain()
    assert app.lights == (GREEN, GREEN)


def test_a_crashing_query_shows_gray_and_retries_once_later(credentials, monkeypatch):
    _answer(monkeypatch, RuntimeError("boom"))
    app = _App()
    app.update_clock_status_from_web()
    app.bg_executor.jobs[0]()
    app.drain()
    assert app.lights == (GRAY, GRAY)
    assert [ms for ms, _ in app.root.timers.values()] == [app._CLOCK_RETRY_DELAY_MS]


def test_a_full_background_queue_is_reported_and_unlocks_the_next_query(credentials):
    app = _App(reject=True)
    app.update_clock_status_from_web()
    seen = app.drain()
    assert seen[-1]["error"] == "背景忙碌"
    assert not app._clock_status_worker_running


# ── 不該查詢的時候 ──────────────────────────────────────────────────────────

def test_out_of_hospital_mode_never_queries_or_retries(credentials):
    app = _App()
    app.val_out_of_hospital = True
    app.update_clock_status_from_web()
    app.drain()
    assert app.lights == (GRAY, GRAY)
    assert not app.bg_executor.jobs and not app.root.timers


def test_nothing_starts_while_the_program_is_closing(credentials):
    app = _App()
    app._shutting_down = True
    app.update_clock_status_from_web()
    app._run_clock_status_retry()
    assert app.ui_queue.empty() and not app.bg_executor.jobs


# ── 重試 ────────────────────────────────────────────────────────────────────

def test_wrong_password_is_never_sent_again(credentials, monkeypatch):
    calls = _answer(monkeypatch, cs._clock_error("密碼錯誤", cs.CLOCK_ERR_AUTH))
    app = _App()
    app.update_clock_status_from_web()
    app.bg_executor.jobs[0]()
    app.drain()
    assert len(calls) == 1 and not app.root.timers


def test_retries_stop_at_the_limit_and_a_manual_query_starts_over(credentials, monkeypatch):
    limit = cs.ClockStatusMixin._CLOCK_RETRY_MAX
    _answer(monkeypatch, *[cs._clock_error("逾時")] * (limit + 2))
    app = _App()
    app.update_clock_status_from_web()
    for _ in range(limit):
        app.bg_executor.jobs[-1]()
        app.drain()
        app._run_clock_status_retry()
    app.bg_executor.jobs[-1]()
    app.drain()
    assert len(app.root.timers) == limit

    app.update_clock_status_from_web()          # 手動或排程：重新計算次數
    app.bg_executor.jobs[-1]()
    app.drain()
    assert len(app.root.timers) == limit + 1


def test_success_cancels_a_waiting_retry():
    app = _App()
    app._update_clock_status_ui(cs._clock_error("逾時"))
    waiting = app._clock_status_retry_after_id
    app._update_clock_status_ui({"上班": True, "下班": True})
    assert app.root.cancelled == [waiting]
    assert app._clock_status_retry_count == 0


# ── 帳號檔 ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("content", [
    None, '{"u": "%%%", "p": "a"}', '{"u": 5, "p": "YQ=="}', "{}", "not json",
    '{"u": "dGVzdGVy", "p": ""}'])
def test_without_a_usable_account_nothing_is_sent(credentials, monkeypatch, content):
    calls = _answer(monkeypatch)
    if content is None:
        credentials.path.unlink()
    else:
        credentials.path.write_text(content, encoding="utf-8")
    app = _App()
    app.update_clock_status_from_web()
    app.drain()
    assert calls == [] and not app.bg_executor.jobs and not app.root.timers
    assert app.lights == (GRAY, GRAY) and app.words == ("點此", "設定")
    if content is None:
        assert not credentials.path.exists(), "不可以自己寫一份預設帳密"


def test_the_lights_say_when_the_password_is_wrong():
    app = _App()
    app._update_clock_status_ui(cs._clock_error("密碼錯誤", cs.CLOCK_ERR_AUTH))
    assert app.words == ("帳密", "錯誤")
    app._update_clock_status_ui({"上班": True, "下班": None})
    assert app.words == ("上班", "下班")


def test_a_new_password_is_saved_and_used_at_once(credentials, monkeypatch):
    calls = _answer(monkeypatch, {"上班": True, "下班": True})
    app = _App()
    assert app._apply_clock_account(" 新帳號 ", "p@ss 字") == ""
    app.bg_executor.jobs[0]()
    app.drain()
    assert calls == [("新帳號", "p@ss 字")] and app.lights == (GREEN, GREEN)


@pytest.mark.parametrize("user,password", [("", "x"), ("  ", "x"), ("a", "")])
def test_an_incomplete_account_changes_nothing(credentials, user, password):
    before = credentials.path.read_bytes()
    app = _App()
    assert app._apply_clock_account(user, password)
    assert credentials.path.read_bytes() == before and app.ui_queue.empty()


def test_a_failed_save_is_told_and_nothing_is_queried(credentials, monkeypatch):
    def broken(*_a, **_k):
        raise OSError("read-only")
    monkeypatch.setattr(cs, "_atomic_write_json", broken)
    app = _App()
    assert "存檔失敗" in app._apply_clock_account("a", "b") and app.ui_queue.empty()


def test_changing_the_account_drops_the_query_that_uses_the_old_one(credentials, monkeypatch):
    calls = _answer(monkeypatch, {"上班": True, "下班": True})
    discarded = []
    monkeypatch.setattr(cs, "_discard_status_driver", lambda: discarded.append(1))
    app = _App()
    app.update_clock_status_from_web()
    app._apply_clock_account("new", "secret2")
    old, new = app.bg_executor.jobs
    old()
    new()
    app.drain()
    assert discarded == [1] and calls == [("new", "secret2")]           # 還在排隊的那一個不可以拿舊帳密去登入
    assert app.lights == (GREEN, GREEN) and app.words == ("上班", "下班")


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def _press(dlg, text):
    next(w for w in _walk(dlg) if w.winfo_class() == "TButton" and w["text"] == text).invoke()


def _entries(dlg):
    return [w for w in _walk(dlg) if w.winfo_class() == "TEntry"]


def test_the_account_window(credentials, monkeypatch, tk_root):
    app = _App()
    app.root = tk_root
    saved = []
    monkeypatch.setattr(app, "_apply_clock_account",
                        lambda u, p: saved.append((u, p)) or ("" if p else "帳號和密碼都要填。"),
                        raising=False)
    dlg = app.open_clock_account_dialog()
    assert app.open_clock_account_dialog() is dlg, "不會開兩個"
    assert not _entries(dlg), "先問要不要重新設定"
    _press(dlg, "重新設定")
    entries = _entries(dlg)
    assert entries[0].get() == "tester" and entries[1].get() == "", "不把舊密碼帶出來"
    assert entries[1]["show"] == "●"
    _press(dlg, "儲存並查詢")
    assert dlg.winfo_exists(), "沒填完不關閉"
    entries[1].insert(0, "next")
    _press(dlg, "儲存並查詢")
    assert saved == [("tester", ""), ("tester", "next")] and not dlg.winfo_exists()


def test_the_window_can_just_ask_again_or_be_closed(credentials, monkeypatch, tk_root):
    app = _App()
    app.root, asked = tk_root, []
    monkeypatch.setattr(app, "update_clock_status_from_web", lambda: asked.append(1), raising=False)
    dlg = app.open_clock_account_dialog()
    _press(dlg, "取消")
    assert not dlg.winfo_exists() and asked == []
    dlg = app.open_clock_account_dialog()
    _press(dlg, "只重新查詢")
    assert not dlg.winfo_exists() and asked == [1]


def test_after_a_wrong_password_it_goes_straight_to_the_form(credentials, tk_root):
    """密碼錯時不提供「只重新查詢」：同一組錯的再送幾次，帳號會被鎖住。"""
    app = _App()
    app.root = tk_root
    app._update_clock_status_ui(cs._clock_error("密碼錯誤", cs.CLOCK_ERR_AUTH))
    dlg = app.open_clock_account_dialog()
    assert len(_entries(dlg)) == 2 and not [w for w in _walk(dlg) if w.winfo_class() == "TButton" and "重新查詢" in w["text"]]
    dlg.destroy()


def test_without_an_account_it_goes_straight_to_the_form(credentials, tk_root):
    credentials.path.unlink()
    app = _App()
    app.root = tk_root
    dlg = app.open_clock_account_dialog()
    assert [one.get() for one in _entries(dlg)] == ["", ""]
    dlg.destroy()


def test_no_account_is_built_into_the_program():
    import ast
    tree = ast.parse(open(cs.__file__, encoding="utf-8").read())
    names = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign)
             and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
             for t in n.targets if isinstance(t, ast.Name)}
    assert not [n for n in names if "PASSWORD" in n.upper() or "USERNAME" in n.upper()]


# ── 讀網頁 ──────────────────────────────────────────────────────────────────

class _Element:
    def __init__(self, text=""):
        self.text = text

    def clear(self):
        pass

    def send_keys(self, *_keys):
        pass

    def is_displayed(self):
        return True

    def is_enabled(self):
        return True


class _Driver:
    """假的打卡網站：登入一定成功，回傳指定的打卡列。"""

    def __init__(self, rows, today):
        self.rows, self.visited = rows, []
        self.clock = f"{today.year - 1911}年{today.month}月{today.day}日"

    @property
    def switch_to(self):
        raise RuntimeError("no alert")

    def get(self, url):
        self.visited.append(url)

    def find_element(self, _by, name):
        return _Element(self.clock if name == "lb_systime" else "")

    def execute_script(self, script, *args):
        return self.rows if "querySelectorAll" in script else None


def _roc(day):
    return f"{day.year - 1911:03d}{day.month:02d}{day.day:02d}"


@pytest.mark.parametrize("rows,expected", [
    ([], {"上班": None, "下班": None}),
    ([("今天", "0745", "上班"), ("今天", "1710", "下班")], {"上班": True, "下班": True}),
    ([("今天", "0830", "上班")], {"上班": False, "下班": None}),
    ([("昨天", "0745", "上班")], {"上班": None, "下班": None}),
    ([("今天", "壞掉", "上班")], {"上班": False, "下班": None}),
])
def test_reading_the_site(monkeypatch, rows, expected):
    pytest.importorskip("selenium")
    today, yesterday = date(2026, 12, 22), date(2026, 12, 21)
    days = {"今天": _roc(today), "昨天": _roc(yesterday)}
    driver = _Driver([[days[d], t, kind] for d, t, kind in rows], today)
    monkeypatch.setattr(cs, "_get_or_create_status_driver", lambda: driver)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    assert cs._get_swipe_status_from_web("tester", "secret") == expected
    assert driver.visited == [cs.LOGIN_URL]


def test_no_browser_is_a_temporary_error(monkeypatch):
    monkeypatch.setattr(cs, "_get_or_create_status_driver", lambda: None)
    assert (cs._get_swipe_status_from_web("tester", "secret")["error_kind"]
            == cs.CLOCK_ERR_TRANSIENT)


def test_a_failing_browser_is_thrown_away(monkeypatch):
    pytest.importorskip("selenium")
    driver = _Driver([], date(2026, 12, 22))

    def broken(_url):
        raise RuntimeError("tab crashed")
    driver.get = broken
    discarded = []
    monkeypatch.setattr(cs, "_get_or_create_status_driver", lambda: driver)
    monkeypatch.setattr(cs, "_discard_status_driver", discarded.append)
    result = cs._get_swipe_status_from_web("tester", "secret")
    assert result["error_kind"] == cs.CLOCK_ERR_TRANSIENT and discarded == [driver]


def test_a_browser_that_cannot_start_returns_none(monkeypatch):
    pytest.importorskip("selenium")
    from selenium import webdriver

    def broken(**_kw):
        raise RuntimeError("no chrome")
    monkeypatch.setattr(webdriver, "Chrome", broken)
    assert cs._initialize_status_driver() is None


def test_a_started_browser_has_a_page_load_limit(monkeypatch):
    pytest.importorskip("selenium")
    from selenium import webdriver
    limits = []
    driver = types.SimpleNamespace(set_page_load_timeout=limits.append)
    monkeypatch.setattr(webdriver, "Chrome", lambda **_kw: driver)
    assert cs._initialize_status_driver() is driver
    assert limits == [cs._STATUS_DRIVER_PAGELOAD_TIMEOUT]


def test_the_module_does_not_load_selenium_by_itself():
    """selenium 要等真的查詢才載入：啟動時它可能還沒裝好。"""
    import subprocess
    code = ("import sys; sys.path.insert(0, 'src'); import cmuh_common.clock_status; "
            "sys.exit('selenium' in sys.modules)")
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert subprocess.run([sys.executable, "-c", code], cwd=root, timeout=240).returncode == 0


# ── 查完就收掉隱形 Chrome（使用者 2026-12-31「輕量化」） ─────────────────────

@pytest.fixture
def pool(monkeypatch):
    fresh = {"driver": None, "last_used": 0.0, "epoch": 0, "lock": threading.Lock(), "init_lock": threading.Lock()}
    monkeypatch.setattr(cs, "_status_driver_pool", fresh)
    closed = []
    monkeypatch.setattr(cs, "_discard_status_driver", closed.append)
    return fresh, closed


@pytest.mark.parametrize("answer", [{"上班": True, "下班": None}, RuntimeError("網頁壞了")])
def test_the_hidden_browser_goes_away_after_the_answer(credentials, monkeypatch, pool, answer):
    fresh, closed = pool
    app = _App()

    def look(_user, _password):
        fresh["driver"] = "chrome"
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(cs, "_get_swipe_status_from_web", look)
    real = cs.put_ui_message
    monkeypatch.setattr(cs, "put_ui_message", lambda q, m: (seen.append((fresh["driver"], list(closed))), real(q, m)))
    seen = []
    app.update_clock_status_from_web()
    app.bg_executor.jobs[0]()
    assert seen[-1] == (None, []), "先拿走、再公布結果、最後才關：馬上再按一次不會拿到正在關的"
    assert closed == ["chrome"] and fresh["epoch"] == 1


def test_a_late_old_query_does_not_close_the_browser_of_the_new_one(credentials, monkeypatch, pool):
    fresh, closed = pool
    _answer(monkeypatch, {"上班": True, "下班": None})
    app = _App()

    def look(_user, _password):
        app._clock_status_generation += 1                       # 查到一半，另一輪接手了
        fresh["driver"] = "新的"
        return {"上班": True, "下班": None}
    monkeypatch.setattr(cs, "_get_swipe_status_from_web", look)
    app.update_clock_status_from_web()
    app.bg_executor.jobs[0]()
    assert fresh["driver"] == "新的" and not closed


def test_closing_without_a_browser_does_nothing(pool):
    assert cs._take_status_driver() is None and pool[0]["epoch"] == 0
