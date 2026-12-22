import os
import tkinter as tk
from datetime import date

from harness import APP, DOCS, off, shot  # noqa: I001
import scheduler
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage

st = RosterStorage(APP + "/settings/roster")
service = RosterService(st)
today = date.today()
y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
R = [("R1", "許若晴"), ("R2", "蔡明哲"), ("R3", "鄭雅文"), ("R4", "吳承翰")]
st.save_config(
    {
        "r_members": [{"id": i, "name": n, "level": lv} for (i, n), lv in zip(R, ("R1", "R2", "R3", "R3"), strict=True)],
        "vs_members": [{"id": c, "name": n} for c, n in DOCS[:5]],
        "pgy_members": [{"id": "P1", "name": "周子安"}, {"id": "P2", "name": "徐浩"}],
        "points": {"weekday": 1, "weekend": 2, "national_holiday": 1},
        "duty_range_soft": [7, 9],
    }
)
st.save_clinic_template(
    {
        "template": {
            str(d): {"上午": [{"room": "101"}, {"room": "102"}], "下午": [{"room": "101"}]} for d in range(5)
        }
    }
)
first = date(y, m, 1)
days = [date(y, m, d) for d in range(1, (date(y + m // 12, m % 12 + 1, 1) - first).days + 1)]
for k, day in enumerate(days):
    service.set_cell("r", f"{y:04d}-{m:02d}", day, R[k % 4][0])
    service.set_cell("vs", f"{y:04d}-{m:02d}", day, DOCS[k // 2 % 5][0])
    if day.weekday() < 5:
        for part, rooms in (("上午", ("101", "102")), ("下午", ("101",))):
            for n, slot in enumerate(("照光", "治療室", *rooms)):
                service.set_day_slot(f"{y:04d}-{m:02d}", day, part, slot, ["P1" if (k + n) % 2 else "P2"])
root = tk.Tk()
root.withdraw()
root.state = lambda *a: None
app = scheduler.ScheduleApp(root)
width, height = (int(n) for n in os.environ.get("UI_SIZE", "1920x1040").split("x"))
off(root, width, height)
suffix = os.environ.get("UI_SFX", "")
for i, nm in enumerate(app._containers):
    app._nb.select(i)
    root.update()
    if nm == "設定":
        pages = app._built[nm]._pages
        for k, title in enumerate(pages._pages):
            pages.open(title)
            shot(root, f"set{k}{suffix}")
    else:
        shot(root, f"sched{i}{suffix}")
os._exit(0)
