# -*- coding: utf-8 -*-
"""小蟎「今日運勢」與「下班倒數」(2026-12-04 使用者定案)回歸測試。"""
import json
import os
import random
import sys
from datetime import date, datetime

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.desk_pet import fortune, model, offwork  # noqa: E402
from cmuh_common.floating_clinic import RoomStatus  # noqa: E402

D = date(2027, 3, 10)                     # 平日、不是節日


def _at(h, m=0, s=0, day=D):
    return datetime(day.year, day.month, day.day, h, m, s)


# ── 今日運勢 ──────────────────────────────────────────────────────────

def test_fortune_is_fixed_per_pc_and_day_and_always_good():
    a = fortune.draw(D, 123)
    assert fortune.draw(D, 123) == a                         # 同一台、同一天:同一支
    per_slot = {fortune.draw(D, 123, key=str(s)) for s in (1, 2, 3)}
    extra = {fortune.draw(D, 123, key=f"extra{n}") for n in range(30)}
    assert len(per_slot) >= 2 and len(extra) > 15             # 每一節、每次再抽都不一樣
    days = [date(2027, 3, d) for d in range(1, 29)]
    assert len({fortune.draw(d, 123) for d in days}) > 20    # 每天不一樣
    assert len({fortune.draw(D, s).message for s in range(1, 60)}) > 10   # 每台電腦不一樣
    good = {r for r, _w in fortune.RANKS}
    for s in range(1, 300):
        f = fortune.draw(D, s)
        assert f.rank in good and "凶" not in f.rank
        assert f.message and f.item and f.color and f.tip
    assert fortune.draw(D, 7, holiday="聖誕節").rank == "大吉"
    assert "聖誕節" in fortune.draw(D, 7, holiday="聖誕節").message


def test_fortune_text_has_no_medical_advice():
    words = ("藥", "診斷", "治療", "劑量", "處方", "病人的", "癌")
    for text in fortune.MESSAGES + fortune.TIPS:
        assert not any(w in text for w in words), text


# ── 下班倒數 ──────────────────────────────────────────────────────────

def test_offwork_parse_and_label():
    assert offwork.normalize("7:5") == "07:05" and offwork.normalize("25:00") == ""
    assert offwork.normalize("") == "" and offwork.parse("abc") is None
    assert offwork.label(_at(16, 7), "17:30") == "距離下班（17:30）還有 1 小時 23 分"
    assert offwork.label(_at(17, 25), "17:30") == "距離下班（17:30）還有 5 分鐘"
    assert offwork.label(_at(18), "17:30").endswith("已經下班囉")
    assert offwork.label(_at(18), "") == "下班倒數：關閉"


def test_offwork_milestones_once_and_no_catch_up():
    said: set = set()
    events = []
    t = _at(16, 0)
    while t <= _at(17, 50):                                   # 每 30 秒檢查一次
        for kind, m in offwork.due(t, "17:30", said, ""):
            events.append((kind, m))
            if kind == "left":
                said.add(m)
            else:
                break
        if events and events[-1][0] == "done":
            break
        t = datetime.fromtimestamp(t.timestamp() + 30)
    assert events == [("left", 60), ("left", 30), ("left", 10), ("left", 5), ("left", 1), ("done", 0)]
    # 17:20 才開程式:不補說 60/30 分鐘
    assert offwork.due(_at(17, 20), "17:30", set(), "") == [("left", 10)]
    assert offwork.due(_at(17, 15), "17:30", set(), "") == []
    # 已經放過煙火、或超過 15 分鐘才開程式:不放
    assert offwork.due(_at(17, 31), "17:30", set(), D.isoformat()) == []
    assert offwork.due(_at(17, 50), "17:30", set(), "") == []
    assert offwork.due(_at(17, 30), "", set(), "") == []       # 關閉


# ── 存讀檔 ────────────────────────────────────────────────────────────

