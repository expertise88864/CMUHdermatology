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
    "小工具": "clinic",
    "縮寫速寫": "abbrev",
    "休閒模式": "leisure",
    "設定": "settings",
    "系統日誌": "log",
}
for t in app.notebook.tabs():
    nm = app.notebook.tab(t, "text")
    app.notebook.select(t)
    root.update()
    if nm == "小工具":
        rows = [
            ("林書宇", "47", "38", "12", 58),
            ("陳怡安", "23", "19", "9", 41),
            ("張以恩", "--", "0", "-", 36),
            ("吳承翰", "61", "55", "0", 61),
            ("黃品睿", "15", "12", "18", 45),
        ]
        for i, (d, l, c, w, t) in enumerate(rows):
            app.clinic_ui_elements[i]["room_var"].set(str(101 + i)) if "room_var" in app.clinic_ui_elements[
                i
            ] else None
            r = {
                "doc_name": d,
                "light": l,
                "waiting": w,
                "total": t,
                "reg64_time_code": "3",
                "status": "尚未開診" if l == "--" else "",
            }
            tr = {"doc_name": d, "phototherapy_count": i}
            if i == 3:
                tr["actual_closing_dt"] = datetime(2026, 12, 22, 20, 41)
            app.update_single_clinic_ui(i, r, tr, "3.2分")
            for k, v in (("completed", c), ("est_remain", "42分" if w != "0" else "—")):
                if k in app.clinic_ui_elements[i]:
                    app.clinic_ui_elements[i][k].config(text=v)
        print(list(app.clinic_ui_elements[0]))
    shot(root, f"main_{names.get(nm, nm)}{SFX}")
if not SFX:
    app._show_notice("熱鍵忙碌中", "上一個指令還在執行，請稍候再試。", "warn", 0)
    root.update()
    for x in app._active_notices:
        shot(x, "notice")
os._exit(0)
