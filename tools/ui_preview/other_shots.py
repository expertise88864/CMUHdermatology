import os
import sys
import tkinter as tk

from harness import off, shot  # noqa: I001



def pages(window, name):
    """每個分類各一張，用程式自己開的大小。"""
    window.update()
    off(window, window.winfo_width(), window.winfo_height())
    for number, title in enumerate(window.pages._pages):
        window.pages.open(title)
        shot(window, f"{name}{number}")


def every(widget):
    for child in widget.winfo_children():
        yield child
        yield from every(child)


def consult_day():
    """會診首頁的一天（編造的）。"""
    import time

    from cmuh_common.consult_glance import Setup, glance

    now = time.time()
    done = [{"run_id": "a", "stage": stage, "outcome": outcome, "observed_at": now - 180, "run_started_at": now - 180, "seq": n,
             "run_order": 1, "reason": "none", "error": "none"}
            for n, (stage, outcome) in enumerate((("query", "ok"), ("roster", "ok"), ("done", "no_new")))]
    letters = [{"state": "confirmed", "created_at": now - 60 * n, "observed_at": now - 60 * n,
                "counts": {"confirmed": 2, "transient_refused": 0, "permanent_refused": 0, "unknown": 0}} for n in (68, 195, 1290)]
    notified = {"ids": ["x"] * 7, "today": {"date": time.strftime("%Y-%m-%d"), "new": 4}}
    return glance(done, letters[0], letters, notified, Setup(True, True, False, 3), now)


which = sys.argv[0] and os.environ["UI_WHICH"]
if which == "consult":
    import consult_query as m

    # 只用編造的資料：設定檔與內建預設都有真的信箱
    m.load_config = lambda: m.DEFAULT_CONFIG | {
        "username": "A12345", "password": "example", "backup_username": "", "backup_password": "",
        "recipients": ["one@example.com", "two@example.com"]}
    m.ConfigApp._refresh_runtime_summary = lambda self: None
    r = m.ConfigApp()
    r.home.show(consult_day())
    pages(r, "consult")
elif which == "clock":
    import autoclock as m

    week = {f"{day}_{time}": time in ("am_in", "pm_out") and day != "sat"
            for day in ("mon", "tue", "wed", "thu", "fri", "sat")
            for time in ("am_in", "midday_in", "midday_out", "pm_out", "eve_out")}
    accounts = [{"username": name, "password": "example", "schedule": week} for name in ("A12345", "B23456")]
    m.ClockApp._refresh_home = lambda self: None
    r = m.ClockApp(accounts)
    from datetime import datetime

    from cmuh_common.clock_glance import today

    monday = {"date": "2026-12-28", "clock_done": [["mon_am_in", "A12345"], ["mon_am_in", "B23456"]],
              "clicks": [["mon_am_in", "A12345", "2026-12-28T07:33:10", 1], ["mon_am_in", "B23456", "2026-12-28T07:34:02", 1]]}
    r.home.show(today(accounts, monday, datetime(2026, 12, 28, 9, 20), {name: end for name, (_s, end) in m.VALIDATION_WINDOWS.items()}))
    pages(r, "clock")
    r.pages.open("帳號與時間")
    r.schedule_vars["sat_am_in"].set(True)
    shot(r, "clock_changed")
elif which == "duty":
    from datetime import datetime
    from types import SimpleNamespace

    from clock.duty_dialog import AT, DutyDialog

    r = tk.Tk()
    group = SimpleNamespace(busy=set())
    dialog = DutyDialog(r, group, dict.fromkeys(("A12345", "B23456", "C34567", "D45678"), "example"), lambda *_a: None,       # type: ignore[arg-type]
                        now=lambda: datetime(2026, 12, 23, 14, 0))
    dialog.ticks["A12345"].set(True)
    r.update()
    off(r, r.winfo_width(), r.winfo_height())
    shot(r, "duty")
    dialog.day.set(list(dialog._days)[3])
    shot(r, "duty_weekend")
    dialog.day.set(next(iter(dialog._days)))
    dialog.rows[0].count.set("2")
    dialog.add_part()
    dialog.rows[1].count.set("3")
    dialog.add_part()
    dialog.rows[2].how.set(AT)
    dialog.rows[2].at.set("02:00")
    dialog.ticks["B23456"].set(True)
    r.update()
    shot(r, "duty_parts")
    dialog.rows[2].at.set("21:00")
    shot(r, "duty_wrong")