def test_state_roundtrip_new_fields():
    rng = random.Random(1)
    st = model.new_state(D, rng)
    assert st.fortune_salt > 0 and st.offwork == offwork.DEFAULT
    st.offwork, st.fortune_seen, st.offwork_done = "", f"{D.isoformat()}|2", D.isoformat()
    back = model.state_from_dict(json.loads(json.dumps(st.to_dict())), D, rng)
    assert (back.fortune_salt, back.offwork, back.fortune_seen, back.offwork_done) == \
        (st.fortune_salt, "", f"{D.isoformat()}|2", D.isoformat())
    old = {k: v for k, v in st.to_dict().items() if not k.startswith(("fortune", "offwork"))}
    up = model.state_from_dict(old, D, rng)                   # 舊存檔沒有這些欄位
    assert up.fortune_salt > 0 and up.offwork == offwork.DEFAULT and up.fortune_seen == ""
    bad = dict(st.to_dict(), fortune_salt="x", offwork="99:99")
    b = model.state_from_dict(bad, D, rng)
    assert b.fortune_salt > 0 and b.offwork == ""


# ── 視窗 ──────────────────────────────────────────────────────────────

class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def _rs(slot="早上", **kw):
    base = dict(room="101", slot=slot, doctor="王醫師", fetched=True, light="5")
    base.update(kw)
    return RoomStatus(**base)


def _controller(tk_root, tmp_path, statuses, now):
    from cmuh_common.desk_pet.window import DeskPetController
    clock = _Clock(now)
    ctl = DeskPetController(tk_root, state_path=str(tmp_path / "desk_pet_state.json"),
                            status_provider=lambda: list(statuses), now=clock, rng=random.Random(3))
    ctl.state.pets[0].stage = 2
    return ctl, clock


def test_fortune_card_shows_once_per_session_without_taking_focus(tk_root, tmp_path):
    ctl, clock = _controller(tk_root, tmp_path, [_rs(closed=True)], _at(9))
    ctl.set_enabled(True)
    try:
        assert ctl.card is not None and ctl.state.fortune_seen == f"{D.isoformat()}|1"
        tk_root.update()
        if sys.platform == "win32":
            import ctypes
            from cmuh_common.desk_pet.overlay import GUARD
            from cmuh_common.desk_pet.window import _hwnd_of
            u = ctypes.windll.user32
            get_long = getattr(u, "GetWindowLongPtrW", u.GetWindowLongW)
            get_long.restype = ctypes.c_ssize_t
            assert get_long(_hwnd_of(ctl.card.win), -20) & 0x08000000   # 不搶焦點
            assert ctl.card.hwnd in GUARD._hwnds                       # 熱鍵期間一起藏
            assert ctl.card.hwnd in ctl.own_hwnds()
        ctl.close_fortune()                                    # 點一下收起來
        assert ctl.card is None
        ctl._poll_status()
        assert ctl.card is None                                # 同一節不再自動跳
        clock.t = _at(14)                                      # 下午上班的人:午診再跳一支
        ctl._poll_status()
        assert ctl.card is not None and ctl.state.fortune_seen == f"{D.isoformat()}|2"
        ctl.show_fortune()                                     # 右鍵「再抽一支籤」
        first = ctl.card
        assert first is not None
        ctl.show_fortune()                                     # 不會疊兩張
        assert ctl.card is not first and not first.win.winfo_exists()
        ctl.set_hidden(True)                                   # 收回毛囊:籤也收起來
        assert ctl.card is None
        clock.t = _at(9, day=date(2027, 3, 11))
        ctl._poll_status()
        assert ctl.card is None                                # 收著的時候不跳
        ctl.set_hidden(False)
        ctl._poll_status()
        assert ctl.card is not None and ctl.state.fortune_seen == "2027-03-11|1"
    finally:
        ctl.shutdown()
    assert ctl.card is None


def test_offwork_countdown_and_celebration(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=20)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(15, 50))
    ctl.set_enabled(True)
    try:
        assert ctl.state.offwork == "17:00"                    # 預設 17:00
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        v.bubbles.clear()
        clock.t = _at(16, 0, 20)
        ctl._poll_status()
        assert not v.bubbles and v._sign == "剩 60 分"          # 看診中不說話，寫在牌子上
        v.bubbles.clear()
        ctl._poll_status()                                     # 同一個提醒點不重說
        assert not v.bubbles
        dances = ctl.state.stats["dances_total"]
        rooms[0] = _rs("下午", waiting=0, closed=True)                    # 準時看完
        ctl._poll_status()
        v.state = "idle"
        v.bubbles.clear()
        clock.t = _at(17, 0, 5)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
        assert v.state == "dance" and any("下班囉" in b[0] for b in v.bubbles)
        assert ctl.state.stats["dances_total"] == dances      # 慶祝不算跳舞次數
        v.bubbles.clear()
        v.state = "idle"
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert v.state != "dance" and not v.bubbles             # 一天只放一次
        clock.t = _at(17, 30, 5)
        ctl._poll_status()
        assert ctl.card is None                                # 沒有夜診:17:30 不跳夜診的籤
        ctl.set_offwork("21:00")                               # 改時間:今天可以重新倒數
        assert ctl.state.offwork == "21:00" and ctl.state.offwork_done == ""
        clock.t = _at(20, 50)
        ctl._poll_status()
        assert any("10 分鐘" in b[0] for b in v.bubbles)
    finally:
        ctl.shutdown()


