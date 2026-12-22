# -*- coding: utf-8 -*-
"""設定頁：三線（VS）平日優先順序。[2026-12-22 使用者]

週一～週五每天可選第一、第二優先，也可以不指定。按「儲存」才寫入；
還沒儲存的選擇不會被重新整理洗掉。"""
import tkinter as tk
from tkinter import messagebox, ttk

from ..vs_preferences import PREFERRED, WEEKDAYS, read_priority
from .common import guard_write

NONE_LABEL = "（不指定）"


class VsWeekdaySettings(ttk.LabelFrame):
    def __init__(self, master, service, cfg, on_changed=None):
        super().__init__(master, text="三線平日優先順序", padding=8)
        self.service = service
        self.on_changed = on_changed
        self._codes: dict = {}                 # 顯示文字 → 代號
        self._names: dict = {}                 # 代號 → 姓名（目前名單）
        self._loaded: dict = {}
        self.boxes: dict = {}                  # (星期, 第幾順位) → Combobox
        self._invalid = False                  # 盤上的設定值壞掉，等使用者按儲存修復
        self._status = tk.StringVar(self)
        ttk.Label(self, style="Note.TLabel", justify="left", text=(
            "自動排班時，那一天盡量由選定的醫師值班：先排第一優先，輪不到再排第二優先。\n"
            "請假、指定、週末平均、點數平衡、班數平均與避免連值仍然優先，"
            "所以不保證每次都排到；國定假日不套用。")).grid(
                row=0, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 4))
        for col, text in enumerate(("星期", "第一優先", "第二優先")):
            ttk.Label(self, text=text).grid(row=1, column=col, sticky="w", padx=6)
        for wd in WEEKDAYS:
            ttk.Label(self, text=f"星期{'一二三四五'[wd]}").grid(
                row=wd + 2, column=0, sticky="w", padx=6, pady=2)
            for rank in (0, 1):
                box = ttk.Combobox(self, width=18, state="readonly")
                box.grid(row=wd + 2, column=rank + 1, sticky="w", padx=6, pady=2)
                box.bind("<<ComboboxSelected>>", self._edited)
                # 頁面捲動時滑過選單，不可以順手改掉選擇
                box.bind("<MouseWheel>", lambda _e: "break")
                self.boxes[wd, rank] = box
        bar = ttk.Frame(self)
        bar.grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.save_button = ttk.Button(bar, text="儲存", command=self.save)
        self.save_button.pack(side="left", padx=4)
        ttk.Button(bar, text="恢復預設值", command=self.defaults).pack(side="left", padx=4)
        ttk.Button(bar, text="重新載入", command=self.reload_from_disk).pack(
            side="left", padx=4)
        ttk.Label(self, textvariable=self._status).grid(
            row=8, column=0, columnspan=3, sticky="w", padx=6)
        self.reload(cfg, force=True)

    def _label(self, code: str) -> str:
        if not code:
            return NONE_LABEL
        if code not in self._names:
            return f"{code}（不在名單）"
        name = self._names[code]
        return f"{code} {name}" if name and name != code else code

    def _picked(self) -> dict:
        """畫面上的選擇，原樣（含空白與重複）。"""
        return {wd: tuple(self._codes.get(self.boxes[wd, r].get(), "") for r in (0, 1))
                for wd in WEEKDAYS}

    def values(self) -> dict:
        """要儲存的順序：空白拿掉，只選第二優先就當成第一優先。"""
        return {wd: tuple(c for c in pair if c) for wd, pair in self._picked().items()}

    def dirty(self) -> bool:
        return self.values() != self._loaded

    def _edited(self, *_):
        self._status.set("未儲存" if self.dirty() else "")

    def _show(self, order: dict) -> None:
        extra = [c for codes in (*order.values(), *self._loaded.values())
                 for c in codes if c and c not in self._names]
        choices = ["", *self._names, *dict.fromkeys(extra)]
        self._codes = {self._label(c): c for c in choices}
        for (wd, rank), box in self.boxes.items():
            codes = order.get(wd, ())
            box["values"] = list(self._codes)
            box.set(self._label(codes[rank] if rank < len(codes) else ""))

    def reload(self, cfg, *, force=False) -> None:
        """名單或設定變了 → 更新選項；使用者還沒儲存的選擇保留。"""
        keep = self._picked() if not force and self.dirty() else None
        self._names = {str(m.get("id")): str(m.get("name") or "")
                       for m in (cfg.get("vs_members") or [])
                       if str(m.get("id") or "").strip()}
        if keep is not None:
            self._show(keep)
            return
        self._loaded, error = read_priority(cfg)
        self._invalid = bool(error)
        self._show(self._loaded)
        self._status.set(f"已存的設定無效，目前使用預設值：{error}。請確認後按儲存。"
                         if error else "")

    def defaults(self) -> None:
        self._show({wd: PREFERRED.get(wd, ()) for wd in WEEKDAYS})
        self._edited()

    def reload_from_disk(self) -> None:
        if self.dirty() and not messagebox.askyesno(
                "重新載入", "放棄尚未儲存的三線平日優先順序？", parent=self):
            return

        def read():
            cfg, _ = self.service.storage.canonical_snapshot("config.json")
            self.reload(cfg, force=True)
        guard_write(read, title="三線平日優先順序", parent=self)

    def save(self) -> None:
        values = self.values()
        twice = [wd for wd, codes in values.items() if len(set(codes)) < len(codes)]
        if twice:
            messagebox.showwarning(
                "三線平日優先順序未儲存",
                "、".join(f"星期{'一二三四五'[wd]}" for wd in twice)
                + " 的第一、第二優先是同一位醫師，請改選另一位或不指定。", parent=self)
            return
        if not self.dirty() and not self._invalid:
            self._show(values)
            return
        saved: dict = {}
        if not guard_write(
                lambda: saved.update(self.service.set_vs_weekday_priority(
                    values, baseline=self._loaded)),
                title="三線平日優先順序", parent=self):
            self._status.set("儲存失敗；選擇保留")
            return
        self._loaded, self._invalid = saved, False
        self._show(saved)
        self._status.set("已儲存，下次自動排班起生效")
        if self.on_changed:
            self.on_changed()