elif which == "booking":
    from datetime import date

    from cmuh_common import booking, ui_widgets
    from cmuh_common import ui_theme as theme
    from main_window.booking_dialog import BookingDialog, Clinic

    r = tk.Tk()
    fonts = theme.Fonts(r, 1.0)
    ui_widgets.install(r)
    r.geometry("900x700+0+0")
    window = BookingDialog(r, fonts, Clinic("吳承翰", "D00004", date(2027, 1, 11), "上午", "104", 3), lambda: None,
                           lambda *_a: booking.Slot("1160111#1#D00004", "台中", False), lambda *_a: None)

    def look(name):
        window.update()
        off(window, window.winfo_reqwidth(), window.winfo_reqheight())
        shot(window, name)

    window._found(booking.Slot("1160111#1#D00004", "台中", False))
    look("booking_ask")
    window._confirm("A123456789", "身分證字號", "01", "05")
    look("booking_check")
    said = ("複診預約掛號成功，祝您早日康復!! 您填入的資料如下:\n姓 名: 王XX\n病歷號: 0000000000\n日 期: 116年1月11日\n時 段: 上 午\n"
            "醫 師: 吳承翰(D00004)\n診 間: A104診\n掛 號: 73 (依掛號順序看診)\n看診地點: 第一醫療大樓１樓")
    window._replied(booking.Reply(said, False))
    look("booking_done")
    window._replied(booking.Reply("掛號失敗 !! 錯誤原因:重複掛號...", False))
    look("booking_again")
    window._found(booking.NotBooked("這一節已經停止網路掛號（額滿、止掛或時間已過）。"))
    look("booking_full")
    window._replied(booking.Reply("（院方說的不是成功時，這裡照原文顯示）", False))
    look("booking_reply")
    window._replied(booking.Unsure())
    look("booking_unsure")
elif which == "duty_status":
    import tempfile
    from datetime import datetime, timedelta
    from pathlib import Path

    from clock.duty_clock import DutyClock
    from clock.duty_plan import Part, in_parts, new_duty
    from clock.duty_status import DutyStatus

    day = datetime(2026, 12, 23, 18, 0)
    clock = DutyClock(Path(tempfile.mkdtemp()) / "duty.json", None, None)       # type: ignore[arg-type]
    clock._ahead = timedelta(seconds=-46)
    duty = new_duty("A12345", day, 8)
    clock._duty = duty
    r = tk.Tk()
    other = DutyClock(Path(tempfile.mkdtemp()) / "duty.json", None, None)       # type: ignore[arg-type]
    view = DutyStatus(r, [(clock, duty, ""), (other, in_parts("B23456", day, [Part(2), Part(3, after=timedelta(hours=2))]), "")])
    r.update()
    off(r, r.winfo_width(), r.winfo_height())

    def state(name, **values):
        for key, value in values.items():
            setattr(duty, key, value)
        view.show()
        shot(r, name)

    state("duty_status_start")
    cards = [[(day + timedelta(minutes=m)).isoformat(), "hand" if m == 38 else ""] for m in (0, 7, 38, 45, 76)]
    state("duty_status_running", cards=cards, done=2, last_out=day + timedelta(minutes=45), last_in=day + timedelta(minutes=76))
    clock.trouble = day + timedelta(minutes=82), "打卡網頁沒有回應（ERR_CONNECTION_RESET）"
    state("duty_status_trouble")
    clock.trouble = None
    state("duty_status_pressed", clicked=day + timedelta(minutes=85))
    view._why = "19:23 的下班按了 3 次，網頁上都沒有紀錄"
    state("duty_status_ended")
    view.who.set(1)
    view._choose()
    shot(r, "duty_status_parts")