def test_no_countdown_on_days_without_clinic(tk_root, tmp_path):
    ctl, clock = _controller(tk_root, tmp_path, [], _at(16, 30, 10))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        v.bubbles.clear()
        clock.t = _at(17, 0, 5)
        ctl._poll_status()
        assert not v.bubbles and ctl.state.offwork_done == ""
    finally:
        ctl.shutdown()


def test_menu_has_fortune_and_offwork(tk_root, tmp_path, monkeypatch):
    import tkinter as tk
    seen = {}

    def popup(self, x, y, entry=""):
        def read(menu, name):
            seen[name] = []
            for i in range(menu.index("end") + 1):
                if menu.type(i) == "separator":
                    continue
                label = menu.entrycget(i, "label")
                seen[name].append(label)
                if menu.type(i) == "cascade":
                    read(menu.nametowidget(menu.entrycget(i, "menu")), label)
                if menu.type(i) == "radiobutton" and str(menu.getvar(menu.entrycget(i, "variable"))) == str(menu.entrycget(i, "value")):
                    seen.setdefault("picked", []).append(label)
        read(self, "main")
    monkeypatch.setattr(tk.Menu, "tk_popup", popup)
    ctl, _clock = _controller(tk_root, tmp_path, [_rs(waiting=7)], _at(15, 37))
    ctl.set_enabled(True)
    try:
        ctl.open_menu(next(iter(ctl.views.values())), 10, 10)
        sub = seen["下班倒數與門診進度"]
        assert "再抽一支籤" in seen["main"]
        assert sub[0] == "距離下班（17:00）還有 1 小時 23 分"
        assert sub[1] == "101 早診：看到 5 號・待診 7 位"
        assert sub[2:] == ["12:00", "17:00（預設）", "21:00", "關閉"]
        assert seen["設定"] == ["下班倒數與門診進度", "滑鼠在旁邊晃，牠會追", "每個診次問一次要不要聽笑話或猜謎", "有空的時候，牠會拿玩具來找你", "大小"]
        assert not set(seen["設定"]) & set(seen["main"])
        assert seen["picked"] == ["17:00（預設）", "3 倍（預設）"]       # 看得出目前選哪一個
    finally:
        ctl.shutdown()


# ── 門診進度 ──────────────────────────────────────────────────────────

def test_clinic_progress_pure():
    rs = [_rs("下午", waiting=7), _rs("下午", room="102", waiting=3, light="12"),
          _rs("早上", room="103", closed=True), _rs("下午", room="104", stale=True, waiting=50),
          _rs("下午", room="105", doctor="", light="--"), _rs("晚上", room="106", stopped=True)]
    p = offwork.clinic_progress(rs)
    assert [x.room for x in p] == ["101", "102", "103", "106"]           # 快取/沒醫師又沒看診號的不採用
    blank = offwork.clinic_progress([_rs("下午", room="107", doctor="", light="8", waiting=2)])
    assert offwork.running_slots(blank) == {2}                           # 沒醫師但有有效看診號:算在看
    assert offwork.running_slots(p) == {2} and offwork.finished_slots(p) == {1}
    assert offwork.waiting_total(p) == 10
    assert offwork.progress_lines(p) == ["101 午診：看到 5 號・待診 7 位", "102 午診：看到 12 號・待診 3 位",
                                         "103 早診：已看完"]
    said: set = set()
    assert offwork.wait_due(12, said) is None
    assert offwork.wait_due(9, said) == 9 and offwork.wait_due(8, said) is None
    assert offwork.wait_due(4, said) == 4                                # 跳過 5 直接到 4:說一次
    assert offwork.wait_due(1, said) == 1 and offwork.wait_due(0, said) == 0
    assert offwork.wait_due(0, said) is None and offwork.wait_due(None, said) is None
    assert offwork.wait_line(0).startswith("最後一位") and "1 位" in offwork.wait_line(1)


