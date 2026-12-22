"""量速度：匯入、建窗、切分頁（首次／再次）、重畫月曆、記憶體。無網路、無熱鍵。"""

import time

T0 = time.perf_counter()
import json
import os
import random
import sys
import tkinter as tk
from datetime import date, timedelta

from harness import DOCS, off  # noqa: I001


def ms(a):
    return round((time.perf_counter() - a) * 1000)


a = time.perf_counter()
import main

imp = ms(a)
main.place_tk_window_on_preferred_monitor = lambda r: None
main.get_primary_monitor_size = lambda: (1920, 1080)
main.AutomationApp.deferred_initialization = lambda self: None
root = tk.Tk()
root.withdraw()
a = time.perf_counter()
app = main.AutomationApp(root, {})
build = ms(a)
app.doctors_list = [{"name": n, "doc_no": c} for c, n in DOCS]
rnd = random.Random(5)
mon = date.today() - timedelta(days=date.today().weekday())


def fill(seed):
    r = random.Random(seed)
    for c, _n in DOCS:
        app.all_doctors_data[c] = {
            mon + timedelta(days=x): [
                {"session": s, "count": r.randint(5, 40), "room": "A101診", "is_stopped": False}
                for s in ("上午", "下午", "晚上")
            ]
            for x in range(35)
            if x % 7 < 6
        }


a = time.perf_counter()
off(root, 1920, 1040)
show = ms(a)


def flush():
    root.update_idletasks()
    root.update()


fill(1)
a = time.perf_counter()
app.refresh_all_calendars()
flush()
full = ms(a)
a = time.perf_counter()
app.refresh_all_calendars()
flush()
same = ms(a)
fill(2)
a = time.perf_counter()
app.refresh_all_calendars()
flush()
changed = ms(a)


def open_tab(tab):
    """照使用者點選單的路徑換頁；舊版沒有左側選單，直接換分頁。"""
    if hasattr(app, "_open_page"):
        app._open_page(app.notebook.tab(tab, "text"))
    else:
        app.notebook.select(tab)


tabs = {}
for t in app.notebook.tabs()[1:]:
    a = time.perf_counter()
    open_tab(t)
    flush()
    f = ms(a)
    open_tab(app.notebook.tabs()[0])
    flush()
    a = time.perf_counter()
    open_tab(t)
    flush()
    tabs[app.notebook.tab(t, "text")] = (f, ms(a))
    open_tab(app.notebook.tabs()[0])
    flush()
import psutil

print(
    json.dumps(
        dict(
            import_ms=imp,
            build_ms=build,
            first_paint_ms=show,
            calendar_full=full,
            calendar_same=same,
            calendar_changed=changed,
            tabs_first_again=tabs,
            rss_mb=round(psutil.Process().memory_info().rss / 1e6),
            widgets=sum(
                1
                for _ in __import__("itertools").chain(
                    [1],
                    root.tk.splitlist(
                        root.tk.eval(
                            "proc w {p} {set r {}; foreach c [winfo children $p] {lappend r $c; set r [concat $r [w $c]]}; return $r}; w ."
                        )
                    ),
                )
            ),
        ),
        ensure_ascii=False,
    )
)
sys.stdout.flush()      # os._exit 不會把還沒寫出的結果送出去
os._exit(0)