elif which == "codes":
    from cmuh_common.paths import get_conf_path
    from dxcodes.usage import Usage
    from dxcodes.window import DiagnosisWindow

    r = tk.Tk()
    w = DiagnosisWindow(r, Usage(get_conf_path("diagnosis_codes.json")), lambda _text: True)     # 不碰真的剪貼簿
    while w.book is None:
        r.update()
    off(r, r.winfo_width(), r.winfo_height())
    size = os.environ.get("UI_SFX", "")
    shot(r, "codes_home" + size)
    for name, text in (("dm", "糖尿病"), ("old", "E850"), ("ca", "乳癌"), ("eczema", "香港腳"), ("group", "BCC"), ("site", "右腳 蜂窩"), ("typo", "psoriais"), ("wound", "右手 擦傷"), ("nothing", "xyzzy")):
        w.query.set(text)
        shot(r, f"codes_{name}{size}")
    w.query.set("L40.0")
    w._open("L40.0")
    shot(r, "codes_copied" + size)
    w.query.set("")
    w.search_for("乾癬")
    shot(r, "codes_section" + size)
    w._open("@a")
    shot(r, "codes_map" + size)
    w._region("nose")
    w.list.step(1)
    shot(r, "codes_nose" + size)
    w._leave_group()
    w._open("@w")
    w._region("foot_r")
    w.list.step(1)
    shot(r, "codes_foot" + size)
elif which == "codes_start":
    import diagnosis_codes as m                     # 從程式的入口開始跑

    def loop(window, _n=0):
        off(window, window.winfo_width(), window.winfo_height())
        for _ in range(300):
            window.after(10)
            window.update()
        shot(window, "codes_start")

    tk.Tk.mainloop = loop
    print("exit", m.main())
elif which == "float":
    from cmuh_common.floating_clinic import ClinicFloatingWindow, RoomStatus

    r = tk.Tk()
    r.withdraw()
    f = ClinicFloatingWindow(r, geometry="300x600+0+0", on_diagnoses=lambda: None)
    f.update_rooms(
        [
            RoomStatus("101", "晚上", "林書宇", "47", 12, fetched=True),
            RoomStatus("102", "晚上", "陳怡安", "23", 9, fetched=True),
            RoomStatus("104", "晚上", "黃品睿", "15", 18, fetched=True, stale=True),
        ]
    )
    import time

    t = time.time()
    while time.time() - t < 0.7:
        r.update()
    f._content.attributes("-alpha", 0.004)
    f.win.attributes("-alpha", 0.004)
    f._content.attributes("-topmost", 0)
    f.win.attributes("-topmost", 0)
    shot(f._content, "float")
    shot(f.win, "float_bar")
