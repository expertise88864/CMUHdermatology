"""共用的 Tk 視窗：一支測試留下的東西不可以影響下一支。"""
import threading
import tkinter as tk
from tkinter import font as tkfont

import pytest
from PIL import Image, ImageTk


def test_one_test_shrinks_the_window(tk_root):
    tk_root.geometry("200x100")
    tk_root.update()


def test_the_next_one_gets_the_natural_size_back(tk_root):
    tk.Frame(tk_root, width=700, height=500).pack()
    tk_root.update_idletasks()
    assert (tk_root.winfo_reqwidth(), tk_root.winfo_reqheight()) == (700, 500)
    tk_root.deiconify()
    tk_root.update()
    assert tk_root.winfo_width() == 700 and tk_root.winfo_height() == 500


@pytest.mark.parametrize("make", [
    lambda root: ImageTk.PhotoImage(Image.new("RGB", (2, 2)), master=root), lambda root: tk.PhotoImage(master=root), lambda root: tk.StringVar(root),
    lambda root: tkfont.Font(root, size=9), lambda root: ImageTk.BitmapImage(Image.new("1", (2, 2)), master=root)])
def test_a_background_thread_that_frees_a_tk_object_is_not_held_up(tk_root, make):
    held = [make(tk_root) for _n in range(8)]
    worker = threading.Thread(target=held.clear, daemon=True)
    worker.start()
    worker.join(5)                                          # 沒有主迴圈在跑；以前每一個要等 1 秒
    assert not worker.is_alive() and not held
