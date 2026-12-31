"""診斷碼快查。由主程式「小工具」開啟，自己一個視窗、自己一個程式；關掉視窗就結束。

已經開著時再開一次，會把原來的視窗叫到前面。
"""
from __future__ import annotations

import logging
import sys
import time
import tkinter as tk
from tkinter import messagebox

MUTEX = "Local\\CMUH_Skin_DiagnosisCodes_SingleInstance_v1"


def copy_text(text: str) -> bool:
    """放進 Windows 剪貼簿；關掉這個程式後仍然貼得出來。別的程式正在用時稍等再試。"""
    import win32clipboard
    for _ in range(10):
        try:
            win32clipboard.OpenClipboard()
        except win32clipboard.error:
            time.sleep(0.02)
            continue
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
            return True
        except win32clipboard.error:
            logging.warning("[診斷碼] 寫入剪貼簿失敗", exc_info=True)
            return False
        finally:
            win32clipboard.CloseClipboard()
    return False


def show_running_window(title: str) -> bool:
    """把已經開著的視窗叫到前面。"""
    import win32con
    import win32gui
    handle = win32gui.FindWindow("TkTopLevel", title)
    if not handle:
        return False
    try:
        if win32gui.IsIconic(handle):
            win32gui.ShowWindow(handle, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(handle)
    except win32gui.error:
        logging.info("[診斷碼] 視窗叫不到前面", exc_info=True)
    return True


def _older_specialties() -> object:
    """縮寫科別以前在主程式的設定頁選，存在主程式的設定檔。"""
    from cmuh_common.atomic_io import safe_load_json
    from cmuh_common.paths import get_conf_path
    saved = safe_load_json(get_conf_path("threshold_settings.json"), {}, backup_on_corrupt=False)
    return saved.get("diagnosis_specialties") if isinstance(saved, dict) else None


def _department() -> str:
    """主程式現在設定的科別。"""
    from cmuh_common import doctor_lists
    return doctor_lists.load().department


def main() -> int:
    from cmuh_common.logging_setup import setup_logging
    from cmuh_common.paths import get_conf_path, get_log_path, get_settings_dir
    from cmuh_common.single_instance import INSTANCE_ALREADY_RUNNING, acquire_single_instance
    from cmuh_common.tk_exception import install_tk_exception_handler
    from cmuh_common.window_icon import apply_tk_window_icon
    from dxcodes import saved
    saved.hurry()                               # 這支程式一打開就是有人要查
    from dxcodes.usage import Usage
    from dxcodes.window import TITLE, DiagnosisWindow
    setup_logging(get_log_path("diagnosis_codes.log"))
    if acquire_single_instance(MUTEX, retry_sec=0) == INSTANCE_ALREADY_RUNNING:
        show_running_window(TITLE)
        return 0
    window = tk.Tk()
    install_tk_exception_handler(window, program=TITLE)
    try:
        apply_tk_window_icon(window)
    except (OSError, tk.TclError):
        logging.debug("套用視窗圖示失敗", exc_info=True)
    try:
        DiagnosisWindow(window, Usage(get_conf_path("diagnosis_codes.json"), older=_older_specialties(), place=_department()), copy_text,
                        lambda: saved.book(get_settings_dir()), lambda _book: saved.reader(get_settings_dir()))
    except Exception:
        logging.exception("[診斷碼] 開不起來")
        messagebox.showerror(TITLE, "診斷碼快查開不起來。請更新主程式後再試一次。")
        return 1
    window.state("zoomed")                  # 一打開就是最大化（使用者 2026-12-23）
    window.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