elif which == "choose":
    from cmuh_common import ui_theme, ui_widgets
    from datetime import date

    from dxcodes.book import Book
    from dxcodes.finer import Finer
    from dxcodes.notes import Reader
    from dxcodes.search import Search
    from main_window.diagnosis_fill import Chooser, Option, aside, options

    book = Book()
    reader, engine, finer = Reader(book), Search(book), Finer(book)
    reading = reader.sort_out("PH: no DM, HBV/HCV, CAD s/p PCI. HTN(+), CKD stage 3", "(2026/12/20) A: psoriasis, IH over left cheek, drug-induced eczema",
                              today=date(2026, 12, 23))
    real = [*options([("", "")] * 6, reading.found, lambda _code: ""), *aside(reading)]
    r = tk.Tk()
    r.withdraw()
    ui_widgets.install(r)
    last = "最近一次　2026/12/20"
    old = [Option("L40.9", "乾癬", "", 0, True, "原有診斷")]
    first = [Option("L92.0", "環狀肉芽腫", "r/o granuloma annulare", None, False, "問題 1", last),
             Option("B35.3", "足癬", "r/o tinea pedis", None, False, "問題 1", last), Option("L30.9", "皮膚炎", "r/o eczema", None, False, "問題 1", last),
             Option("L70.0", "尋常性痤瘡", "acne vulgaris", None, True, "問題 2", last)]
    more = [Option("B35.1", "甲癬", "onychomycosis", None, False, "問題 3", "2026/11/08"), Option("L21.9", "脂漏性皮膚炎", "SD", None, False, "問題 4", "2026/11/08"),
            Option("B02.9", "帶狀疱疹未伴有併發症", "herpes zoster", None, False, "問題 5", "2026/10/03")]
    rest = [Option("I10", "本態性(原發性)高血壓", "HTN", None, False, "其他病史"), Option("N18.6", "末期腎疾病", "ESRD", None, False, "其他病史"),
            Option("E11.9", "第二型糖尿病，未伴有併發症", "DM", None, False, "其他病史")]
    past = [Option("I10", "本態性(原發性)高血壓", "", 0, True, "原有診斷"), Option("L30.9", "皮膚炎", "", 1, True, "原有診斷"),
            Option("L28.1", "結節性癢疹", "Prurigo nodularis", None, False, "問題 1", "2025/01/17　超過三個月"),
            Option("B86", "疥瘡", "scabies", None, False, "問題 2", "2024/11/08　超過三個月")]
    many = [Option(f"L{n}.0", "較早的診斷", "…", None, False, f"問題 {n}", "2026/10/01") for n in range(60, 74)]
    for name, some in (("choose_sorted", real), ("choose_refused", real), ("choose_few", old + first[:2]), ("choose", old + first + more + rest), ("choose_open", old + first + more + rest),
                       ("choose_many", old + first + more + many + rest), ("choose_search", old + first + rest), ("choose_added", old + first + rest),
                       ("choose_none", old), ("choose_old", past), ("choose_old_open", past),
                       ("choose_finer", old + first + more + rest), ("choose_finer_deep", old + first + more + rest), ("choose_finer_done", old + first + more + rest)):
        c = Chooser(r, ui_theme.Fonts(r), some, engine,
                    ("病歷裡的診斷都已經輸入了", "") if name == "choose_none" else
                    ("近三個月的診斷都已經輸入了", "較早的收在下面，點開可以選。") if name == "choose_old" else
                    ("近三個月的病歷裡沒有找到診斷", "下面是較早的診斷，需要的再勾。") if name == "choose_old_open" else ("", ""), name == "choose_old_open", finer)
        if name.startswith("choose_finer"):
            links = [one for one in every(c.window) if str(one.cget("text") if one.winfo_class() == "Label" else "") == "再選細一點"]
            links[-1 if name == "choose_finer_deep" else 0].invoke()
            if name != "choose_finer":
                c._panel[1].choose(4 if name == "choose_finer_deep" else 3)
        if name in ("choose_open", "choose_many"):
            next(one for one in every(c.window) if one.winfo_class() == "TButton" and str(one.cget("text")).startswith("顯示較早")).invoke()
        if name == "choose_refused":
            next(one for one in every(c.window) if one.winfo_class() == "TButton" and str(one.cget("text")).startswith("病歷寫沒有")).invoke()
        if name == "choose_search":
            c._search.begin("seborr")
            c._search._look()
        if name == "choose_added":
            c._add("L82.1", "其他脂漏性角化病")
        c.window.attributes("-topmost", False)
        c.window.update_idletasks()
        off(c.window, c.window.winfo_reqwidth(), c.window.winfo_reqheight())
        shot(c.window, name)
elif which == "splash":
    from cmuh_common.splash import StartupSplash

    r = tk.Tk()
    r.withdraw()
    s = StartupSplash(r)
    s.show()
    w = s._top
    w.attributes("-alpha", 0.004)
    shot(w, "splash")
os._exit(0)
