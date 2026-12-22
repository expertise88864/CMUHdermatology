import json
import os
import random
import tkinter as tk
from datetime import date, datetime, timedelta

from harness import APP, DOCS, off, shot  # noqa: I001

W, H = (int(x) for x in os.environ.get("UI_SIZE", "1920x1040").split("x"))
SFX = os.environ.get("UI_SFX", "")
json.dump(
    [{"name": n, "doc_no": c} for c, n in DOCS],
    open(APP + "/settings/doctors.json", "w", encoding="utf-8"),
    ensure_ascii=False,
)
import main

main.place_tk_window_on_preferred_monitor = lambda r: None
main.get_primary_monitor_size = lambda: (W, 1080 if W == 1920 else 768)
main.AutomationApp.deferred_initialization = lambda self: None
main.DOCTORS = [{"name": n, "doc_no": c} for c, n in DOCS]
main.DOCTOR_NAMES = [n for _, n in DOCS]
root = tk.Tk()
root.withdraw()
app = main.AutomationApp(root, {})
print("theme", app._get_ui_theme_mode())
app.doctors_list = [{"name": n, "doc_no": c} for c, n in DOCS]
rnd = random.Random(5)
mon = date.today() - timedelta(days=date.today().weekday())
rooms = ["A101診", "A102診", "A103診", "A104診", "A105診", "218診"]
for i, (c, _n) in enumerate(DOCS):
    d = {}
    for w in range(5):
        for wd in range(6):
            it = []
            for s in ("上午", "下午", "晚上"):
                if rnd.random() < 0.30 and not (wd == 5 and s != "上午"):
                    k = rnd.choice([12, 23, 31, 38, 45, 52, 58, 64])
                    x = rnd.random()
                    it.append(
                        {
                            "session": s,
                            "count": "休診" if x < 0.08 else k,
                            "room": rooms[(i + wd) % 6],
                            "is_stopped": x > 0.86,
                        }
                    )
            if it:
                d[mon + timedelta(days=w * 7 + wd)] = it
    app.all_doctors_data[c] = d
off(root, W, H)
app.refresh_all_calendars()
app.duty_row1_prefix_var.set("今日值班")
app.duty_row1_name_var.set("許若晴")
app.duty_row1_vs_lbl_var.set("VS")
app.duty_row1_vs_name_var.set("林書宇")
app.duty_row2_prefix_var.set("週六值班")
app.duty_row2_name_var.set("蔡明哲")
app.duty_row2_vs_lbl_var.set("VS")
app.duty_row2_vs_name_var.set("陳怡安")
app.load_clinic_settings() if False else None
names = {
    "總覽": "overview",
    "未來週次查詢": "future",
    "診斷書": "cert",
    "門診動態": "clinic",
    "小工具": "tools",
    "縮寫速寫": "abbrev",
    "休閒模式": "leisure",
    "設定": "settings",
    "系統日誌": "log",
}
for t in app.notebook.tabs():
    nm = app.notebook.tab(t, "text")
    app.notebook.select(t)
    root.update()
    if nm == "門診動態":
        result = {"reg64_time_code": "3", "status": "更新成功"}
        rows = [
            ({"doc_name": "林書宇", "light": "47", "waiting": 12, "total": 58, "completed": 46}, {}, "42分"),
            ({"doc_name": "陳怡安", "light": "--", "waiting": 0, "total": 36, "status": "尚未開診"}, {}, ""),
            (
                {"doc_name": "張以恩", "light": "15", "waiting": 18, "total": 45, "completed": 14}
                | {"from_cache": True, "saved_at": "2026-12-22T18:32:00"},
                {},
                "~1.1時",
            ),
            (
                {"doc_name": "吳承翰", "light": "61", "waiting": 0, "total": 61, "completed": 61},
                {"actual_closing_dt": datetime(2026, 12, 22, 20, 41)},
                "",
            ),
        ]
        for i, (fields, tracker, est) in enumerate(rows):
            app.update_single_clinic_ui(i, result | fields, tracker, est=est, hist="43", prev="16:52")
        app.update_single_clinic_ui_error(4, {"reg64_time_code": "3", "status": "連線逾時"})
        root.update()
    shot(root, f"main_{names.get(nm, nm)}{SFX}")
if not SFX:
    app._show_notice("熱鍵忙碌中", "上一個指令還在執行，請稍候再試。", "warn", 0)
    root.update()
    for x in app._active_notices:
        shot(x, "notice")
os._exit(0)
