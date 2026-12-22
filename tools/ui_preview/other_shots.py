import os
import sys
import tkinter as tk

from harness import off, shot  # noqa: I001

which = sys.argv[0] and os.environ["UI_WHICH"]
if which == "consult":
    import consult_query as m

    r = m.ConfigApp()
    off(r, max(r.winfo_reqwidth(), 900), max(r.winfo_reqheight(), 720))
    shot(r, "consult")
elif which == "clock":
    import autoclock as m

    r = m.ClockApp({"accounts": []} if False else [])
    off(r, max(r.winfo_reqwidth(), 900), max(r.winfo_reqheight(), 700))
    shot(r, "clock")
elif which == "coord":
    import coord_detector as m

    r = tk.Tk()
    m.CoordinateDetectorApp(r)
    off(r, max(r.winfo_reqwidth(), 500), max(r.winfo_reqheight(), 420))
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
