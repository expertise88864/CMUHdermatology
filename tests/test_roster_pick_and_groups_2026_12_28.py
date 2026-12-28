"""點一天就列出可以換誰、警告分三組、存檔不等 git（使用者 2026-12-28）。"""
from __future__ import annotations

import subprocess
import threading
import time
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common.roster import manual_check as check
from cmuh_common.roster.gitsync_storage import GitSyncStorage
from cmuh_common.roster.notes import Note, blocking, note
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui import duty as duty_ui
from cmuh_common.roster.ui.month_board import MonthBoard
from cmuh_common.roster.ui.pick_card import PickCard
from cmuh_common.roster.ui.warning_list import Warn, merged

YM = "2027-03"
DAYS = [date(2027, 3, 1) + timedelta(days=n) for n in range(31)]
SATURDAY, SUNDAY = date(2027, 3, 13), date(2027, 3, 14)
NAMES = {"R1": "甲", "R2": "乙", "R3": "丙"}


@pytest.fixture
def service(tmp_path) -> RosterService:
    storage = RosterStorage(str(tmp_path / "roster"))
    storage.save_config({"r_members": [{"id": key, "name": name, "level": key} for key, name in NAMES.items()],
                         "vs_members": [{"id": "V1", "name": "丁"}, {"id": "V2", "name": "戊"}], "points": {"weekday": 1, "weekend": 2, "national_holiday": 1}})
    made = RosterService(storage)
    who = {d: f"R{n % 3 + 1}" for n, d in enumerate(DAYS)}
    for d in DAYS:
        if d.weekday() == 6 and d - timedelta(days=1) in who:
            who[d] = who[d - timedelta(days=1)]
    made.set_cells("r", YM, who)
    return made


@pytest.fixture
def tab(tk_root, service, monkeypatch):
    monkeypatch.setattr(duty_ui, "guard_write", lambda work, **_more: work())
    monkeypatch.setattr(check, "today", lambda: date(2027, 2, 20))
    tk_root.geometry("1300x900+0+0")
    view = duty_ui.CalendarDutyTab(tk_root, service, SimpleNamespace(ym=YM))
    view.pack(fill="both", expand=True)
    tk_root.update()
    yield view
    view.destroy()


def _duty(service, scope="r") -> dict:
    return {date.fromisoformat(iso): cell.get("person") for iso, cell in (service.storage.load_month(YM).get(f"{scope}_duty") or {}).items()}


def _texts(widget) -> list[str]:
    found = [str(widget.cget("text"))] if widget.winfo_class() in ("TButton", "Label") else []
    return [*found, *(text for child in widget.winfo_children() for text in _texts(child))]


def _button(widget, text):
    if widget.winfo_class() == "TButton" and str(widget.cget("text")) == text:
        return widget
    return next((one for child in widget.winfo_children() if (one := _button(child, text))), None)


# ── 可以換誰 ─────────────────────────────────────────────────────────────
def test_people_without_problems_come_first(service):
    ctx, before = service.build_context("r", YM), _duty(service)
    for d in DAYS:
        found = check.people(ctx, before, (d,))
        assert before[d] not in [one.person for one in found] and len(found) == 2
        bad = [bool(one.problems) for one in found]
        assert bad == sorted(bad)
        for one in found:
            assert list(one.problems) == check.new_problems(ctx, before, {**before, d: one.person})
            assert one.after == one.before + 1


def test_a_weekend_changes_hands_together(service, monkeypatch):
    monkeypatch.setattr(check, "today", lambda: date(2027, 2, 20))
    ctx, before = service.build_context("r", YM), _duty(service)
    assert check.same_hands(ctx, before, SUNDAY) == (SATURDAY, SUNDAY)
    other = next(who for who in NAMES if who != before[SUNDAY])
    assert check.same_hands(ctx, {**before, SUNDAY: other}, SUNDAY) == (SUNDAY,)            # 已經拆開了
    monkeypatch.setattr(check, "today", lambda: SUNDAY)
    assert check.same_hands(ctx, before, SUNDAY) == (SUNDAY,)                               # 星期六已經過去


