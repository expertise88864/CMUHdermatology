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
fake = {"R1": "趙安", "R2": "錢平", "R3": "孫樂", "R4": "李和"}      # 不要把預設的真實姓名畫進圖裡
app.alert_email_recipients = [f"{who}@example.com" for who in ("duty", "ward.secretary", "resident1", "resident2", "resident3")]
app.threshold_settings["stop_alerts"] = {DOCS[0][1]: {"0下午": 60, "2晚上": 90}, DOCS[3][1]: {"3上午": 55}}
app.r_doctor_map = {k: v | {"name": fake[k]} for k, v in app.r_doctor_map.items()}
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
                            "count": "休診" if x < 0.08 else "已額滿" if x < 0.14 else k,
                            "last_count": 61,
                            "room": rooms[(i + wd) % 6],
                            "is_stopped": x > 0.86,
                        }
                    )
            if it:
                d[mon + timedelta(days=w * 7 + wd)] = it
    app.all_doctors_data[c] = d
if os.environ.get("UI_NOW"):         # UI_NOW=13:50：假裝現在是這個時間，早診有人看完、有人還在看
    from main_window import calendar_grid

    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            hour, minute = map(int, os.environ["UI_NOW"].split(":"))
            return datetime.combine(date.today(), datetime.min.time().replace(hour=hour, minute=minute))

    calendar_grid.datetime = _Clock
    morning = [n for c, n in DOCS for it in app.all_doctors_data[c].get(date.today(), []) if it["session"] == "上午"]
    for i, name in enumerate(morning):
        app._today_sessions.note(name, "上午", ended=i % 3 != 1)
        app._reg64_last_good_total[(name, "上午")] = (date.today(), 31 + 7 * i)
off(root, W, H)
now = datetime.now().timestamp()
app._live_data_times = {c: now - 600 for c, _n in DOCS[1:]}
app.refresh_all_calendars()
app.duty_row1_prefix_var.set("今日(12/22 週二) 值班:")
app.duty_row1_name_var.set("許若晴")
app.duty_row1_vs_lbl_var.set("VS")
app.duty_row1_vs_name_var.set("林書宇")
app.duty_row2_prefix_var.set("當週(12/26 週六) 值班:")
app._heavy_modules_ready = True
app.last_refresh_text.set("更新: 10:00:00")
app.status_text.set("狀態: 閒置（最新更新: 10:00:00）")
app.hotkey_text_label.config(
    text="F1–F3 照光　F4 醫令　F6 診斷碼　F7 門診動態　F8 快速輸入　F9 腫瘤　F10 切片　F11 快速完成　F12 中止"
)
app._refresh_hotkey_state()
root.after(200, app._refresh_hotkey_state)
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
    if nm == "設定":
        for i, category in enumerate(app._settings_frames):
            app._open_settings_category(category)
            if category == "系統日誌":
                app.log_text_widget.configure(state="normal")
                app.log_text_widget.insert("end", "10:00:00 [INFO]: 門診人數更新完成\n" * 60)
            if i == 1:
                app.r_doctor_entries["R1"]["name_var"].set("周明")       # 有修改還沒儲存
            root.update()
            shot(root, f"main_settings_{i}{SFX}")
            app._discard_settings_changes()
        continue
    if nm == "小工具":                      # 滑鼠指到第一張卡片
        every = [app.root]
        for widget in every:
            every += widget.winfo_children()
        tile = next(widget for widget in every if type(widget).__name__ == "ToolCard")
        shot(root, f"main_tools{SFX}")
        tile._light(True)
        busy = [widget for widget in every if type(widget).__name__ == "ToolCard"][3]
        busy._running = lambda: True
        busy._look()
        finder = next(widget for widget in every if type(widget).__name__ == "PlaceFinder")
        for asked, picture in (("SICU", "tools_sicu"), ("RCC1", "tools_rcc1")):
            finder.asked.set(asked)
            root.update()
            shot(root, f"main_{picture}{SFX}")
        root.update()
        nm = "小工具_hover"
        names[nm] = "tools_hover"
    if nm in ("總覽", "未來週次查詢"):
        root.after(300, lambda: None)
        shot(root, f"main_{names[nm]}{SFX}")
        app._pick_doctor("吳承翰")
        root.update()
        nm += "_picked"
        names[nm] = names[nm.removesuffix("_picked")] + "_picked"
    shot(root, f"main_{names.get(nm, nm)}{SFX}")
    app._pick_doctor("")
import cmuh_common.clock_status as clock

clock.load_clock_account = lambda: ("D12345", "")
dialog = app.open_clock_account_dialog()
shot(dialog, f"main_clock_ask{SFX}")
app._edit_clock_account(dialog, "D12345")
root.update()
shot(dialog, f"main_clock_edit{SFX}")
if not SFX:
    app._show_notice("熱鍵忙碌中", "上一個指令還在執行，請稍候再試。", "warn", 0)
    root.update()
    for x in app._active_notices:
        shot(x, "notice")
os._exit(0)
