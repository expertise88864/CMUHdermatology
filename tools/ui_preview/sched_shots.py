import os
import tkinter as tk
from datetime import date

from harness import APP, DOCS, off, shot  # noqa: I001
import scheduler
from cmuh_common.roster.storage import RosterStorage

st = RosterStorage(APP + "/settings/roster")
today = date.today()
y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
R = [("R1", "許若晴"), ("R2", "蔡明哲"), ("R3", "鄭雅文"), ("R4", "吳承翰")]
st.save_config(
    {
        "r_members": [{"id": i, "name": n} for i, n in R],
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
root = tk.Tk()
root.withdraw()
root.state = lambda *a: None
app = scheduler.ScheduleApp(root)
off(root, 1920, 1040)
for i, nm in enumerate(app._containers):
    app._nb.select(i)
    root.update()
    if i == 1:
        t = app._built[nm]
        print([a for a in dir(t) if "auto" in a or "solve" in a or "run" in a][:20])
    shot(root, f"sched_{i}")
os._exit(0)