def test_a_click_only_shows_the_list(tab, service):
    before = _duty(service)
    tab._on_cell_left(date(2027, 3, 16), "r")
    assert isinstance(tab._card, PickCard) and _duty(service) == before
    tab._on_cell_left(date(2027, 3, 16), "r")                                               # 再點一次收起來
    assert tab._card is None and _duty(service) == before


def test_choosing_someone_changes_that_day(tab, service):
    before, d = _duty(service), date(2027, 3, 16)
    tab._on_cell_left(d, "r")
    first = tab._card.choices[0]
    first.act()
    after = _duty(service)
    assert tab._card is None and NAMES[after[d]] in first.name
    assert {x for x in before if after[x] != before[x]} >= {d}


def test_a_number_key_chooses(tab, service):
    before, d = _duty(service), date(2027, 3, 16)
    tab._on_cell_left(d, "r")
    count = len(tab._card.choices)
    for event in (SimpleNamespace(char="1", keycode=49, state=0x4), SimpleNamespace(char="1", keycode=49, state=0x20000), SimpleNamespace(char="", keycode=9, state=0),
                  SimpleNamespace(char="9" if count < 9 else "0", keycode=57 if count < 9 else 48, state=0)):
        assert tab._card._typed(event) is None
    assert _duty(service) == before and count
    assert tab._card._typed(SimpleNamespace(char="\xe3", keycode=49, state=0)) == "break"        # 注音開著時收到的不是 1
    assert _duty(service) != before


def test_the_whole_weekend_or_only_one_day(tab, service, monkeypatch):
    monkeypatch.setattr(check, "new_problems", lambda *_args: [])
    before = _duty(service)
    tab._on_cell_left(SUNDAY, "r")
    assert any("一起換" in text for text in _texts(tab._card))
    _button(tab._card, "只換 3/14").invoke()
    assert not any("一起換" in text for text in _texts(tab._card))
    tab._close_card()
    tab._on_cell_left(SUNDAY, "r")
    tab._card.choices[0].act()
    after = _duty(service)
    assert after[SATURDAY] == after[SUNDAY] != before[SUNDAY]


def test_a_choice_that_breaks_a_rule_can_still_be_undone(tab, service, monkeypatch):
    d = date(2027, 3, 17)
    monkeypatch.setattr(check, "new_problems", lambda _ctx, _before, after: ["甲 這個月 12 班，超過 9 班"] if after[d] == "R1" else [])
    before = _duty(service)
    assert before[d] != "R1"
    seen = []
    monkeypatch.setattr(duty_ui, "PickCard", lambda *args: seen.append(args) or PickCard(*args))
    tab._on_cell_left(d, "r")
    bad = next(one for one in seen[0][4] if one.bad)
    assert bad.name == "甲" and bad.worse == "這個月 12 班，超過 9 班"
    bad.act()
    assert _duty(service)[d] == "R1" and any("12\xa0班" in text for text in _texts(tab._notice))
    _button(tab._notice, "復原").invoke()
    assert _duty(service) == before and tab._notice is None


def test_undo_brings_back_the_whole_weekend(tab, service, monkeypatch):
    monkeypatch.setattr(check, "new_problems", lambda *_a: ["超過 9 班"])
    before, seen = _duty(service), []
    monkeypatch.setattr(duty_ui, "PickCard", lambda *args: seen.append(args) or PickCard(*args))
    tab._on_cell_left(SATURDAY, "r")
    seen[0][4][0].act()
    after = _duty(service)
    assert len([d for d in after if after[d] != before[d]]) > 1
    _button(tab._notice, "復原").invoke()
    assert _duty(service) == before


def test_clearing_a_day_that_was_locked_meanwhile_does_nothing(service):
    service.set_lock("r", YM, SUNDAY, True)
    before = _duty(service)
    with pytest.raises(RuntimeError, match="鎖定"):
        service.set_cell("r", YM, SUNDAY, None)
    assert _duty(service) == before


def test_the_other_day_of_the_weekend_stays_when_it_is_locked(tab, service, monkeypatch):
    seen = []
    monkeypatch.setattr(duty_ui, "PickCard", lambda *args: seen.append(args) or PickCard(*args))
    service.set_lock("r", YM, SATURDAY, True)
    tab.refresh()
    before = _duty(service)
    tab._on_cell_left(SUNDAY, "r")
    assert not any("一起換" in text for text in _texts(tab._card))
    seen[0][4][0].act()
    after = _duty(service)
    assert after[SATURDAY] == before[SATURDAY] and after[SUNDAY] != before[SUNDAY]


