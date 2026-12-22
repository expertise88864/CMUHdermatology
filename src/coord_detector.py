# -*- coding: utf-8 -*-
"""中國醫皮膚科點座標偵測程式（重構自 中國醫皮膚科點座標偵測程式.pyw v2）。

功能（保留原行為）：
- F8 熱鍵記錄當前時間、座標與顏色
- 視窗加寬並啟用手動縮放
- 滑鼠靜止時不重複截圖（_last_pos 暫存）
- 狀態列訊息 2 秒後自動還原預設提示

【新增】
- 接入線上更新（原本沒有），啟動時非阻塞檢查 GitHub manifest
- 改用 cmuh_common.deps_runtime / paths（雙軌相容）
"""
from __future__ import annotations

import os
import sys
import threading

# === 必須在最前面：把 src/ 加到 sys.path（pyw 與 exe 模式都要）===
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# === 自動依賴安裝 ===
from cmuh_common.deps_runtime import ensure_dependencies  # noqa: E402

REQUIRED_LIBS = [
    ("requests", "requests"),
    ("keyboard", "keyboard"),
    ("pyautogui", "pyautogui"),
    ("Pillow", "PIL"),
]
ensure_dependencies(REQUIRED_LIBS, bootstrap=True)

# === 主要 import（依賴已就緒）===
import logging  # noqa: E402
import tkinter as tk  # noqa: E402
from datetime import datetime  # noqa: E402
from tkinter import messagebox, ttk  # noqa: E402

import keyboard  # noqa: E402
import pyautogui  # noqa: E402
from PIL import ImageGrab  # noqa: E402

from cmuh_common import ui_theme as theme, ui_widgets  # noqa: E402
from cmuh_common.logging_setup import setup_logging  # noqa: E402
from cmuh_common.paths import get_log_path  # noqa: E402
from cmuh_common.platform_win import set_dpi_awareness  # noqa: E402
from cmuh_common.ui_layout import px, section  # noqa: E402
from cmuh_common.version import CURRENT_VERSION  # noqa: E402

# DPI 感知必須在任何視窗/座標讀取前設定，且要與 main.py / scheduler.py 一致
# （都用 per-monitor v2），否則本工具記錄的座標(邏輯像素)會與自動化執行時
# 使用的座標(實體像素)在縮放螢幕上對不上。
set_dpi_awareness()

setup_logging(get_log_path("coord_detector.log"))
logging.info("=== coord_detector v%s 啟動 ===", CURRENT_VERSION)


def _check_update_in_background() -> None:
    """非阻塞檢查線上更新（失敗時不影響主流程）。"""
    try:
        from cmuh_common.paths import restart_self
        from cmuh_common.updater import check_and_update, need_restart_after_update
        result = check_and_update()
        if need_restart_after_update(result):
            logging.info("座標偵測程式偵測到新版，將重啟…")
            restart_self(hard_exit_code=1)
    except Exception:
        logging.debug("背景更新檢查失敗（不影響主流程）", exc_info=True)