def test_progress_reminders_and_session_done(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=12)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(14))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        v.bubbles.clear()
        rooms[0] = _rs("下午", waiting=9)
        ctl._poll_status()
        assert not v.bubbles and v._sign == "剩 9 位"
        v.bubbles.clear()
        rooms[0] = _rs("下午", waiting=8)
        ctl._poll_status()
        assert not v.bubbles                                              # 同一門檻不重說
        rooms[0] = _rs("下午", waiting=0, closed=True)
        ctl._poll_status()
        assert len(v.bubbles) == 1 and v.state == "dance" and v._sign == ""
        assert ctl.state.offwork_done == ""                               # 還沒到下班時間:不放煙火
        v.bubbles.clear()
        clock.t = _at(17, 30, 5)                                          # 時鐘換節也不重複說辛苦了
        ctl._poll_status()
        assert not any("午診" in b[0] and "辛苦" in b[0] for b in v.bubbles)
    finally:
        ctl.shutdown()


def test_offwork_waits_for_clinic_to_close(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=4)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(16, 30))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        v.bubbles.clear()
        clock.t = _at(16, 50, 10)
        ctl._poll_status()
        assert not v.bubbles and v._sign == "剩 10 分"
        v.bubbles.clear()
        clock.t = _at(17, 0, 5)
        ctl._poll_status()
        assert not v.bubbles and v._sign == "剩 4 位"
        assert ctl.state.offwork_done == "" and v.state != "dance"
        v.bubbles.clear()
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert not v.bubbles                                              # 不重說
        clock.t = _at(17, 40)                                             # 拖班 40 分鐘才看完
        rooms[0] = _rs("下午", waiting=0, closed=True)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
        assert any("下班囉" in b[0] for b in v.bubbles) and v.state == "dance"
        assert not any("午診" in b[0] for b in v.bubbles)                  # 不會同時再說一次午診結束
    finally:
        ctl.shutdown()


@pytest.mark.parametrize("hhmm", offwork.PRESETS)
def test_presets_are_valid(hhmm):
    assert offwork.normalize(hhmm) == hhmm


# ── 外審第 2 批第 1 輪 ────────────────────────────────────────────────

def test_admit_blocks_hotkey_hide_until_new_window_is_registered(monkeypatch):
    import threading
    from cmuh_common.desk_pet import overlay

    class Fake:
        def __init__(self):
            self.visible = {}

        def IsWindow(self, h):
            return h in self.visible

        def IsWindowVisible(self, h):
            return self.visible.get(h, False)

        def ShowWindowAsync(self, h, cmd):
            self.visible[h] = cmd != 0
            return True

        ShowWindow = ShowWindowAsync

    fake = Fake()
    monkeypatch.setattr(overlay, "_user32", lambda: fake)
    g = overlay.OverlayGuard()
    result = {}
    with g.admit() as ok:
        assert ok
        t = threading.Thread(target=lambda: result.setdefault("ok", g.suspend()))
        t.start()                                   # 熱鍵在建立視窗的途中開始
        t.join(.2)
        assert t.is_alive() and not g.suspended     # 進不來,等建好
        fake.visible[9] = True                      # 視窗出現
        g.register(9)                               # 並登記
    t.join(30)                                      # 正常不到 1 毫秒；遠端機器偶爾會停頓好幾秒
    assert result["ok"] is True and fake.visible[9] is False   # 熱鍵一定看得到它、把它藏起來
    with g.admit() as ok2:
        assert ok2 is False                         # 熱鍵進行中:不要建立
    g.resume()


def test_fortune_waits_while_hotkey_runs(tk_root, tmp_path):
    from cmuh_common.desk_pet.overlay import GUARD
    ctl, _clock = _controller(tk_root, tmp_path, [_rs(closed=True)], _at(9))
    with GUARD._lock:
        GUARD._count += 1                           # 模擬熱鍵進行中
    try:
        ctl.set_enabled(True)
        assert ctl.card is None and ctl.state.fortune_seen == ""     # 沒跳、也沒記成跳過
    finally:
        with GUARD._lock:
            GUARD._count -= 1
    try:
        ctl._poll_status()
        assert ctl.card is not None and ctl.state.fortune_seen == f"{D.isoformat()}|1"
    finally:
        ctl.shutdown()