def test_a_day_locked_on_another_computer_stops_the_whole_change(service):
    before = _duty(service)
    service.set_lock("r", YM, SATURDAY, True)
    with pytest.raises(RuntimeError, match="鎖定了"):
        service.set_cells("r", YM, {SATURDAY: "R1" if before[SATURDAY] != "R1" else "R2", SUNDAY: "R1"}, expected={SATURDAY: before[SATURDAY], SUNDAY: before[SUNDAY]})
    assert _duty(service) == before


def test_a_locked_day_is_never_changed_by_a_click(tab, service):
    d = date(2027, 3, 16)
    service.set_lock("r", YM, d, True)
    tab.refresh()
    before = _duty(service)
    tab._on_cell_left(d, "r")
    assert not tab._card.choices and any("鎖定了" in text for text in _texts(tab._card))
    tab._close_card()
    tab._on_brush_pick("r", next(who for who in NAMES if who != before[d]))
    tab._on_cell_left(d, "r")
    assert _duty(service) == before and "鎖定了" in tab._status._var.get()
    tab._on_brush_pick("r", tab._brush["r"])
    tab._on_cell_left(d, "r")
    _button(tab._card, "解鎖").invoke()
    assert tab._card.choices and not service.storage.load_month(YM)["r_duty"][d.isoformat()]["locked"]


def test_a_day_changed_elsewhere_is_not_overwritten(tab, service, monkeypatch):
    d = date(2027, 3, 16)
    tab._on_cell_left(d, "r")
    choice = tab._card.choices[0]
    service.set_cell("r", YM, d, "V9")                                                      # 另一台電腦先改了
    with pytest.raises(RuntimeError, match="已經被改過"):
        choice.act()
    assert _duty(service)[d] == "V9"


def test_the_card_stays_inside_the_calendar(tab, tk_root):
    for size in ("1300x900+0+0", "900x620+0+0"):
        tk_root.geometry(size)
        tk_root.update()
        for d in (DAYS[0], SATURDAY, DAYS[-1]):
            tab._on_cell_left(d, "r")
            tk_root.update()
            card, canvas = tab._card, tab._board.canvas
            assert card.winfo_x() >= 0 and card.winfo_y() >= 0
            if card.winfo_reqheight() <= canvas.winfo_height():
                assert card.winfo_y() + card.winfo_height() <= canvas.winfo_height()
            tab._close_card()


def test_the_duty_board_names_each_line_once_a_week(tab):
    canvas = tab._board.canvas
    said = [canvas.itemcget(item, "text") for item in canvas.find_all() if canvas.type(item) == "text"]
    weeks = len(tab._board.weeks)
    assert said.count("一線") == said.count("三線") == weeks and said.count("切片") == weeks - 1          # 最後一週沒有星期六
    assert isinstance(tab._board, MonthBoard) and "週一" in said and "1 點" in said


# ── 警告分三組 ───────────────────────────────────────────────────────────
def test_the_same_kind_becomes_one_row():
    rows = merged([Warn("說明", "info"), Warn("P1 第一週", kind="一週太少", who="P1", when="1/4 那週", days=(date(2027, 1, 4),)), Warn("單獨的"),
                   Warn("P2 第一週", kind="一週太少", who="P2", when="1/4 那週", days=(date(2027, 1, 4),)),
                   Warn("P1 第二週", kind="一週太少", who="P1", when="1/11 那週", days=(date(2027, 1, 11),)), Warn("同時做兩件事", "stop")])
    assert [(row.text, row.more) for row in rows] == [("同時做兩件事", ""), ("一週太少", "P1（1/4 那週、1/11 那週）、P2（1/4 那週）"), ("單獨的", ""), ("說明", "")]
    assert rows[1].days == (date(2027, 1, 4), date(2027, 1, 11))
    assert merged([Warn(f"{n}", kind="同", who="P1", when=f"{n}") for n in range(5)])[0].more == "P1（5 次）"
    assert len(merged([Warn("甲", line="r", kind="同"), Warn("乙", line="vs", kind="同")])) == 2
    assert merged([Warn("只有一則", kind="同", who="P1")])[0].text == "只有一則"