class CoordinateDetectorApp:
    """搬自原 中國醫皮膚科點座標偵測程式.pyw。所有 UI 行為保持一致。"""

    HOTKEY = "F8"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"座標與顏色偵測器 v{CURRENT_VERSION}")

        ui_widgets.install(root)
        self.root.geometry(f"{px(root, 460)}x{px(root, 430)}")
        self.root.minsize(px(root, 420), px(root, 380))
        self.root.resizable(True, True)
        self.root.attributes("-topmost", True)

        self._status_after_id: str | None = None

        self.main_frame = ttk.Frame(root, padding=px(root, 16))
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        section(self.main_frame, "滑鼠指到的位置", f"按 {self.HOTKEY} 記下目前的座標與顏色。", first=True)
        info = ttk.Frame(self.main_frame)
        info.pack(fill=tk.X)
        info.columnconfigure(1, weight=1)
        self.coord_var = tk.StringVar(value="(..., ...)")
        self.rgb_var = tk.StringVar(value="(..., ..., ...)")
        self.hex_var = tk.StringVar(value="#...")
        for line, (name, var, copy) in enumerate((
                ("座標 (X, Y)", self.coord_var, self.copy_coords),
                ("顏色 (R, G, B)", self.rgb_var, self.copy_rgb),
                ("顏色代碼", self.hex_var, self.copy_hex))):
            ttk.Label(info, text=name, style="Note.TLabel").grid(row=line, column=0, sticky="w", padx=(0, px(root, 14)))
            ttk.Label(info, textvariable=var, style="Heading.TLabel").grid(row=line, column=1, sticky="w")
            ttk.Button(info, text="複製", command=copy).grid(row=line, column=3, pady=px(root, 2))
        self.color_preview = tk.Label(info, background=theme.SURFACE, width=7, highlightthickness=1,
                                      highlightbackground=theme.LINE)
        self.color_preview.grid(row=1, column=2, rowspan=2, sticky="ns", padx=px(root, 14), pady=px(root, 3))

        # 先放下面這一列，視窗縮小時才不會被紀錄擠掉
        bottom = ttk.Frame(self.main_frame)
        bottom.pack(side=tk.BOTTOM, fill=tk.X, pady=(px(root, 10), 0))
        self._default_status = ""
        self.status_var = tk.StringVar(value=self._default_status)
        ttk.Label(bottom, textvariable=self.status_var, style="Note.TLabel").pack(side=tk.LEFT)
        ttk.Button(bottom, text="清除紀錄", command=self.clear_log).pack(side=tk.RIGHT)

        section(self.main_frame, "紀錄")
        self.log_text = ui_widgets.scrolled_text(self.main_frame, height=6, font=("Consolas", 10), wrap=tk.WORD,
                                                 state="disabled")
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 滑鼠靜止時不重複截圖
        self._last_pos = (-1, -1)
        self._last_color = (0, 0, 0)

        self.setup_hotkey()
        self.update_info()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def update_info(self) -> None:
        """持續更新座標與顏色資訊（節流：滑鼠靜止時跳過截圖）。"""
        if not self.root.winfo_exists():
            return
        try:
            x, y = pyautogui.position()
            self.coord_var.set(f"({x}, {y})")

            if (x, y) != self._last_pos:
                try:
                    # all_screens=True：才能讀到副螢幕(座標可能為負)的像素，
                    # 否則 ImageGrab 只截主螢幕，副螢幕一律回 (0,0,0)。
                    img = ImageGrab.grab(bbox=(x, y, x + 1, y + 1), all_screens=True)
                    r, g, b = img.getpixel((0, 0))[:3]
                except Exception:
                    # [SP-06 2026-07-12] 取色失敗:不更新 _last_pos(讓 50ms 後同位置自動重試)、
                    # 不沿用舊色顯示錯 RGB(下游餵 F11 比色)。只顯示失敗狀態。
                    self.rgb_var.set("(讀取失敗)")
                else:
                    self._last_color = (r, g, b)
                    self._last_pos = (x, y)
                    hex_color = f"#{r:02x}{g:02x}{b:02x}"
                    self.rgb_var.set(f"({r}, {g}, {b})")
                    self.hex_var.set(hex_color)
                    self.color_preview.config(background=hex_color)
        except tk.TclError:
            return
        except Exception as e:
            self.coord_var.set("讀取錯誤")
            self.rgb_var.set(f"(錯誤: {e})")

        self.root.after(50, self.update_info)

    def setup_hotkey(self) -> None:
        try:
            keyboard.add_hotkey(self.HOTKEY, self._on_hotkey_safe)
        except Exception:
            # 留在畫面上，不會被「已複製」之類的短訊息蓋掉
            self._default_status = f"{self.HOTKEY} 沒有啟用，可能需要用系統管理員身分執行。"
            self.status_var.set(self._default_status)

    def _on_hotkey_safe(self) -> None:
        # [SP-05 2026-07-12] keyboard hook 於自身緒回呼;關窗瞬間對已毀 root 呼 after 會拋 TclError
        # → 包起來,避免 hook 緒例外。
        try:
            if self.root.winfo_exists():
                self.root.after(0, self.record_current_data)
        except (tk.TclError, RuntimeError):
            pass

    def record_current_data(self) -> None:
        if not self.root.winfo_exists():
            return
        timestamp = datetime.now().strftime("%H:%M:%S")
        coords = self.coord_var.get()
        rgb = self.rgb_var.get()
        log_entry = f"{timestamp} - 座標: {coords}, 顏色: {rgb}\n"

        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

        self.update_status("已記下")

    def clear_log(self) -> None:
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state="disabled")
        self.update_status("已清除")

    def update_status(self, message: str) -> None:
        if self._status_after_id is not None:
            try:
                self.root.after_cancel(self._status_after_id)
            except tk.TclError:
                pass
            self._status_after_id = None
        self.status_var.set(message)
        self._status_after_id = self.root.after(2000, self._reset_status)

    def _reset_status(self) -> None:
        self._status_after_id = None
        if self.root.winfo_exists():
            self.status_var.set(self._default_status)

    def copy_to_clipboard(self, text: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.update_status(f"已複製 {text}")

    def copy_coords(self) -> None:
        self.copy_to_clipboard(self.coord_var.get())

    def copy_rgb(self) -> None:
        self.copy_to_clipboard(self.rgb_var.get())

    def copy_hex(self) -> None:
        self.copy_to_clipboard(self.hex_var.get())

    def on_close(self) -> None:
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        self.root.destroy()


def main() -> None:
    # 啟動時開背景執行緒檢查更新（不阻塞 UI）
    threading.Thread(target=_check_update_in_background,
                     name="CoordUpdateChecker", daemon=True).start()
    try:
        root = tk.Tk()
        # ★[2026-08-10 穩定性] 這支原本【什麼都沒裝】:pythonw 下
        #   Tk 回呼例外印到不存在的 stderr = 完全無聲。走共用 API。
        from cmuh_common.tk_exception import (  # noqa: PLC0415
            install_tk_exception_handler)
        install_tk_exception_handler(root, program="點座標偵測")
        try:
            from cmuh_common.window_icon import apply_tk_window_icon
            apply_tk_window_icon(root)
        except Exception:
            logging.debug("套用視窗圖示失敗", exc_info=True)
        CoordinateDetectorApp(root)
        root.mainloop()
    except Exception as e:
        logging.exception("座標偵測程式啟動失敗")
        try:
            messagebox.showerror("程式啟動失敗", f"發生未預期的錯誤: {e}")
        except Exception:
            print("程式啟動失敗:", e, file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