def test_waiting_total_unknown_if_any_running_room_unknown():
    p = offwork.clinic_progress([_rs("下午", waiting=0), _rs("下午", room="102", waiting=None)])
    assert offwork.waiting_total(p) is None
    said: set = set()
    assert offwork.wait_due(offwork.waiting_total(p), said) is None and not said   # 門檻留著


def test_carry_over_keeps_running_rooms_for_ten_minutes():
    mem: dict = {}
    run = offwork.clinic_progress([_rs("下午", waiting=3)])
    assert offwork.carry_over(run, mem, _at(16, 59)) == run
    assert offwork.running_slots(offwork.carry_over([], mem, _at(17, 5))) == {2}        # 查不到:沿用
    assert offwork.running_slots(offwork.carry_over([], mem, _at(17, 10))) == set()     # 超過 10 分鐘
    mem.clear()
    offwork.carry_over(run, mem, _at(17, 0))
    later = offwork.clinic_progress([_rs("晚上", waiting=9)])
    assert [p.slot for p in offwork.carry_over(later, mem, _at(17, 31))] == [3]      # 下午那筆已過沿用期


def test_failed_poll_at_offwork_time_does_not_celebrate(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=2)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(16, 59))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        rooms.clear()                                                    # 17:00 那一輪查詢失敗
        clock.t = _at(17, 0, 5)
        ctl._poll_status()
        assert ctl.state.offwork_done == "" and v.state != "dance"
        rooms.append(_rs("下午", stale=True, waiting=2))                 # 只拿到快取
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert ctl.state.offwork_done == ""
        rooms[:] = [_rs("早上", room="103", closed=True)]                # 別間的關診不算這一節看完
        clock.t = _at(17, 2)
        ctl._poll_status()
        assert ctl.state.offwork_done == ""
        rooms[:] = [_rs("下午", waiting=0, closed=True)]                 # 真的關診
        clock.t = _at(17, 3)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat() and v.state == "dance"
    finally:
        ctl.shutdown()


# ── 外審第 2 批第 2 輪 ────────────────────────────────────────────────

def test_carried_room_has_unknown_waiting():
    mem: dict = {}
    first = offwork.clinic_progress([_rs("下午", waiting=0), _rs("下午", room="102", waiting=6)])
    offwork.carry_over(first, mem, _at(16, 0))
    nxt = offwork.clinic_progress([_rs("下午", room="102", waiting=0)])   # 101 這一輪查不到
    merged = offwork.carry_over(nxt, mem, _at(16, 1))
    assert offwork.waiting_total(merged) is None                         # 101 舊的 0 不能拿來加總
    assert offwork.wait_due(offwork.waiting_total(merged), set()) is None


def test_expired_room_stays_unresolved_until_it_reports():
    mem: dict = {}
    unresolved: set = set()
    offwork.carry_over(offwork.clinic_progress([_rs("下午", waiting=3)]), mem, _at(16, 59), unresolved)
    other = offwork.clinic_progress([_rs("早上", room="103", closed=True)])
    offwork.carry_over(other, mem, _at(17, 10), unresolved)
    assert unresolved == {("101", 2)}                                     # 過期了,但不算看完
    offwork.carry_over(other, mem, _at(17, 20), unresolved)
    assert unresolved == {("101", 2)}                                     # 別間的資料不能解決它
    offwork.carry_over(offwork.clinic_progress([_rs("下午", closed=True)]), mem, _at(17, 21), unresolved)
    assert unresolved == set()                                            # 它自己回報了
    offwork.carry_over(offwork.clinic_progress([_rs("下午", waiting=1)]), mem, _at(18, 0), unresolved)
    offwork.carry_over([], mem, _at(18, 11), unresolved)
    assert unresolved == {("101", 2)}
    offwork.carry_over(offwork.clinic_progress([_rs("晚上", stopped=True)]), mem, _at(18, 12), unresolved)
    assert unresolved == {("101", 2)}                       # 同一間後面節次的資料不算(拖班時兩節同時輪詢)


