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


which = sys.argv[0] and os.environ["UI_WHICH"]
if which == "consult":
    import consult_query as m

    # 只用編造的資料：設定檔與內建預設都有真的信箱
    m.load_config = lambda: m.DEFAULT_CONFIG | {
        "username": "A12345", "password": "example", "backup_username": "", "backup_password": "",
        "recipients": ["one@example.com", "two@example.com"]}
    r = m.ConfigApp()
    pages(r, "consult")
elif which == "clock":
    import autoclock as m

    week = {f"{day}_{time}": time in ("am_in", "pm_out") and day != "sat"
            for day in ("mon", "tue", "wed", "thu", "fri", "sat")
            for time in ("am_in", "midday_in", "midday_out", "pm_out", "eve_out")}
    r = m.ClockApp([{"username": name, "password": "example", "schedule": week} for name in ("A12345", "B23456")])
    pages(r, "clock")
elif which == "duty":
    from datetime import datetime

    from clock.duty_dialog import DutyDialog

    r = tk.Tk()
    dialog = DutyDialog(r, None, {"A12345": "example"}, lambda *_a: None, now=lambda: datetime(2026, 12, 23, 14, 0))
    r.update()
    off(r, r.winfo_width(), r.winfo_height())
    shot(r, "duty")
    dialog.day.set(list(dialog._days)[3])
    shot(r, "duty_weekend")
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
    w._picked.set("發炎性/乾癬與鱗屑")
    w._browse()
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
elif which == "coord":
    import coord_detector as m

    r = tk.Tk()
    m.CoordinateDetectorApp(r)
    r.update_idletasks()
    off(r, r.winfo_width(), r.winfo_height())
    shot(r, "coord")
elif which == "float":
    from cmuh_common.floating_clinic import ClinicFloatingWindow, RoomStatus

    r = tk.Tk()
    r.withdraw()
    f = ClinicFloatingWindow(r, geometry="300x600+0+0")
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