def test_a_note_is_still_ordinary_text():
    one = note("P1 跟診 1 次", "info", "跟診", "P1", "1 次")
    assert one == "P1 跟診 1 次" and isinstance(one, Note) and [one] == ["P1 跟診 1 次"]
    assert [text.level for text in blocking(["甲", "乙"])] == ["stop", "stop"]


def test_what_stays_wrong_after_a_change_is_in_the_list(service):
    for n in range(15, 20):
        service.set_cell("r", YM, date(2027, 3, n), "R1")
    said = [one.msg for one in service.quick_validate("r", YM)]
    assert any("甲 連續值班" in text for text in said) and any("甲 這個月" in text and "超過" in text for text in said)
    assert not any("連續值班" in one.msg for one in service.quick_validate("vs", YM))


# ── 存檔不等 git ─────────────────────────────────────────────────────────
def _git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


@pytest.fixture
def shared(tmp_path):
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, capture_output=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(work)], check=True, capture_output=True)
    for args in (("config", "user.email", "t@t"), ("config", "user.name", "tester"), ("commit", "-q", "--allow-empty", "-m", "init"), ("push", "-q", "-u", "origin", "HEAD")):
        _git(work, *args)
    made = []

    def build(**more):
        made.append(GitSyncStorage(str(work), pull_interval_sec=0, push_debounce_sec=3600, commit_behind=True, **more))
        return made[-1]
    yield build, work, remote
    for one in made:
        one._stop_background_sync()


def _until(done) -> bool:
    end = time.monotonic() + 20
    while not done() and time.monotonic() < end:
        time.sleep(0.02)
    return done()


def test_saving_does_not_wait_for_git(shared):
    build, work, _remote = shared
    storage = build()
    with storage._git_lock:                                             # 背景正在送出
        took = []
        thread = threading.Thread(target=lambda: (took.append(time.monotonic()), storage.save_config({"n": 1}), took.append(time.monotonic())))
        thread.start()
        thread.join(5)
        assert took[1] - took[0] < 1.5 and storage.load_config()["n"] == 1      # 檔案已經寫好
        storage._set_state("ok")
        assert storage._uncommitted
    assert _until(lambda: not storage._recording and not storage._uncommitted)
    assert '"n": 1' in _git(work, "show", "HEAD:config.json")


def test_every_save_ends_up_in_git(shared):
    build, work, _remote = shared
    storage = build()
    for n in range(12):
        storage.save_config({"n": n})
        with storage.write_barrier():
            storage.save_month(YM, {"n": n})
    assert _until(lambda: not storage._recording and not storage._waiting)
    assert '"n": 11' in _git(work, "show", "HEAD:config.json") and '"n": 11' in _git(work, "show", f"HEAD:months/{YM}.json")
    assert not _git(work, "status", "--porcelain").strip()


@pytest.mark.parametrize("ending", ["flush", "quiesce_local"])
def test_closing_commits_what_was_still_waiting(shared, ending):
    build, work, remote = shared
    storage = build()
    with storage._git_lock:
        threading.Thread(target=storage.save_config, args=({"n": 7},)).start()
        assert _until(lambda: bool(storage._waiting))
        storage._stop_background_sync()                                 # 關閉時的第一步：背景之後不可以再碰 repo
    assert _until(lambda: not storage._recording)
    getattr(storage, ending)()
    assert '"n": 7' in _git(work, "show", "HEAD:config.json")
    if ending == "flush":
        assert '"n": 7' in _git(remote, "show", "HEAD:config.json")
    storage.save_config({"n": 8})                                       # 停止之後自己做完，不再交給背景
    assert '"n": 8' in _git(work, "show", "HEAD:config.json") and not storage._recording


def test_a_commit_that_fails_is_told(shared, monkeypatch):
    build, _work, _remote = shared
    told = []
    storage = build(on_sync_state=lambda state, _detail: told.append(state))
    monkeypatch.setattr(storage, "_commit", lambda _label: (_ for _ in ()).throw(OSError("index.lock")))
    storage.save_config({"n": 1})
    assert _until(lambda: not storage._recording) and told[-1] == "error" and storage._uncommitted