def test_unrelated_closure_after_carry_expiry_does_not_celebrate(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=2)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(16, 59))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        rooms[:] = [_rs("早上", room="103", closed=True)]                # 101 一直查不到,只有別間的資料
        for minute in (0, 5, 10, 15, 20):
            clock.t = _at(17, minute, 5)
            ctl._poll_status()
            assert ctl.state.offwork_done == "", minute
        assert v.state != "dance"
        rooms[:] = [_rs("下午", waiting=0, closed=True), _rs("早上", room="103", closed=True)]
        clock.t = _at(17, 21)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()                    # 101 自己關診才放
    finally:
        ctl.shutdown()


# ── 外審第 2 批第 3 輪 ────────────────────────────────────────────────

def test_overrun_later_session_does_not_end_earlier_one():
    mem: dict = {}
    unresolved: set = set()
    both = offwork.clinic_progress([_rs("下午", waiting=3), _rs("晚上", stopped=True)])
    offwork.carry_over(both, mem, _at(17, 40), unresolved)
    only_evening = offwork.clinic_progress([_rs("晚上", stopped=True)])     # 下午那筆這一輪查不到
    merged = offwork.carry_over(only_evening, mem, _at(17, 45), unresolved)
    assert offwork.running_slots(merged) == {2}                            # 下午照樣沿用
    offwork.carry_over(only_evening, mem, _at(17, 56), unresolved)
    assert unresolved == {("101", 2)}                                       # 晚上的資料解除不了


def test_overrun_failed_poll_does_not_celebrate(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=3), _rs("晚上", stopped=True)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(16, 59))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        rooms[:] = [_rs("晚上", stopped=True)]                              # 拖班中,下午那筆一直查不到
        for minute in (0, 6, 12, 20, 30):
            clock.t = _at(17, minute, 5)
            ctl._poll_status()
            assert ctl.state.offwork_done == "", minute
        rooms[:] = [_rs("下午", closed=True), _rs("晚上", stopped=True)]    # 下午真的關診
        clock.t = _at(17, 31)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
    finally:
        ctl.shutdown()


def test_unresolved_room_makes_waiting_unknown(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=4), _rs("下午", room="102", waiting=6)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(15, 0))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        v = next(iter(ctl.views.values()))
        rooms[:] = [_rs("下午", room="102", waiting=6)]                     # 101 查不到
        for minute in (1, 6, 12):                                            # 12 分:101 變成沒確認
            clock.t = _at(15, minute)
            ctl._poll_status()
        v.bubbles.clear()
        rooms[:] = [_rs("下午", room="102", waiting=0)]
        clock.t = _at(15, 13)
        ctl._poll_status()
        assert v._sign == ""
        rooms[:] = [_rs("下午", waiting=0), _rs("下午", room="102", waiting=0)]   # 101 回報了
        clock.t = _at(15, 14)
        ctl._poll_status()
        assert v._sign == "看完了"
    finally:
        ctl.shutdown()


# ── 外審第 2 批第 4 輪 ────────────────────────────────────────────────

def test_reenable_after_session_closed_while_off_still_celebrates(tk_root, tmp_path):
    rooms = [_rs("早上", waiting=8)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(10, 0))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        ctl.set_enabled(False)                                   # 早診進行中關掉寵物
        rooms[:] = [_rs("下午", waiting=5)]                       # 關著的期間早診看完、改輪詢午診
        clock.t = _at(13, 30)
        ctl.set_enabled(True)
        for minute in (45, 59):
            clock.t = _at(13, minute)
            ctl._poll_status()
        assert ctl._clinic["unresolved"] == set()                 # 舊的早診不會卡成「沒確認」
        rooms[:] = [_rs("下午", waiting=0, closed=True)]
        clock.t = _at(17, 0, 5)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
    finally:
        ctl.shutdown()


# ── 外審第 2 批第 5 輪 ────────────────────────────────────────────────

