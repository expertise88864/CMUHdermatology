# -*- coding: utf-8 -*-
"""splash 啟動視窗（白框孤兒回歸測試, 2026-07-09）。

實機案例：另一台電腦開主程式後，桌面殘留一個白色無邊框置頂方框。根因：
show() 蓋內容中途失敗（破損 tk 的 ttk 元件建不出來等）時，self._top 尚未賦值
→ close() 變 no-op → 半成品白色 Toplevel 永遠留在桌面。修正為「建好才現身＋
失敗即銷毀＋close 有 withdraw fallback」。無顯示器則整檔跳過。
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

try:                        # 模組層 import 不可在無 tkinter 的環境變成收集期錯誤；
    import tkinter as tk    # 真正要用時由 conftest 的 tk_root 夾具逐支 skip。
    from tkinter import ttk
except Exception:           # noqa: BLE001
    tk = ttk = None         # type: ignore[assignment]

from cmuh_common import splash as splash_mod  # noqa: E402
from cmuh_common import ui_theme as theme
from cmuh_common.splash import StartupSplash  # noqa: E402


@pytest.fixture
def root(tk_root):
    """[2026-08-02] 改用 conftest 的共用 root（見那裡的說明）。"""
    tk_root.withdraw()
    return tk_root


def _visible_toplevels(r) -> list:
    out = []
    for w in r.winfo_children():
        try:
            if isinstance(w, tk.Toplevel) and w.winfo_viewable():
                out.append(w)
        except Exception:
            continue
    return out


def test_show_close_roundtrip_no_leftover(root):
    sp = StartupSplash(root, "載入中…")
    sp.show()
    assert sp._top is not None
    sp.close()
    root.update()
    assert sp._top is None
    assert _visible_toplevels(root) == []       # 不留任何可見殘窗


def test_show_partial_failure_leaves_no_visible_orphan(root, monkeypatch):
    """[白框根因] 蓋內容中途失敗（模擬破損 tk 的元件）→ 不得留下可見的
    白色殘窗；且 close() 照常可呼叫不炸。修正前：殘窗可見且 close 無法移除。"""
    def boom(*_a, **_k):
        raise tk.TclError("broken ttk theme")
    monkeypatch.setattr(splash_mod.tk, "Label", boom)
    sp = StartupSplash(root, "載入中…")
    sp.show()                                    # 內部失敗，不拋出
    root.update()
    assert _visible_toplevels(root) == []        # 半成品絕不可見
    sp.close()                                   # no-op 也不可炸


def test_close_destroy_failure_falls_back_to_withdraw(root, monkeypatch):
    """destroy 失敗 → withdraw fallback 至少把白框藏起來。"""
    sp = StartupSplash(root, "載入中…")
    sp.show()
    top = sp._top
    assert top is not None
    monkeypatch.setattr(top, "destroy",
                        lambda: (_ for _ in ()).throw(tk.TclError("stuck")))
    sp.close()
    root.update()
    assert not top.winfo_viewable()              # 已被 withdraw 藏起
    assert sp._top is None
    try:
        top.destroy()                            # 清理
    except Exception:
        pass


def test_top_assigned_immediately_source_guard():
    """守門：self._top 必須在 Toplevel 建立後立即賦值（close 永遠找得到），
    且 show 失敗路徑要銷毀殘窗——防止日後改回「最後才賦值」的舊寫法。"""
    import inspect
    src = inspect.getsource(StartupSplash.show)
    assert src.index("self._top = top") < src.index("top.withdraw()")
    assert "top.deiconify()" in src              # 蓋好才現身


def test_close_withdraws_before_destroy_source_guard():
    """[白框殘影守門] close() 必須【先 withdraw(SW_HIDE) 再 destroy】並強制重繪殘影區——
    直接 destroy overrideredirect 白窗(主視窗還 withdrawn 時)會在桌面留純白殘影方框。"""
    import inspect
    src = inspect.getsource(StartupSplash.close)
    assert "top.withdraw()" in src and "top.destroy()" in src
    assert src.index("top.withdraw()") < src.index("top.destroy()"), \
        "close 必須先 withdraw 再 destroy,否則留白框殘影"
    assert "_repaint_ghost_region" in src, "close 應強制重繪 splash 曾佔的桌面區"


def test_geom_recorded_and_repaint_helper_exists(root):
    """show() 要記下 splash 位置(_geom),close() 的殘影重繪才有矩形可用。"""
    sp = StartupSplash(root, "載入中…")
    sp.show()
    assert sp._geom is not None and len(sp._geom) == 4   # (x,y,w,h)
    assert hasattr(sp, "_repaint_ghost_region")
    sp.close()
    root.update()
    assert sp._top is None
    assert _visible_toplevels(root) == []


def test_the_mark_and_one_line_are_shown_without_a_bar(root):
    asked = []

    def mark(size):
        asked.append(size)
        return tk.PhotoImage(master=root, width=size, height=size)

    sp = StartupSplash(root, mark=mark)
    sp.show()

    def under(widget):
        return [widget] + [one for child in widget.winfo_children() for one in under(child)]

    kinds = [one.winfo_class() for one in under(sp._top)]
    words = [one.cget("text") for one in under(sp._top) if one.winfo_class() == "Label" and one.cget("text")]
    assert len(asked) == 1 and words == ["中國醫皮膚科", "正在開啟…"] and "TProgressbar" not in kinds
    root.update()
    room = theme.Fonts(root).px
    assert (sp._top.winfo_width(), sp._top.winfo_height()) >= (room(320), room(112))      # 內容不會撐開視窗，要自己指定大小
    pictures = [one.cget("image") for one in under(sp._top) if one.winfo_class() == "Label" and one.cget("image")]
    assert len(pictures) == 1 and str(pictures[0]) in root.tk.splitlist(root.tk.call("image", "names"))     # 畫完以後圖還在
    sp.update_text("正在準備畫面…")
    assert sp._label_var.get() == "正在準備畫面…"
    sp.close()


def test_a_mark_that_can_not_be_drawn_leaves_the_words(root):
    sp = StartupSplash(root, mark=lambda _size: 1 / 0)
    sp.show()
    assert sp._top is not None and sp._top.winfo_viewable()
    sp.close()
