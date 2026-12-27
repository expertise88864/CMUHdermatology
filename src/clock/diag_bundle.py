# -*- coding: utf-8 -*-
"""打卡程式「儲存安全診斷包」：只有遮蔽過帳號的 log 與錯誤摘要，沒有截圖和網頁內容。"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from cmuh_common.debug_privacy import build_safe_diag_bundle
from cmuh_common.runtime_diagnostics import DiagnosticStore, render_safe_events


def save_bundle(window: Any, store: DiagnosticStore, dumps: Path, log_file: Path, accounts: Sequence[Any]) -> None:
    dest = filedialog.asksaveasfilename(
        parent=window, title="儲存安全診斷包",
        defaultextension=".zip", filetypes=[("Zip", "*.zip")],
        initialfile=f"autoclock_diag_{datetime.now():%Y%m%d_%H%M%S}.zip")
    if not dest:
        return
    # Only enumerated codes/durations are written; the existing exporter
    # continues to sanitize logs and exclude screenshots/page source.
    diagnostics_written = False
    try:
        dumps.mkdir(parents=True, exist_ok=True)
        (dumps / "runtime_diagnostics.txt").write_text(
            render_safe_events(store.read()), encoding="utf-8")
        diagnostics_written = True
    except OSError:
        logging.debug("寫入安全執行診斷摘要失敗", exc_info=True)
    secrets = [str(a.get("username", "")) for a in accounts
               if isinstance(a, dict)]
    added, note = build_safe_diag_bundle(
        dest, log_files=[str(log_file)],
        meta_dir=str(dumps), secrets=secrets,
        exclude_meta_names=("runtime_diagnostics.txt",)
        if not diagnostics_written else ())
    if not added:
        messagebox.showwarning("安全診斷包", note)
        return
    messagebox.showinfo(
        "安全診斷包",
        f"{note}\n\n已存到：\n{dest}\n\n"
        "內容只有 log 與錯誤摘要（帳號已遮蔽）；截圖與整頁原始碼刻意不放。")