def test_unknown_rooms():
    rs = [_rs("下午", stale=True, waiting=3),                    # 快取顯示還在看 → 不知道
          _rs("下午", room="102", stale=True, closed=True),      # 快取顯示已關診 → 不擋
          _rs("下午", room="103", error=True),                   # 查詢錯誤 → 不知道
          RoomStatus(room="104", light=""),                       # 主程式還沒查到 → 不知道
          _rs("下午", room="105", stale=True, doctor="", light="--"),   # 快取沒醫師也沒看診號 → 不擋
          _rs("下午", room="106", waiting=1),                    # 新鮮資料 → 不擋
          _rs("下午", room="107", stale=True, doctor="", light="5")]    # 快取沒醫師但有看診號 → 不知道
    assert offwork.unknown_rooms(rs) == {("101", 2), ("103", 2), ("104", 0), ("107", 2)}


def test_reenable_with_stale_running_room_does_not_celebrate(tk_root, tmp_path):
    rooms = [_rs("下午", waiting=2)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(16, 59))
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        ctl.set_enabled(False)                                   # 短暫關掉寵物
        rooms[:] = [_rs("下午", stale=True, waiting=2), _rs("早上", room="103", closed=True)]
        clock.t = _at(17, 0, 5)
        ctl.set_enabled(True)                                    # 17:00 打開:101 只有快取、103 關診
        v = next(iter(ctl.views.values()))
        assert ctl.state.offwork_done == "" and v.state != "dance"
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert ctl.state.offwork_done == ""
        rooms[:] = [_rs("下午", waiting=0, closed=True), _rs("早上", room="103", closed=True)]
        clock.t = _at(17, 2)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()           # 101 真的關診才放
    finally:
        ctl.shutdown()


def test_unfetched_room_blocks_celebration_on_startup(tk_root, tmp_path):
    rooms = [RoomStatus(room="101", light=""), _rs("下午", room="102", closed=True)]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(17, 0, 5))
    ctl.set_enabled(True)                                        # 剛開程式,101 還沒查到
    try:
        assert ctl.state.offwork_done == ""
        rooms[0] = _rs("下午", closed=True)
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
    finally:
        ctl.shutdown()


# ── 外審第 2 批第 6 輪 ────────────────────────────────────────────────

def test_reenable_with_stale_blank_doctor_room_does_not_celebrate(tk_root, tmp_path):
    rooms = [_rs("下午", doctor="", light="5", waiting=2)]
    ctl, clock = _controller(tk_root, tmp_path, rooms + [_rs("下午", room="103", waiting=1)], _at(16, 59))
    ctl.status_provider = lambda: list(rooms)
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        ctl.set_enabled(False)
        rooms[:] = [_rs("下午", doctor="", light="5", stale=True, waiting=2), _rs("下午", room="103", closed=True)]
        clock.t = _at(17, 0, 5)
        ctl.set_enabled(True)
        assert ctl.state.offwork_done == ""                      # 101 只有快取(沒醫師、燈號 5):不放
        rooms[:] = [_rs("下午", doctor="", light="9", waiting=0, closed=True), _rs("下午", room="103", closed=True)]
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
    finally:
        ctl.shutdown()


# ── 外審第 2 批第 7 輪 ────────────────────────────────────────────────

def test_closure_with_cleared_call_number_is_accepted(tk_root, tmp_path):
    p = offwork.clinic_progress([_rs("下午", doctor="", light="--", closed=True)])
    assert [(x.room, x.closed) for x in p] == [("101", True)] and offwork.finished_slots(p) == {2}
    done_am = _rs("早上", room="103", closed=True)               # 今天有門診的證據(有醫師)
    rooms = [_rs("下午", doctor="", light="5", waiting=2), done_am]
    ctl, clock = _controller(tk_root, tmp_path, rooms, _at(16, 50))
    ctl.status_provider = lambda: list(rooms)
    ctl.set_enabled(True)
    try:
        ctl.close_fortune()
        clock.t = _at(17, 0, 5)
        ctl._poll_status()
        assert ctl.state.offwork_done == ""                      # 101 還在看:等
        rooms[:] = [_rs("下午", doctor="", light="--", closed=True), done_am]   # 關診時看診號清成「--」
        clock.t = _at(17, 1)
        ctl._poll_status()
        assert ctl.state.offwork_done == D.isoformat()
    finally:
        ctl.shutdown()


# ── 閒置才慢慢爬、甩出去變慢、餵食選項看得到（使用者 2026-12-04） ──

def test_user_away_window():
    from cmuh_common.desk_pet.window import IDLE_CRAWL_MAX, IDLE_CRAWL_SECS, user_away
    assert IDLE_CRAWL_SECS == 15
    assert not user_away(None)                  # 查不到 → 當作有人在用
    assert not user_away(3.0)
    assert user_away(15.0) and user_away(600.0)
    assert not user_away(IDLE_CRAWL_MAX)        # 人不在很久了:停下來省電


def test_input_idle_seconds_is_safe():
    from cmuh_common.desk_pet.window import input_idle_seconds
    v = input_idle_seconds()
    assert v is None or v >= 0


def _crawl_ctl(tk_root, tmp_path, idle):
    from cmuh_common.desk_pet.window import DeskPetController
    ctl = DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: [],
                            rng=random.Random(1))
    box = {"idle": idle}
    ctl.idle_seconds = lambda: box["idle"]
    ctl.peek_side = lambda v: 0             # 探頭另外測(test_desk_pet_play):這裡只看爬行
    ctl.state.pets[0].stage = 4
    ctl.set_enabled(True)
    return ctl, box


def test_pet_only_crawls_when_keyboard_and_mouse_idle(tk_root, tmp_path):
    ctl, box = _crawl_ctl(tk_root, tmp_path, 1.0)
    try:
        v = next(iter(ctl.views.values()))
        x0 = v.x
        for _ in range(300):                    # 有人在用:10 秒內一步都不爬
            ctl._tick()
            v.step(1 / 30, 0.0)
            assert v.state != "walk"
        assert v.x == x0
        box["idle"] = 20.0
        ctl._tick()
        seen = set()
        for _ in range(600):
            v.step(1 / 30, 0.0)
            seen.add((v.state, v.x != x0))          # 爬出去又剛好走回原位也算爬過
        assert ("walk", True) in seen
        v.state, v.t = "walk", 5.0
        box["idle"] = 0.5                       # 一碰滑鼠就停
        ctl._tick()
        v.step(1 / 30, 0.0)
        assert v.state == "idle"
    finally:
        ctl.shutdown()


def test_crawl_is_slow(tk_root, tmp_path):
    ctl, _ = _crawl_ctl(tk_root, tmp_path, 20.0)
    try:
        ctl._tick()
        v = next(iter(ctl.views.values()))
        v.x = (ctl._wa[0] + ctl._wa[2]) / 2
        v.state, v.t, v.dir = "walk", 99.0, 1
        x0 = v.x
        for _ in range(30):
            v.step(1 / 30, 0.0)
        assert 0 < v.x - x0 <= 15 * ctl.scale / 3       # 一秒不到 15 px
    finally:
        ctl.shutdown()


def test_feed_menu_label_says_when_even_without_rooms(tk_root, tmp_path):
    ctl, _ = _crawl_ctl(tk_root, tmp_path, 0.0)
    try:
        ctl._poll_status()
        assert ctl._has_rooms is False
        labels = []

        class _M:
            def __init__(self, *a, **k):
                pass

            def add_command(self, label="", **k):
                labels.append(label)

            def __getattr__(self, _n):
                return lambda *a, **k: None
        import tkinter as tk
        orig = tk.Menu
        tk.Menu = _M
        try:
            ctl.open_menu(next(iter(ctl.views.values())), 10, 10)
        except Exception:  # noqa: BLE001 — 只看選單文字
            pass
        finally:
            tk.Menu = orig
        assert any(lb.startswith("餵食（") and "開診" not in lb for lb in labels)
    finally:
        ctl.shutdown()


def test_social_walk_stops_when_input_resumes(tk_root, tmp_path):
    ctl, box = _crawl_ctl(tk_root, tmp_path, 20.0)
    try:
        ctl.state.pets.append(model.Pet(id=20, name="b", stage=3, variety="mint"))
        ctl.rebuild()
        ctl._tick()
        a, b = list(ctl.views.values())
        called = []
        a.state = b.state = "idle"
        a.walk_to(a.x + 300, then=lambda: called.append(1))
        b.walk_to(b.x - 300)
        a.step(1 / 30, 0.0)
        assert a.state == "goto"
        box["idle"] = 0.2                       # 走到一半碰了滑鼠
        ctl._tick()
        pos = (a.x, b.x)
        for v in (a, b):
            v.step(1 / 30, 0.0)
        assert (a.x, b.x) == pos and a.state == b.state == "idle"
        assert a.goal is None and b.goal is None and not called
    finally:
        ctl.shutdown()
