# -*- coding: utf-8 -*-
"""PGY / Clerk 日排班分頁（DayScheduleTab）。

PGY 與 Clerk 共用同一份 day_slots（同時段一起填），故兩個分頁看的是同一張表；
差別只在側邊管理面板（PGY＝當月人員；Clerk＝梯次於設定頁管理）與請假 scope。

日排班使用釘版 OR-Tools，首次自動排班才在 Tk 主執行緒修復依賴；
求解在背景進行，預覽警告後才落地。
"""
from __future__ import annotations

import importlib.metadata
import importlib.util
import copy
import logging
import os
import re
import sys
import threading
import time
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk

from cmuh_common.deps_runtime import ensure_dependencies
from cmuh_common.roster import ORTOOLS_PINNED_VERSION
from cmuh_common.roster.day_explanation import format_day_explanation
from cmuh_common.roster.day_diagnostics import format_day_feasibility
from cmuh_common.roster.model import ClerkBatch, batches_covering, month_dates
from cmuh_common.roster.solve_control import DaySolveControl, DaySolveStopped
from cmuh_common.roster.training_params import TrainingParamsError
from cmuh_common.roster.solve_day import (
    BIOPSY, PHOTO, REST, TREATMENT, arbitration_order,
    day_owner_batch,
)
from cmuh_common.roster.ui.common import (
    CARD_BORDER, CARD_CANVAS_BG, CARD_HDR_HOLIDAY, CARD_HDR_NORMAL,
    CARD_HDR_WEEKEND, CARD_SEP, CARD_TODAY_BORDER, OVR_FONT, OVR_STYLE,
    WEEKDAY_HEADERS, MonthSelector, StatusBar, archive_finalize_pdf_async,
    bind_canvas_mousewheel, bind_hover_highlight, calendar_matrix, card_body_bg,
    guard_write,
)
from cmuh_common.roster.held import HELD_LOCAL, HELD_PEOPLE
from cmuh_common.roster.service import HeldSpec
from cmuh_common.roster.ui.duty import LeaveEditor
from cmuh_common.roster.ui.doctor_follow import DoctorFollowStats

_WD = "一二三四五六日"
_TITLE = "PGY / Clerk / 外訓 / 家醫科 排班"
_ORTOOLS_DEP = [(f"ortools=={ORTOOLS_PINNED_VERSION}", "ortools")]
# [2026-07-24 UI] 閒置時狀態列＝操作提示（月曆格點擊選單原本無處可發現）。
_IDLE_HINT = ("就緒｜月曆格：點擊＝編輯/鎖定選單；滾輪捲動（Shift+滾輪＝水平）"
              "｜列表檢視：雙擊列＝編輯、選取後可按「鎖定/解鎖選取」")


class _DaySolverRestartRequired(RuntimeError):
    """A stale in-memory solver cannot be repaired safely without restart."""


def _verify_day_solver_dependency() -> None:
    """Fail quickly if the installed solver package is absent or not pinned."""
    try:
        if importlib.util.find_spec("ortools") is None:
            raise importlib.metadata.PackageNotFoundError("ortools")
        version = importlib.metadata.version("ortools")
    except importlib.metadata.PackageNotFoundError as exc:
        raise RuntimeError("排班引擎未安裝") from exc
    if version != ORTOOLS_PINNED_VERSION:
        raise RuntimeError(
            f"排班引擎版本不符（目前 {version or '未知'}，需要 "
            f"{ORTOOLS_PINNED_VERSION}）")
    loaded = sys.modules.get("ortools")
    loaded_version = getattr(loaded, "__version__", None) if loaded is not None else None
    if loaded is not None and loaded_version != ORTOOLS_PINNED_VERSION:
        raise _DaySolverRestartRequired(
            "排班引擎已在本次執行中載入舊版本，請重新啟動排班程式")


def _split_codes(text: str) -> list:
    """代號輸入切割：支援頓號、逗號（全半形）、空白等分隔（與畫面顯示的 `、` 一致）。"""
    return [c.strip() for c in re.split(r"[、,，\s]+", text or "") if c.strip()]


_SPECIAL_SLOTS = frozenset((PHOTO, TREATMENT, BIOPSY, REST))


def _rooms_summary(slots: dict) -> str:
    """把房號格彙整成 '101:AB 102:C'（照光/治療室/切片室/放假為特殊格，不算房）。
    房號可為任意字串（如 A101/診1）→ 用「排除特殊格」判定，不假設純數字。"""
    parts = []
    for k in sorted(slots):
        if k in _SPECIAL_SLOTS:
            continue
        parts.append(f"{k}:{''.join(slots[k])}")
    return "  ".join(parts)


def _overview_cell_rows(sessions: dict) -> list:
    """[2026-07-23] 月曆總覽單日格的結構化列（純函式，供 UI 上色排版）。

    sessions={session:{slot:[代號]}} → [(session, kind, label, people)]；
    kind ∈ photo/tx/biopsy/room/rest（照/治/切固定順序在前，跟診房升冪，休最後）。
    空時段不輸出。"""
    out = []
    for session in ("上午", "下午"):
        slots = sessions.get(session) or {}
        for key, kind, lab in ((PHOTO, "photo", "照光"),
                               (TREATMENT, "tx", "治療"),
                               (BIOPSY, "biopsy", "切片")):
            if slots.get(key):
                out.append((session, kind, lab, "、".join(slots[key])))
        for k in sorted(slots):
            if k not in _SPECIAL_SLOTS and slots[k]:
                out.append((session, "room", k, "、".join(slots[k])))
        if slots.get(REST):
            out.append((session, "rest", "休", "、".join(slots[REST])))
    return out


# 總覽色籤配色/字型改由 ui.common 共用（R/VS 月曆卡片同套視覺；別名保留舊名稱）
_OVR_STYLE = OVR_STYLE
_OVR_FONT = OVR_FONT


class DayScheduleTab(ttk.Frame):
    """[2026-07-23 使用者整合] PGY + 見習 Clerk 合併為單一分頁（本來就是同一份
    day_slots）：月曆總覽為預設檢視、右側同時放 PGY / Clerk 兩個週期統計面板。"""

    def __init__(self, master, service, app):
        super().__init__(master)
        self.service = service
        self.app = app
        self._finalized = False
        self._day_solving = False
        self._day_control = None
        self._day_poll_id = None

        self._build_toolbar()
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self._schedule_body = body
        self._doctor_stats = None
        self._build_grid(body)
        self._build_side(body)
        self._status = StatusBar(self)
        self._status.pack(fill="x", side="bottom")
        self.refresh()
        self._status.set(_IDLE_HINT)     # [2026-07-24] 閒置時顯示操作提示

    # ── 版面 ─────────────────────────────────────────────────────────────
    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self, padding=(6, 4))
        bar.pack(fill="x")
        self._selector = MonthSelector(bar, self.app.ym, self._on_month_change)
        self._selector.pack(side="left")
        self._auto_btn = ttk.Button(bar, text="自動排班", command=self._on_auto)
        self._auto_btn.pack(side="left", padx=(12, 4))
        self._cancel_btn = ttk.Button(bar, text="取消排班", command=self._cancel_day_solve,
                                      state="disabled")
        self._cancel_btn.pack(side="left", padx=4)
        # [2026-11-10 使用者] 人員固定的兩個按鈕(見 ui/held_dialog.py)
        self._people_btn = ttk.Button(bar, text="只排未鎖定人員…",
                                      command=self._on_held_people)
        self._people_btn.pack(side="left", padx=4)
        self._local_btn = ttk.Button(bar, text="局部重排（請假）…",
                                     command=self._on_held_local)
        self._local_btn.pack(side="left", padx=4)
        self._lock_btn = ttk.Button(bar, text="鎖定/解鎖選取",
                                    command=self._on_toggle_lock)
        self._lock_btn.pack(side="left", padx=4)
        self._clear_btn = ttk.Button(bar, text="清除未鎖定", command=self._on_clear)
        self._clear_btn.pack(side="left", padx=4)
        # [2026-11-13 使用者] 排錯之後回到先前排好的版本(見 undo.py)
        self._undo_btn = ttk.Button(bar, text="復原排班…", command=self._on_undo)
        self._undo_btn.pack(side="left", padx=4)
        ttk.Button(bar, text="報告/警告", command=self._on_report
                   ).pack(side="left", padx=4)
        # [2026-07-23 使用者] 月曆總覽改為分頁內建預設檢視;此鈕切換 列表↔月曆
        self._view_btn = ttk.Button(bar, text="切換列表檢視",
                                    command=self._on_toggle_view)
        self._view_btn.pack(side="left", padx=4)
        ttk.Button(bar, text="匯出", command=self._on_export).pack(side="left", padx=4)
        self._final_var = tk.BooleanVar(value=False)
        self._final_chk = ttk.Checkbutton(
            bar, text="定案", variable=self._final_var, command=self._on_finalize)
        self._final_chk.pack(side="left", padx=8)
        # 第二列：名單/請假/停診等編輯（PGY 與 Clerk 並列）
        bar2 = ttk.Frame(self, padding=(6, 0))
        bar2.pack(fill="x")
        self._edit_btns = []                             # 定案時一併停用的編輯鈕
        for text, cmd in (
                ("本月門診停診…", self._on_clinic_closure),
                ("當月PGY人員…", self._edit_pgy_roster),
                ("PGY apply本科…", self._edit_apply_pref),
                ("PGY時段工作…", self._edit_solo_tasks),
                ("PGY照光調整…", self._edit_photo_offsets),
                ("PGY請假…", lambda: self._on_leave("pgy")),
                ("Clerk請假…", lambda: self._on_leave("clerk"))):
            b = ttk.Button(bar2, text=text, command=cmd)
            b.pack(side="left", padx=4)
            self._edit_btns.append(b)
        ttk.Label(bar2, text="（Clerk 梯次/切片室開放於「設定」分頁管理）",
                  foreground="gray").pack(side="left", padx=8)

        bar3 = ttk.Frame(self, padding=(6, 3))
        bar3.pack(fill="x")
        for text, cmd in (("當月外訓人員…", self._edit_external_roster),
                          ("外訓請假…", lambda: self._on_leave("external")),
                          ("當月家醫科人員…", self._edit_family_roster),
                          ("家醫科請假…", lambda: self._on_leave("family")),
                          ("家醫科可跟診時段…", self._edit_family_follow),
                          ("指定多跟醫師…", self._edit_doctor_prefs)):
            b = ttk.Button(bar3, text=text, command=cmd)
            b.pack(side="left", padx=4)
            self._edit_btns.append(b)
        ttk.Label(bar3, text="跟診優先：Clerk ＞ 家醫科 ＞ 外訓 ＞ PGY",
                  foreground="gray").pack(side="left", padx=8)

        bar4 = ttk.Frame(self, padding=(6, 3))
        bar4.pack(fill="x")
        self._page_var = tk.StringVar(value="schedule")
        ttk.Style(self).configure(
            "DoctorStats.TButton", font=(_OVR_FONT, 11, "bold"), padding=(12, 6))
        self._doctor_tab = ttk.Button(
            bar4, text="個人跟診醫師與次數",
            style="DoctorStats.TButton", command=self._show_doctor_stats)
        self._doctor_tab.pack(side="left", padx=4)

    def _show_doctor_stats(self) -> None:
        if self._doctor_stats is None:
            self._doctor_stats = DoctorFollowStats(
                self, self.service, self.app, on_back=self._show_schedule,
                on_month_change=self._on_month_change)
        self._page_var.set("doctors")
        self._schedule_body.pack_forget()
        self._doctor_stats.pack(fill="both", expand=True, before=self._status)
        self._apply_finalized_state()
        self._doctor_stats.refresh()

    def _show_schedule(self) -> None:
        if self._doctor_stats is not None:
            self._doctor_stats.pack_forget()
        self._page_var.set("schedule")
        self._schedule_body.pack(fill="both", expand=True, before=self._status)
        self._apply_finalized_state()

    def _build_grid(self, parent) -> None:
        """中央區＝兩個可切換檢視：月曆總覽（預設；2026-07-23 使用者：比較少看列表）
        與列表（鎖定/雙擊編輯用，按「切換列表檢視」叫出）。"""
        wrap = ttk.Frame(parent)
        wrap.pack(side="left", fill="both", expand=True)
        # ── 列表檢視（預設隱藏）─────────────────────────────────────────
        self._list_wrap = ttk.Frame(wrap)
        cols = ("date", "session", "lock", "photo", "tx", "biopsy", "rooms", "rest")
        heads = {"date": "日期", "session": "時段", "lock": "鎖",
                 "photo": "照光", "tx": "治療室", "biopsy": "切片室",
                 "rooms": "跟診診間", "rest": "放假"}
        widths = {"date": 90, "session": 44, "lock": 32, "photo": 60, "tx": 60,
                  "biopsy": 60, "rooms": 200, "rest": 90}
        self._tree = ttk.Treeview(self._list_wrap, columns=cols,
                                  show="headings", height=22)
        for c in cols:
            self._tree.heading(c, text=heads[c])
            self._tree.column(c, width=widths[c],
                              anchor="w" if c == "rooms" else "center")
        vsb = ttk.Scrollbar(self._list_wrap, orient="vertical",
                            command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self._tree.bind("<Double-1>", self._on_edit_row)
        # ── 月曆總覽檢視（預設顯示；refresh 時重繪）───────────────────────
        self._cal_wrap = ttk.Frame(wrap)
        self._cal_canvas = tk.Canvas(self._cal_wrap, highlightthickness=0,
                                     bg=CARD_CANVAS_BG)
        cvsb = ttk.Scrollbar(self._cal_wrap, orient="vertical",
                             command=self._cal_canvas.yview)
        chsb = ttk.Scrollbar(self._cal_wrap, orient="horizontal",
                             command=self._cal_canvas.xview)
        chsb.pack(side="bottom", fill="x")
        self._cal_body = tk.Frame(self._cal_canvas, bg=CARD_CANVAS_BG)
        self._cal_body.bind(
            "<Configure>",
            lambda e: self._cal_canvas.configure(
                scrollregion=self._cal_canvas.bbox("all")))
        self._cal_canvas.create_window((0, 0), window=self._cal_body,
                                       anchor="nw")
        self._cal_canvas.configure(yscrollcommand=cvsb.set,
                                   xscrollcommand=chsb.set)
        self._cal_canvas.pack(side="left", fill="both", expand=True)
        cvsb.pack(side="right", fill="y")
        # [2026-07-24 UI 互動] 月曆吃滾輪（指標在月曆區域內才動作,不污染其他元件）
        bind_canvas_mousewheel(self._cal_canvas, self._cal_wrap)
        self._view_mode = "cal"
        self._cal_wrap.pack(fill="both", expand=True)

    def _show_view(self, mode: str) -> None:
        """切換中央檢視：'cal'=月曆總覽（預設）、'list'=列表（鎖定/編輯用）。"""
        if mode == self._view_mode:
            return
        if mode == "cal":
            self._list_wrap.pack_forget()
            self._cal_wrap.pack(fill="both", expand=True)
            self._view_btn.config(text="切換列表檢視")
        else:
            self._cal_wrap.pack_forget()
            self._list_wrap.pack(fill="both", expand=True)
            self._view_btn.config(text="切換月曆檢視")
        self._view_mode = mode

    def _on_toggle_view(self) -> None:
        self._show_schedule()
        self._show_view("list" if self._view_mode == "cal" else "cal")

    def _build_side(self, parent) -> None:
        side = ttk.Frame(parent, width=260)
        side.pack(side="right", fill="y")
        # [2026-07-23 整合] 右側同時放 PGY 與 Clerk 兩個週期統計面板。
        ttk.Label(side, text="PGY 週期統計（本月）",
                  font=(_OVR_FONT, 10, "bold")).pack(anchor="w", padx=6,
                                                     pady=(6, 0))
        self._stats_pgy = ttk.Treeview(side, columns=("c", "p", "w", "t", "f",
                                                      "necessary", "total", "off",
                                                      "gap", "doctor", "r"),
                                       show="headings", height=5)
        for c, t, w in (("c", "代號", 52), ("p", "照光", 40), ("w", "週三午", 50),
                        ("t", "治療", 40), ("f", "跟診", 40),
                        ("necessary", "必要", 40), ("total", "總量", 40),
                        ("off", "減量", 40), ("gap", "差異", 45),
                        ("doctor", "醫師數", 50),
                        ("r", "放假", 40)):
            self._stats_pgy.heading(c, text=t)
            self._stats_pgy.column(c, width=w, anchor="center")
        self._stats_pgy.pack(fill="x", padx=6)
        ttk.Label(side, text="總量＝照光＋治療＋跟診；週三午已包含在照光。"
                  "先平衡照光與治療，再由跟診調整總量。",
                  foreground="gray", wraplength=250,
                  justify="left").pack(anchor="w", padx=6, pady=(2, 0))
        ttk.Label(side, text="Clerk 週期統計（整梯兩週）",
                  font=(_OVR_FONT, 10, "bold")).pack(anchor="w", padx=6,
                                                     pady=(8, 0))
        self._stats_clerk = ttk.Treeview(side, columns=("c", "available", "band",
                                                        "b", "f", "weekly", "doctor", "r"),
                                         show="headings", height=5)
        for c, t, w in (("c", "代號", 70), ("available", "可參與", 52),
                        ("band", "低/目/高", 73), ("b", "切片", 46),
                        ("f", "跟診", 46), ("weekly", "每週", 65),
                        ("doctor", "醫師數", 50),
                        ("r", "放假", 46)):
            self._stats_clerk.heading(c, text=t)
            self._stats_clerk.column(c, width=w, anchor="center")
        self._stats_clerk.tag_configure("hdr", background="#E8E8E8")
        self._stats_clerk.tag_configure("miss", background="#FFD2D2")
        self._stats_clerk.pack(fill="x", padx=6)
        ttk.Button(side, text="排班前／後需求與席位診斷",
                   command=self._on_explanation).pack(anchor="w", padx=6, pady=(4, 0))
        # ★[RS-28 2026-08-25] 這段字原本寫「至少跟過一次切片室」★ —— 那是
        #   RS-24(2026-08-24 使用者定案「配額平均」)之前的規則。現在的要求是
        #   同梯次數一致(配額用完就留空),不是「有排到就好」。
        ttk.Label(side, text="每梯（跨月合併計）切片次數應一致；"
                            "紅底＝未排到或少於同梯其他人",
                  foreground="gray", wraplength=250,
                  justify="left").pack(anchor="w", padx=6, pady=(2, 0))
        ttk.Label(side, text="警告", font=(_OVR_FONT, 10, "bold")
                  ).pack(anchor="w", padx=6, pady=(6, 0))
        self._warns = tk.Listbox(side, width=32, height=10)
        self._warns.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    # ── 資料 → 畫面 ──────────────────────────────────────────────────────
    def refresh(self) -> None:
        if self._page_var.get() == "doctors" and self._doctor_stats is not None:
            # Invalidate visible statistics even if the subsequent calendar read fails.
            self._doctor_stats.refresh()
        ym = self.app.ym
        month = self.service.storage.load_month(ym)
        self._finalized = bool(month.get("finalized"))
        self._final_var.set(self._finalized)
        day_slots = month.get("day_slots") or {}
        day_locks = month.get("day_locks") or {}
        try:
            grid = self.service.build_day_input(ym).grid
        except TrainingParamsError as exc:
            warning = f"教學排班參數無效，請到設定頁修正後儲存：{exc}"
            for table in (self._tree, self._stats_pgy, self._stats_clerk):
                table.delete(*table.get_children())
            self._calendar_render_key = None
            for child in self._cal_body.winfo_children():
                child.destroy()
            ttk.Label(self._cal_body, text=warning, wraplength=480).pack(padx=12, pady=12)
            self._refresh_warnings([warning])
            self._apply_finalized_state()
            return

        self._tree.delete(*self._tree.get_children())
        for d in sorted(grid):
            for session in ("上午", "下午"):
                slots = ((day_slots.get(d.isoformat()) or {}).get(session)) or {}
                rooms_open = (grid.get(d) or {}).get(session) or []
                rooms_disp = _rooms_summary(slots) or (
                    "（" + "、".join(rooms_open) + "）" if rooms_open else "—")
                locked = (day_locks.get(d.isoformat()) or {}).get(session)
                self._tree.insert("", "end", iid=f"{d.isoformat()}|{session}",
                                  values=(
                    f"{d.month}/{d.day}({_WD[d.weekday()]})", session,
                    "🔒" if locked else "",
                    "".join(slots.get(PHOTO, [])),
                    "".join(slots.get(TREATMENT, [])),
                    "".join(slots.get(BIOPSY, [])),
                    rooms_disp, "".join(slots.get(REST, []))))
        self._apply_finalized_state()
        # [RS-07] 手動編輯/重繪後跑快速檢查，填警告面板（warn 不擋存，符合設計 §16.4）。
        try:
            self._refresh_warnings(self.service.quick_validate_day(ym))
        except Exception:
            logging.debug("[roster.ui] quick_validate_day 失敗", exc_info=True)
        try:
            self._refresh_stats()
        except Exception:
            logging.debug("[roster.ui] 週期統計刷新失敗", exc_info=True)
        try:
            self._render_calendar(day_slots)
        except Exception:
            logging.debug("[roster.ui] 月曆總覽重繪失敗", exc_info=True)

    def _refresh_stats(self) -> None:
        """[2026-07-23] 側欄週期次數統計（PGY+Clerk 皆刷；吃存檔 day_slots）。

        ★紅底的判準與警告面板同一份★(RS-28):原本寫死「切片次數 == 0」,
        那是 RS-24 之前的規則 —— 配額平均之下,「有排到但比同梯少」一樣是
        要修的事,而「這一梯之後還排得到」時又不該一直跳紅。判準統一由
        `service.validate_course_quota()` 給。
        """
        t, t2 = self._stats_pgy, self._stats_clerk
        try:
            data = self.service.day_current_course_stats(self.app.ym)
        except Exception:  # noqa: BLE001
            logging.exception("[roster.ui] 現況統計來源讀取失敗")
            for table in (t, t2):
                table.delete(*table.get_children())
                table.insert("", "end", values=("統計讀取失敗",))
            return
        try:
            _flagged = self.service.validate_course_quota(self.app.ym)[1]
        except Exception:
            logging.debug("[roster.ui] 切片配額判定失敗 → 這次不標紅",
                          exc_info=True)
            _flagged = set()
        t.delete(*t.get_children())
        explanation = data["explanation"]
        for r in explanation.pgy:
            t.insert("", "end", values=(
                r.code, r.photo, r.wednesday_photo, r.treatment, r.follow,
                r.necessary, r.total, r.manual_reduction,
                f"{float(r.difference):+.2f}", len(r.known_doctors), r.rest))
        t2.delete(*t2.get_children())
        labels = {b["id"]: f"梯 {b['start'][5:]}~{b['end'][5:]}"
                  for b in data["batches"]}
        last_group = None
        for r in explanation.training:
            group = (r.scope, r.course)
            if group != last_group:
                title = labels.get(r.course, f"{r.scope}（本月）")
                t2.insert("", "end", tags=("hdr",),
                          values=(title, "", "", "", "", "", "", ""))
                last_group = group
            weekly = "/".join(str(n) for _, n in r.weekly_follows) or "—"
            t2.insert("", "end",
                      tags=(("miss",) if r.complete and
                            ((r.course, r.code) in _flagged or
                             r.follow < r.minimum) else ()),
                      values=(r.code, r.available_half_days,
                              f"{r.minimum}/{r.target}/{r.maximum}",
                              r.biopsy, r.follow, weekly,
                              len(r.known_doctors), r.rest))

    def _on_explanation(self) -> None:
        try:
            analysis = self.service.day_current_course_stats(
                self.app.ym, today=date.today())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("統計失敗", str(exc), parent=self)
            return
        win = tk.Toplevel(self)
        win.title(f"需求與席位診斷 · {self.app.ym}")
        display = tk.Text(win, wrap="word", width=96, height=30)
        display.insert("1.0", format_day_explanation(analysis["explanation"])
                       + "\n\n" + format_day_feasibility(analysis["diagnostics"]))
        display.config(state="disabled")
        display.pack(fill="both", expand=True, padx=8, pady=8)
        ttk.Button(win, text="關閉", command=win.destroy).pack(pady=(0, 6))

    def _refresh_warnings(self, warnings) -> None:
        self._warns.delete(0, tk.END)
        for w in warnings:
            self._warns.insert(tk.END, f"⚠ {w}")
        if not warnings:
            self._warns.insert(tk.END, "（無警告）")

    # ── 名單 ─────────────────────────────────────────────────────────────
    def _roster_members(self, scope: str) -> list:
        """側邊/請假用的成員清單 [{id,name}]（scope="pgy"/"clerk"）。"""
        ym = self.app.ym
        if scope in ("pgy", "external", "family"):
            inp = self.service.build_day_input(ym)
            codes = getattr(inp, f"{scope}_roster")
            return [{"id": c, "name": ""} for c in codes]
        y, m = int(ym[:4]), int(ym[5:7])
        batches = [b for b in (ClerkBatch.from_dict(x)
                               for x in self.service.storage.load_clerk_batches())
                   if b is not None]
        codes = sorted({c for b in batches_covering(batches, y, m)
                        for c in b.members})
        return [{"id": c, "name": ""} for c in codes]

    def _clerk_leave_members(self) -> list:
        """[2026-11-13 使用者] Clerk 請假要指定【哪一梯的哪一位】。

        代號在梯次之間會重複(每梯都有 1~6 號),請假又是以「代號＋日期」記錄
        —— 所以每個選項都帶著該梯次在本月的上課日,視窗只讓點那些日子,
        「每週批次」也只套用在那個範圍。同一天只有一個梯次上課,因此記錄本身
        不會混到別梯。"""
        from cmuh_common.roster.solve_day import arbitration_order, day_owner_batch
        ym = self.app.ym
        y, m = int(ym[:4]), int(ym[5:7])
        # ★這一天歸哪一梯,用排班程式同一套仲裁★(PR #24 審查):梯次日期重疊時
        #   (設定打錯)重疊日歸設定順序較前的梯次 —— 只看 covers 的話,選後一梯
        #   也點得到那幾天,而請假記錄是「代號＋日期」,會落在前一梯的同代號上。
        order = arbitration_order(self.service.build_day_input(ym))
        batches = sorted(order, key=lambda b: (b.start_monday, str(b.id)))
        month = set(month_dates(y, m))
        out = []
        for b in batches_covering(batches, y, m):
            days = sorted(d for d in month if day_owner_batch(order, d) is b)
            if not days:
                continue
            end = b.start_monday + timedelta(days=13)
            span = (f"{b.start_monday.month}/{b.start_monday.day}–"
                    f"{end.month}/{end.day} 梯")
            for code in sorted({str(c) for c in b.members}):
                out.append({"id": code, "name": "", "label": f"{span} · {code}",
                            "days": frozenset(days)})
        return out

    # ── 互動 ─────────────────────────────────────────────────────────────
    def _on_month_change(self, ym) -> None:
        if ym != self.app.ym:
            self._cancel_day_solve("月份已切換")
        self.app.ym = ym
        self._selector.set_ym(ym)
        self.refresh()

    def on_shown(self) -> None:
        if self._day_solving and self._solve_ym != self.app.ym:
            self._cancel_day_solve("月份已切換")
        if self._selector.ym != self.app.ym:
            self._selector.set_ym(self.app.ym)
        self.refresh()

    def _on_held_people(self) -> None:
        """只排未鎖定人員:勾選要鎖定的人(存在該月份),儲存並排班才生效。"""
        if self._finalized or self._day_solving:
            return
        from .held_dialog import HeldPickDialog
        ym = self.app.ym
        try:
            cand = self.service.held_candidates(ym, today=date.today())
            saved = self.service.get_person_locks(ym)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("只排未鎖定人員", str(exc), parent=self)
            return
        if not cand["groups"]:
            messagebox.showinfo("只排未鎖定人員", "本月沒有排班人員", parent=self)
            return
        dlg = HeldPickDialog(
            self, title=f"只排未鎖定人員 · {ym}",
            hint=("勾選要鎖定的人：他們明天起的班完全不動，只重排沒有勾選的人。\n"
                  "勾選會存在本月；只有按「儲存並排班」才會套用（一般自動排班不受影響）。\n"
                  "排完會先跳預覽，列出變動與未滿足的條件，由你決定是否採用。"),
            groups=cand["groups"], selected=saved,
            actions=(("run", "儲存並排班"), ("save", "只儲存勾選")))
        self.wait_window(dlg)
        if dlg.result is None:
            return
        action, codes = dlg.result
        # ★排班要用【存檔後的合併結果】★(PR #22 審查):視窗開著的期間他機
        #   鎖定的人在合併後仍是鎖定的,用視窗裡的舊勾選排班會把他重排掉。
        merged: dict = {}
        if not guard_write(lambda: merged.setdefault("codes", self.service.set_person_locks(
                ym, codes, baseline=saved)), title="人員鎖定未儲存", parent=self):
            return
        codes = list(merged.get("codes") or [])
        if action != "run":
            self._status.set(f"已儲存鎖定人員：{'、'.join(codes) or '（無）'}")
            return
        if not codes:
            messagebox.showinfo("只排未鎖定人員", "沒有勾選任何人；請改用「自動排班」", parent=self)
            return
        self._on_auto(held=HeldSpec(HELD_PEOPLE, tuple(codes)))

    def _on_held_local(self) -> None:
        """局部重排(請假):只重排請假者請假的半天,其餘人不動。"""
        if self._finalized or self._day_solving:
            return
        from .held_dialog import HeldPickDialog
        ym = self.app.ym
        try:
            cand = self.service.held_candidates(ym, today=date.today())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("局部重排", str(exc), parent=self)
            return
        leavers = set(cand["on_leave"])
        groups = [(g, [c for c in codes if c in leavers]) for g, codes in cand["groups"]]
        groups = [(g, codes) for g, codes in groups if codes]
        if not groups:
            messagebox.showinfo(
                "局部重排", "明天起沒有人登記請假。\n請先用「請假」登記（Clerk、外訓、"
                "家醫科可請半天），再回來局部重排。", parent=self)
            return
        dlg = HeldPickDialog(
            self, title=f"局部重排（請假） · {ym}",
            hint=("勾選請假的人：只重排他們請假的那幾個半天（當天其他人可調動來補人力），"
                  "請假者少掉的跟診／切片只補進其他日子的空位，不會擠掉別人；"
                  "其餘所有人的班都不動。\n排完會先跳預覽，由你決定是否採用。"),
            groups=groups, actions=(("run", "局部重排"),))
        self.wait_window(dlg)
        if dlg.result is None or not dlg.result[1]:
            return
        self._on_auto(held=HeldSpec(HELD_LOCAL, tuple(dlg.result[1])))

    def _on_auto(self, held=None) -> None:
        if self._finalized or self._day_solving:
            return
        try:
            _verify_day_solver_dependency()
        except _DaySolverRestartRequired as stale:
            messagebox.showerror("排班引擎需要重啟", str(stale), parent=self)
            self._status.set("排班引擎已更新；請重新啟動排班程式")
            return
        except RuntimeError as missing:
            if not messagebox.askyesno(
                    "需要排班引擎",
                    f"{missing}。首次使用自動排班需要安裝釘版 OR-Tools。現在安裝？",
                    parent=self):
                return
            self._status.set("安裝排班引擎中；可在安裝視窗取消")
            try:
                # 安裝器會開 Tk 視窗；必須從 Tk 主執行緒呼叫。
                solver_was_loaded = "ortools" in sys.modules
                ensure_dependencies(_ORTOOLS_DEP, wait_for_lock=False)
                if solver_was_loaded:
                    raise RuntimeError("排班引擎已更新，請重新啟動排班程式")
                _verify_day_solver_dependency()
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                logging.exception("[roster.ui] 安裝或驗證排班引擎失敗")
                messagebox.showerror("排班引擎無法使用",
                                     str(exc) or "已取消或安裝失敗", parent=self)
                self._status.set("排班引擎未就緒；手動班表仍可使用")
                return
        if held is None:
            self._solve_day_async()
        else:
            self._solve_day_async(held)

    def _cancel_day_solve(self, reason: str = "已取消") -> None:
        if self._day_solving and self._day_control is not None:
            self._day_control.cancel(reason)
            self._cancel_btn.config(state="disabled")
            self._status.set(f"正在停止排班：{reason}")

    def _solve_day_async(self, held=None) -> None:
        ym = self.app.ym
        solve_today = date.today()
        control = DaySolveControl()
        self._solve_ym = ym
        self._day_control = control
        self._day_solving = True
        self._auto_btn.config(state="disabled")
        self._people_btn.config(state="disabled")
        self._local_btn.config(state="disabled")
        self._undo_btn.config(state="disabled")
        self._cancel_btn.config(state="normal")
        self._status.set("排班準備中；可按「取消排班」")
        result = {}

        def work():
            try:
                control.checkpoint("檢查排班引擎")
                _verify_day_solver_dependency()
                control.checkpoint("載入並求解排班")
                # 一般排班的呼叫方式不變;只有固定模式才帶 held。
                solved = self.service.run_day_solve(
                    ym, today=solve_today, control=control,
                    **({"held": held} if held is not None else {}))
                control.checkpoint("檢查結果是否仍是目前資料")
                result["current"] = (
                    solve_today == date.today()
                    and self.service.day_solution_is_current(
                        ym, solved, today=solve_today))
                result["res"] = solved
            except DaySolveStopped as e:
                result["stopped"] = str(e)
            except (Exception, SystemExit) as e:
                logging.exception("[roster.ui] 日排班失敗")
                result["error"] = str(e) or "排班引擎安裝已取消或失敗"

        worker = threading.Thread(target=work, name="roster-day-solve", daemon=True)
        worker.start()

        def poll():
            if not self.winfo_exists():
                return
            if time.monotonic() >= control.deadline and not control.cancelled:
                self._cancel_day_solve("排班超過時間上限")
            if worker.is_alive():
                if not control.cancelled:
                    self._status.set(f"排班中：{control.stage}；可按「取消排班」")
                self._day_poll_id = self.after(100, poll)
                return
            self._day_poll_id = None
            self._day_solving = False
            self._day_control = None
            self._auto_btn.config(state="disabled" if self._finalized else "normal")
            for _b in (self._people_btn, self._local_btn, self._undo_btn):
                _b.config(state="disabled" if self._finalized else "normal")
            self._cancel_btn.config(state="disabled")
            if control.cancelled or "stopped" in result:
                self._status.set(f"排班已停止：{control.reason or result.get('stopped', '')}")
                return
            if "error" in result:
                messagebox.showerror("排班失敗", result["error"], parent=self)
                self._status.set("排班失敗，請查看錯誤訊息")
                return
            if ym != self.app.ym or self._finalized or not result.get("current", False):
                self._status.set("排班資料已變動，請重新排班")
                return
            self._status.set("排班完成，請確認預覽")
            self._preview_and_accept(result["res"])

        self._day_poll_id = self.after(100, poll)

    def destroy(self) -> None:
        if self._day_control is not None:
            self._day_control.cancel("畫面已關閉")
        if self._day_poll_id is not None:
            self.after_cancel(self._day_poll_id)
            self._day_poll_id = None
        super().destroy()

    def _format_report(self, log, warnings, explanation, diagnostics=None) -> str:
        base = ("【警告】\n" + ("\n".join(f"  ⚠ {w}" for w in warnings) or "  （無）")
                + "\n\n【逐日過程】\n" + "\n".join(log))
        report = base + "\n\n" + format_day_explanation(explanation)
        if diagnostics is not None:
            report += "\n\n" + format_day_feasibility(diagnostics)
        return report

    def _preview_and_accept(self, res) -> None:
        # ★整個 res 都要帶進來(不是只帶 day_slots)★:套用時要用它問
        #   一句「這份結果還配得上現在的資料嗎」—— 預覽視窗可以開很久,
        #   期間他機的請假/梯次/停診/名單都可能已經同步進來(外審 P1-02)。
        day_slots, log, warnings = res.day_slots, res.log, res.warnings
        # 嚴格快照同時核對跨月來源、輸入指紋及鎖定格位；讀不到時不展示不完整統計。
        try:
            analysis = self.service.day_preview_analysis(
                self.app.ym, day_slots, expect=res, today=date.today())
            report = self._format_report(
                log, warnings, analysis["explanation"], analysis["diagnostics"])
            if "changes" in analysis:
                # [2026-11-10] 固定模式:先列「跟目前班表比改了什麼」,再列未滿足條件
                #   (警告),由使用者決定是否採用。
                changes = analysis["changes"]
                body = "\n".join(f"  {c}" for c in changes) or "  （無變動）"
                report = (f"【與目前班表相比的變動】共 {len(changes)} 項\n{body}\n\n"
                          + report.replace("【警告】", "【未滿足條件／衝突】", 1))
        except Exception as exc:  # noqa: BLE001
            logging.exception("[roster.ui] 無法重算排班預覽與統計")
            messagebox.showerror("預覽失敗", f"無法核對鎖定時段與統計：\n{exc}", parent=self)
            return
        win = tk.Toplevel(self)
        win.title(f"日排班預覽 · {_TITLE} · {self.app.ym}")
        win.transient(self)
        txt = tk.Text(win, wrap="none", width=70, height=28, font=("Consolas", 10))
        txt.insert("1.0", report)
        txt.config(state="disabled")
        txt.pack(fill="both", expand=True, padx=6, pady=6)
        bar = ttk.Frame(win)
        bar.pack(fill="x", pady=(0, 6))

        def apply():
            try:
                # 落地時一併存下當下報告，供「報告」鈕顯示（與畫面/存檔一致）
                # [RS-32] 套用當下的 today:跨日才按套用 → 指紋不符 → 重排。
                self.service.accept_day_solution(
                    self.app.ym, day_slots, report, expect=res,
                    today=date.today())
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("套用失敗", str(e), parent=win)
                return
            win.destroy()
            self.refresh()           # ← 這一步已經跑過 quick_validate_day
            # ★不可以用求解當下的警告蓋掉剛跑出來的檢查★(外審 RS-17 R1-2):
            #   `refresh()` 填的是【落地後】的 quick_validate_day 結果(例如
            #   鎖定時段裡同一個人被排了兩件事);拿求解時的 warnings 整份覆蓋
            #   等於把它擦掉,而畫面看起來一切正常,接著就能定案/匯出。
            #   兩邊都要留:求解警告在前(它解釋這次排班),檢查結果在後。
            try:
                fresh = self.service.quick_validate_day(self.app.ym)
            except Exception:
                logging.debug("[roster.ui] quick_validate_day 失敗",
                              exc_info=True)
                fresh = []
            merged = list(warnings) + [w for w in fresh if w not in warnings]
            self._refresh_warnings(merged)
            self._show_view("cal")   # [2026-07-23 使用者] 套用後直接顯示月曆總覽
        ttk.Button(bar, text="套用", command=apply).pack(side="right", padx=6)
        ttk.Button(bar, text="取消", command=win.destroy).pack(side="right")
        win.grab_set()

    def _set_lock_session(self, d: date, session: str, want: bool) -> None:
        """把某(日,時段)設成鎖定/解鎖。解鎖一律允許；只有「要新鎖定空時段」才擋
        （避免鎖住無內容的格後無法解）。列表選取與月曆格選單共用。

        ★`want` 由呼叫端依【畫面上顯示的】狀態算好★(外審排班 RS-8 第 2 輪
        P2):在這裡再讀一次磁碟取反,等於把同一個缺陷往上搬一層 —— 他機剛
        鎖起來時,使用者按下標著「鎖定」的動作照樣把它解開。
        """
        if self._finalized:
            return
        want = bool(want)
        if want:
            slots = ((self.service.storage.load_month(self.app.ym)
                      .get("day_slots") or {}).get(d.isoformat())
                     or {}).get(session)
            if not slots:
                messagebox.showinfo("鎖定", "此時段尚未排班，無法鎖定")
                return
        guard_write(
            lambda: self.service.set_day_lock(self.app.ym, d, session, want),
            title="鎖定" if want else "解鎖", parent=self)
        self.refresh()          # 失敗也重畫:讓畫面回到磁碟上的真實內容

    def _on_toggle_lock(self) -> None:
        if self._finalized:
            return
        sel = self._tree.selection()
        if not sel or "|" not in sel[0]:
            if self._view_mode == "cal":     # 月曆檢視：直接點格子也可鎖定
                messagebox.showinfo(
                    "鎖定", "月曆檢視可直接點日期格 → 選「鎖定上午/下午」；\n"
                            "或按「切換列表檢視」在列表中選取時段後再按本鈕")
            return
        iso, session = sel[0].split("|", 1)
        # ★意圖取自列表上顯示的那一格★(🔒 欄就是使用者看到的狀態)
        shown = bool(str(self._tree.set(sel[0], "lock") or "").strip())
        self._set_lock_session(date.fromisoformat(iso), session, not shown)

    def _on_clear(self) -> None:
        if self._finalized:
            return
        if not messagebox.askyesno("清除未鎖定", "清除本月所有「未鎖定」的日排班時段？"):
            return
        try:
            self.service.clear_unlocked_day(self.app.ym)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("清除失敗", str(e))
            return
        # ★不可以清空警告面板★(外審 RS-18 R1-2):`refresh()` 剛剛才用
        #   `quick_validate_day()` 填進【現況】的問題(例如 PGY/Clerk 身分
        #   衝突)—— 這裡無條件清掉,使用者會在衝突還在時看到一片空白。
        #   清除未鎖定本來就不會產生新的求解警告,讓 refresh 的結果留著即可。
        self.refresh()

    def _on_undo(self) -> None:
        if self._finalized or self._day_solving:
            return
        from .undo_dialog import UndoDialog
        try:
            dlg = UndoDialog(self, self.service, "day", self.app.ym, title=_TITLE)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("復原排班", str(exc), parent=self)
            return
        self.wait_window(dlg)
        if dlg.restored:
            self.refresh()
            self._status.set("已復原排班；復原前的班表已保留成還原點")

    def _on_leave(self, scope: str) -> None:
        if self._finalized:
            return
        members = (self._clerk_leave_members() if scope == "clerk"
                   else self._roster_members(scope))
        if not members:
            messagebox.showinfo("請假", "本月沒有可請假的人員（先設定 PGY 人員 / Clerk 梯次）")
            return
        from .session_leave import SessionLeaveEditor
        # [2026-11-10 使用者] Clerk 也可以請半天假
        editor = SessionLeaveEditor if scope in ("clerk", "external", "family") else LeaveEditor
        ed = editor(self, self.service, scope, self.app.ym, "leave",
                         members=members)
        self.wait_window(ed)
        self.refresh()

    def _on_clinic_closure(self) -> None:
        if self._finalized:
            return
        if not self.service.clinic_rooms_for_month(self.app.ym):
            messagebox.showinfo("本月停診", "門診週模板尚無診間（先於「設定」分頁建立）")
            return
        dlg = _ClinicClosureDialog(self, self.service, self.app.ym)
        self.wait_window(dlg)
        self.refresh()

    def _edit_family_roster(self) -> None:
        if self._finalized:
            return
        cur = self.service.build_day_input(self.app.ym).family_roster
        val = _prompt_codes(self, "當月家醫科人員（0–2 人；例：家醫1、家醫2；空白＝0 人）", "、".join(cur))
        if val is None:
            return
        guard_write(lambda: self.service.set_family_month_roster(
            self.app.ym, _split_codes(val), baseline=list(cur)),
            title="當月家醫科人員", parent=self)
        self.refresh()

    def _edit_family_follow(self) -> None:
        if self._finalized:
            return
        if not self.service.build_day_input(self.app.ym).family_roster:
            messagebox.showinfo("家醫科可跟診時段", "請先設定當月家醫科人員（最多 2 人）", parent=self)
            return
        dlg = _FamilyFollowDialog(self, self.service, self.app.ym)
        self.wait_window(dlg)
        self.refresh()

    def _edit_doctor_prefs(self) -> None:
        """[2026-11-26 使用者] 指定某人多跟某位醫師(下次自動排班生效)。"""
        if self._finalized:
            return
        from .doctor_prefs_dialog import DoctorPrefsDialog
        try:
            dlg = DoctorPrefsDialog(self, self.service, self.app.ym)
        except Exception as e:  # noqa: BLE001
            logging.exception("[roster.ui] 指定多跟醫師讀取失敗")
            messagebox.showerror("指定多跟醫師", f"讀取失敗：\n{e}", parent=self)
            return
        self.wait_window(dlg)
        self.refresh()

    def _edit_external_roster(self) -> None:
        if self._finalized:
            return
        cur = self.service.storage.load_month(self.app.ym).get("external_month_roster") or []
        val = _prompt_codes(self, "當月外訓人員（例：外訓1、外訓2；空白表示無人）", "、".join(cur))
        if val is None:
            return
        guard_write(lambda: self.service.set_external_month_roster(
            self.app.ym, _split_codes(val), baseline=list(cur)),
            title="當月外訓人員", parent=self)
        self.refresh()

    def _edit_pgy_roster(self) -> None:
        if self._finalized:
            return
        month = self.service.storage.load_month(self.app.ym)
        cur = month.get("pgy_month_roster")
        if cur is None:
            cfg = self.service.storage.load_config()
            cur = [str(mm.get("id")) for mm in (cfg.get("pgy_members") or [])]
        val = _prompt_codes(self, "當月 PGY 人員（代號，頓號/逗號分隔）", "、".join(cur))
        if val is None:
            return
        # ★`cur` 是對話框顯示給使用者看的那一份★ → 用它當基準算出「他加了誰、
        #   刪了誰」;整份送回去會把他機剛加的人靜默移除(那個人明天就不會
        #   出現在日排班的候選名單裡,而畫面上看不出來)。
        guard_write(lambda: self.service.set_pgy_month_roster(
            self.app.ym, _split_codes(val), baseline=list(cur)),
            title="當月 PGY 人員", parent=self)
        self.refresh()

    def _edit_photo_offsets(self) -> None:
        if self._finalized:
            return
        roster = [m["id"] for m in self._roster_members("pgy")]
        if not roster:
            messagebox.showinfo("照光調整", "請先設定當月 PGY 人員", parent=self)
            return
        baseline = dict(self.service.storage.load_month(self.app.ym).get("pgy_photo_offsets") or {})
        dlg = tk.Toplevel(self)
        dlg.title(f"PGY 照光次數調整 · {self.app.ym}")
        dlg.transient(self.winfo_toplevel())
        ttk.Label(dlg, text="0：以同儕共同基準為目標；−1／−2：相對同儕的照光與總工作量目標各少 1／2 次。\n"
                  "含週三下午照光，不以治療室或跟診補回減量；+1 則增加目標。\n"
                  "先平衡照光、治療室與週三下午，再由跟診平衡總工作量。\n"
                  "實排可能與目標不同；請假、鎖定、必要人力與每週最低跟診優先。", padding=10).pack()
        try:
            current_rows = self.service.day_current_course_stats(
                self.app.ym, today=date.today())["explanation"].pgy
        except Exception as exc:  # noqa: BLE001
            ttk.Label(dlg, text=f"現有班表統計無法讀取：{exc}",
                      foreground="red", padding=(10, 0)).pack(anchor="w")
            current_rows = ()
        if current_rows:
            ttk.Label(dlg, text="現有班表實排（相對其他 PGY 平均；尚非 0 設定試排結果）：",
                      padding=(10, 2)).pack(anchor="w")
            for current in current_rows:
                peers = [p for p in current_rows if p.code != current.code]
                if peers:
                    photo_gap = current.photo - sum(p.photo for p in peers) / len(peers)
                    total_gap = current.total - sum(p.total for p in peers) / len(peers)
                    detail = (f"{current.code}：照光 {current.photo}（差 {photo_gap:+.2f}）、"
                              f"總工作 {current.total}（差 {total_gap:+.2f}）")
                else:
                    detail = f"{current.code}：照光 {current.photo}、總工作 {current.total}（無其他 PGY）"
                ttk.Label(dlg, text=detail, padding=(16, 0)).pack(anchor="w")
        entries = {}
        for p in roster:
            row = ttk.Frame(dlg)
            row.pack(fill="x", padx=12, pady=3)
            ttk.Label(row, text=p, width=16).pack(side="left")
            var = tk.StringVar(value=str(baseline.get(p, 0)))
            ttk.Spinbox(row, from_=-99, to=99, textvariable=var, width=8).pack(side="left")
            entries[p] = var

        comparison = tk.StringVar(value="選擇已儲存的非 0 調整，可唯讀試排本人改成 0 的結果。")
        ttk.Label(dlg, textvariable=comparison, justify="left",
                  wraplength=620, padding=(10, 4)).pack(anchor="w")
        controls = []
        stop_comparison = threading.Event()

        def compare_zero():
            if self._day_solving:
                messagebox.showinfo("試排比較", "請先等目前的自動排班結束", parent=dlg)
                return
            code = selected.get()
            if not code:
                return
            if baseline.get(code, 0) == 0:
                messagebox.showinfo("試排比較", "此人目前已儲存的調整是 0", parent=dlg)
                return
            try:
                _verify_day_solver_dependency()
            except RuntimeError as exc:
                messagebox.showerror("試排比較", str(exc), parent=dlg)
                return
            compare_btn.config(state="disabled")
            comparison.set("兩份班表背景試排中；僅供診斷，不會套用或存檔。")
            result = {}
            solve_today = date.today()

            def make_control():
                control = DaySolveControl()
                controls.append(control)
                if stop_comparison.is_set():
                    control.cancel("比較視窗已關閉")
                return control

            def work():
                try:
                    result["value"] = self.service.compare_pgy_zero_offset(
                        self.app.ym, code, today=solve_today,
                        control_factory=make_control,
                        expected_offset=baseline.get(code, 0))
                except (Exception, SystemExit) as exc:  # noqa: BLE001
                    result["error"] = str(exc)

            worker = threading.Thread(target=work, name="roster-photo-zero-compare",
                                      daemon=True)
            worker.start()

            def poll():
                if not dlg.winfo_exists():
                    return
                if worker.is_alive():
                    stage = controls[-1].stage if controls else "讀取輸入"
                    comparison.set(f"背景試排中：{stage}；關閉視窗可取消。")
                    dlg.after(250, poll)
                    return
                compare_btn.config(state="normal")
                if "error" in result:
                    comparison.set(f"試排比較未完成：{result['error']}")
                    return
                if solve_today != date.today() or self.app.ym != ym_for_compare:
                    comparison.set("比較期間已跨日或切換月份，請重新試排。")
                    return
                value = result["value"]
                current = value["variants"]["目前設定"]
                zero = value["variants"]["本人設為 0"]
                delta_photo = current["photo"] - zero["photo"]
                delta_total = current["total"] - zero["total"]
                warnings = "；".join(current["warnings"][:3]) or "無指定 PGY 減量警告"
                zero_warnings = "；".join(zero["warnings"][:2]) or "無指定 PGY 警告"
                comparison.set(
                    f"{code} 已儲存調整 {value['offset']:+}：照光 {current['photo']}、"
                    f"總工作 {current['total']}；同一輸入只將本人改 0："
                    f"照光 {zero['photo']}、總工作 {zero['total']}。\n"
                    f"實際差值（目前－0）照光 {delta_photo:+}、總工作 {delta_total:+}。\n"
                    f"目前設定試排提醒：{warnings}。\n"
                    f"本人 0 設定試排提醒：{zero_warnings}。此比較未寫入班表。")

            dlg.after(250, poll)

        ym_for_compare = self.app.ym
        selected = tk.StringVar(value=roster[0])
        compare_row = ttk.Frame(dlg)
        compare_row.pack(fill="x", padx=10, pady=(4, 0))
        ttk.Label(compare_row, text="0 設定診斷比較：").pack(side="left")
        ttk.Combobox(compare_row, values=roster, textvariable=selected,
                     state="readonly", width=12).pack(side="left")
        compare_btn = ttk.Button(compare_row, text="背景試排比較", command=compare_zero)
        compare_btn.pack(side="left", padx=6)

        def close():
            stop_comparison.set()
            for control in controls:
                control.cancel("比較視窗已關閉")
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", close)
        def save():
            try:
                values = {p: int(v.get()) for p, v in entries.items()}
                self.service.set_pgy_photo_offsets(self.app.ym, values, baseline=baseline)
            except Exception as exc:  # noqa: BLE001
                messagebox.showerror("儲存失敗", str(exc), parent=dlg)
                return
            close()
            self.refresh()
        ttk.Button(dlg, text="儲存（下次自動排班生效）", command=save).pack(pady=10)
        dlg.grab_set()

    def _edit_solo_tasks(self) -> None:
        """[2026-12-03 使用者] 只有一位 PGY 的月份:星期一～五 × 上午/下午勾選
        照光或治療室 = 那個時段他的工作;沒勾 = 先排跟診(每週上限照舊),沒診可跟
        才照光/治療室;請假一定不排。"""
        if self._finalized:
            return
        from cmuh_common.roster.pgy_solo import parse_pgy_solo_tasks
        from cmuh_common.roster.solve_day import PHOTO, TREATMENT
        roster = [m["id"] for m in self._roster_members("pgy")]
        if len(set(roster)) != 1:
            messagebox.showinfo(
                "PGY 時段工作",
                "這個設定只在當月 PGY 恰好 1 位時使用。\n"
                f"本月 PGY：{len(set(roster))} 位（先在「當月PGY人員…」設定）")
            return
        ym = self.app.ym          # 打開時的月份:之後切換月份也存回這個月(外審 R1)
        raw = self.service.storage.load_month(ym).get("pgy_solo_tasks")
        cur = parse_pgy_solo_tasks(raw)
        dlg = tk.Toplevel(self)
        dlg.title(f"PGY 時段工作 · {ym} · {roster[0]}")
        dlg.transient(self.winfo_toplevel())
        dlg.resizable(False, False)
        ttk.Label(dlg, padding=8, justify="left",
                  text="勾選 = 那個時段這位 PGY 的工作（照光或治療室擇一）。\n"
                       "沒勾 = 先排跟診（每週跟診上限照舊）；沒有診可跟才照光、治療室。\n"
                       "請假的時段一定不排。週三下午沒有治療室。"
                  ).pack(anchor="w")
        body = ttk.Frame(dlg, padding=(16, 0))
        body.pack(anchor="w")
        ttk.Label(body, text="照光").grid(row=0, column=1, padx=8)
        ttk.Label(body, text="治療室").grid(row=0, column=2, padx=8)
        vars_: dict = {}
        row = 1
        for wd in range(5):
            for sess in ("上午", "下午"):
                key = f"{wd}-{sess}"
                ttk.Label(body, text=f"週{'一二三四五'[wd]}{sess}").grid(
                    row=row, column=0, sticky="w")
                pv = tk.BooleanVar(value=(cur or {}).get(key) == PHOTO)
                tv = tk.BooleanVar(value=(cur or {}).get(key) == TREATMENT)

                def only(a, b):
                    return lambda: a.get() and b.set(False)
                ttk.Checkbutton(body, variable=pv, command=only(pv, tv)).grid(
                    row=row, column=1)
                tb = ttk.Checkbutton(body, variable=tv, command=only(tv, pv))
                tb.grid(row=row, column=2)
                if wd == 2 and sess == "下午":
                    tb.state(["disabled"])
                vars_[key] = (pv, tv)
                row += 1

        def save(tasks):
            try:
                self.service.set_pgy_solo_tasks(ym, tasks, baseline=cur)
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("儲存失敗", str(e), parent=dlg)
                return
            dlg.destroy()
            self.refresh()

        def ok():
            save({k: (PHOTO if pv.get() else TREATMENT)
                  for k, (pv, tv) in vars_.items() if pv.get() or tv.get()})
        btns = ttk.Frame(dlg, padding=8)
        btns.pack(fill="x")
        ttk.Button(btns, text="儲存", command=ok).pack(side="right", padx=4)
        ttk.Button(btns, text="取消", command=dlg.destroy).pack(side="right", padx=4)
        if cur is not None:
            ttk.Button(btns, text="停用（恢復一般排法）",
                       command=lambda: save(None)).pack(side="left", padx=4)

    def _edit_apply_pref(self) -> None:
        """[2026-07-23 使用者] 勾選本月「Apply 本科」PGY（至多 2 位）：自動排班時
        週二/週五早午的 101 診在【次數平手時】優先排這些人（公平最優先）。"""
        if self._finalized:
            return
        roster = [m["id"] for m in self._roster_members("pgy")]
        if not roster:
            messagebox.showinfo("Apply本科", "本月沒有 PGY 人員（先設定當月 PGY）")
            return
        cur = set((self.service.storage.load_month(self.app.ym)
                   .get("pgy_apply_pref")) or [])
        dlg = tk.Toplevel(self)
        dlg.title(f"Apply 本科 PGY · {self.app.ym}")
        dlg.transient(self)
        dlg.resizable(False, False)
        ttk.Label(dlg, padding=8, justify="left",
                  text="勾選有意 Apply 本科的 PGY（至多 2 位）：\n"
                       "自動排班時，週二/週五（早午）的 101 診跟診會在\n"
                       "【次數平手時】優先排入勾選者。\n"
                       "公平第一：整月各項次數平均、請假優先，偏好只是最後的平手決勝。"
                  ).pack(anchor="w")
        vars_ = {}
        for c in roster:
            v = tk.BooleanVar(value=(c in cur))
            ttk.Checkbutton(dlg, text=c, variable=v).pack(anchor="w", padx=16)
            vars_[c] = v

        def ok():
            picked = [c for c, v in vars_.items() if v.get()]
            if len(picked) > 2:
                messagebox.showwarning("Apply本科", "最多選 2 位", parent=dlg)
                return
            try:
                # 勾選框顯示的是 `cur` → 它就是這次編輯的基準。
                self.service.set_pgy_apply_pref(self.app.ym, picked,
                                                baseline=sorted(cur))
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("儲存失敗", str(e), parent=dlg)
                return
            dlg.destroy()
            self.refresh()
        bar = ttk.Frame(dlg)
        bar.pack(pady=8)
        ttk.Button(bar, text="確定", command=ok).pack(side="left", padx=6)
        ttk.Button(bar, text="取消", command=dlg.destroy).pack(side="left", padx=6)
        dlg.grab_set()

    def _on_edit_row(self, _event) -> None:
        if self._finalized:
            return
        sel = self._tree.selection()
        if not sel or "|" not in sel[0]:
            return
        iso, session = sel[0].split("|", 1)
        _DayEditDialog(self, self.service, self.app.ym,
                       date.fromisoformat(iso), session, self.refresh)

    def _on_report(self) -> None:
        # 顯示「已落地/存檔」的日排班報告（非重新求解），與畫面一致。
        # ★套用之後手改過格子的話,報告講的是舊的★ → 由服務層在文字最前面
        #   標明它與現況的關係(外審 2026-08-22 P1-03)。
        try:
            text = self.service.report_for_display("day", self.app.ym)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("報告失敗", f"無法核對目前班表：\n{exc}", parent=self)
            return
        win = tk.Toplevel(self)
        win.title(f"{_TITLE} 報告/警告 · {self.app.ym}")
        t = tk.Text(win, wrap="none", width=70, height=30, font=("Consolas", 10))
        t.insert("1.0", text)
        t.config(state="disabled")
        t.pack(fill="both", expand=True, padx=6, pady=6)
        ttk.Button(win, text="關閉", command=win.destroy).pack(pady=(0, 6))

    def _build_overview_cell(self, parent, d, sessions,
                             holidays=frozenset()) -> tk.Frame:
        """[2026-07-23 使用者美化] 單日卡片：日期標頭＋早/午分區＋角色色籤＋人名加粗；
        今日金框、早/午之間細分隔線。
        [2026-07-24 易讀性] 週末/平日國定假日整格淡底＋假日標頭（原本 day 月曆只認
        週末,平日假日看起來像普通上班日）。"""
        weekend = d.weekday() >= 5
        holiday = (d in holidays) and not weekend
        today = (d == date.today())
        body_bg = card_body_bg(weekend, holiday)
        cell = tk.Frame(parent, bg=body_bg,
                        highlightthickness=(2 if today else 1),
                        highlightbackground=(CARD_TODAY_BORDER if today
                                             else CARD_BORDER))
        hbg, hfg = (CARD_HDR_HOLIDAY if holiday
                    else CARD_HDR_WEEKEND if weekend else CARD_HDR_NORMAL)
        hdr = tk.Label(cell, text=f"{d.day}（{_WD[d.weekday()]}）"
                       + ("假" if holiday else "")
                       + ("  ⬅今天" if today else ""),
                       anchor="w", bg=hbg, fg=hfg,
                       font=(_OVR_FONT, 10, "bold"), padx=6)
        hdr.pack(fill="x")
        rows = _overview_cell_rows(sessions)
        if not rows:
            tk.Label(cell, text="—", bg=body_bg, fg="#BBBBBB",
                     font=(_OVR_FONT, 10)).pack(anchor="w", padx=8, pady=2)
            return cell
        last_session = None
        for session, kind, lab, people in rows:
            if last_session is not None and session != last_session:
                tk.Frame(cell, bg=CARD_SEP, height=1).pack(fill="x",
                                                           padx=4, pady=2)
            row = tk.Frame(cell, bg=body_bg)
            row.pack(fill="x", padx=4, pady=1)
            mark = ("早" if session == "上午" else "午") \
                if session != last_session else ""
            last_session = session
            tk.Label(row, text=mark, width=2, bg=body_bg,
                     fg=("#B26500" if session == "上午" else "#1F4E8C"),
                     font=(_OVR_FONT, 9, "bold")).pack(side="left")
            chip_bg, chip_fg = _OVR_STYLE[kind]
            tk.Label(row, text=lab, bg=chip_bg, fg=chip_fg, padx=4,
                     font=(_OVR_FONT, 8, "bold")).pack(side="left")
            tk.Label(row, text=people, bg=body_bg, fg="#1A1A1A", padx=4,
                     font=(_OVR_FONT, 10, "bold"), anchor="w",
                     justify="left", wraplength=140).pack(side="left",
                                                          fill="x", expand=True)
        return cell

    def _attach_cell_menu(self, cell, d) -> None:
        """[2026-07-23 使用者②] 月曆格可直接點選編輯：左/右鍵 → 選單（編輯上午/下午
        的各格＝強制指定照光/治療室/切片/跟診/放假；鎖定切換），免切列表。含懸停回饋。"""
        def _menu(event):
            if self._finalized:
                return
            m = tk.Menu(self, tearoff=0)
            for session in ("上午", "下午"):
                m.add_command(
                    label=f"編輯{session}（照光/治療室/切片/跟診/放假）…",
                    command=lambda s=session: _DayEditDialog(
                        self, self.service, self.app.ym, d, s, self.refresh))
            m.add_separator()
            for session in ("上午", "下午"):
                # ★標籤與動作要出自【同一次】判讀★:標籤寫「鎖定」而按下去
                #   才重讀磁碟的話,兩者可能指向相反的事。
                locked = self.service.is_day_locked(self.app.ym, d, session)
                m.add_command(
                    label=f"{'解鎖' if locked else '鎖定'}{session} 🔒",
                    command=lambda s=session, w=not locked:
                        self._set_lock_session(d, s, w))
            m.tk_popup(event.x_root, event.y_root)

        def _bind_tree(w):
            w.bind("<Button-1>", _menu)
            w.bind("<Button-3>", _menu)
            w.configure(cursor="hand2")
            for ch in w.winfo_children():
                _bind_tree(ch)
        if not self._finalized:
            _bind_tree(cell)
            bind_hover_highlight(
                cell, CARD_TODAY_BORDER if d == date.today() else CARD_BORDER)

    def _render_calendar(self, day_slots: dict) -> None:
        """[2026-07-23 使用者] 內嵌月曆總覽（分頁預設檢視）：整月色籤卡片格狀重繪。
        頂列＝月份＋色籤圖例；每格＝當日早/午的照/治/切/跟診房/放假。"""
        ym = self.app.ym
        y, m = int(ym[:4]), int(ym[5:7])
        try:                              # [2026-07-24] 假日集合（年度指定表）
            holidays = self.service.storage.holidays_set()
        except Exception:
            logging.debug("[roster.ui] holidays_set 讀取失敗（假日標記略過）",
                          exc_info=True)
            holidays = set()
        # Locks and validation still refresh above; calendar menus read their
        # current lock state when opened. Reuse only an identical visual state.
        render_key = (ym, day_slots, frozenset(holidays), date.today(),
                      self._finalized, float(self.tk.call("tk", "scaling")))
        if getattr(self, "_calendar_render_key", None) == render_key:
            return
        # A failed partial rebuild must not reuse the last successful key.
        self._calendar_render_key = None
        body = self._cal_body
        for w in body.winfo_children():
            w.destroy()
        legend = tk.Frame(body, bg=CARD_CANVAS_BG)
        legend.grid(row=0, column=0, columnspan=7, sticky="w",
                    padx=4, pady=(4, 2))
        tk.Label(legend, text=f"{y} 年 {m} 月", bg=CARD_CANVAS_BG,
                 font=(_OVR_FONT, 12, "bold")).pack(side="left", padx=(0, 12))
        for kind, lab in (("photo", "照光"), ("tx", "治療室"),
                          ("biopsy", "切片室"), ("room", "跟診"),
                          ("rest", "放假")):
            bg, fg = _OVR_STYLE[kind]
            tk.Label(legend, text=lab, bg=bg, fg=fg, padx=6,
                     font=(_OVR_FONT, 9, "bold")).pack(side="left", padx=3)
        for c, h in enumerate(WEEKDAY_HEADERS):
            tk.Label(body, text=h, anchor="center", bg=CARD_CANVAS_BG,
                     font=(_OVR_FONT, 10, "bold"),
                     fg="#B00020" if c >= 5 else "#2A3B50").grid(
                row=1, column=c, sticky="nsew", padx=2, pady=(2, 4))
        for r, week in enumerate(calendar_matrix(y, m), start=2):
            for c, d in enumerate(week):
                if d is None:
                    tk.Frame(body, bg=CARD_CANVAS_BG).grid(row=r, column=c)
                    continue
                cell = self._build_overview_cell(
                    body, d, day_slots.get(d.isoformat()) or {},
                    holidays=holidays)
                cell.grid(row=r, column=c, sticky="nsew", padx=2, pady=2)
                # [2026-07-23 使用者②] 月曆格可直接點選編輯/鎖定（免切列表）
                self._attach_cell_menu(cell, d)
        for c in range(7):
            # uniform＝七欄等寬（原本依內容伸縮,忙碌日把整欄撐寬、週末縮成細條）
            body.columnconfigure(c, weight=1, minsize=172, uniform="dcal")
        # The caller may later mutate the same nested day_slots dictionary.
        self._calendar_render_key = copy.deepcopy(render_key)

    def _on_export(self) -> None:
        """[RS-01] 匯出整月班表（R/VS 月曆 + PGY/Clerk 日排班）。副檔名決定 Excel/Word；
        重依賴 lazy 安裝；沿用 duty.py 的背景執行緒 + after 回主緒模式。"""
        from cmuh_common.roster.export_common import default_filename
        # ★正式文件寧可匯不出來,也不可以少一半還說成功★(外審 2026-08-22
        #   P1-02):資料來源改成 fail-closed 之後,這裡要把它翻成人話,
        #   否則使用者按了匯出只會得到一個沒有訊息的 Tk traceback。
        try:
            data = self.service.build_export(self.app.ym)
        except Exception as e:  # noqa: BLE001
            logging.exception("[roster.ui] 日排班匯出:讀取排班資料失敗")
            messagebox.showerror(
                "無法匯出",
                f"讀取排班資料時發生問題，為避免輸出不完整的班表已中止：{chr(10)}{e}")
            return
        path = filedialog.asksaveasfilename(
            title="匯出班表", defaultextension=".xlsx",
            initialfile=default_filename(data, ".xlsx"),
            filetypes=[("Excel 活頁簿", "*.xlsx"), ("Word 文件", "*.docx")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".xlsx", ".docx"):
            messagebox.showerror(
                "不支援的格式",
                f"僅支援 Excel(.xlsx) 或 Word(.docx)，收到：{ext or '（無副檔名）'}")
            return
        dep = ([("openpyxl", "openpyxl")] if ext == ".xlsx"
               else [("python-docx", "docx")])

        def work():
            err = ""
            # ensure_dependencies 取消/失敗會 sys.exit(1)→SystemExit（非 Exception 子類）,
            # 一併攔截,否則 _after_export 不被排程、UI 無回饋。
            try:
                ensure_dependencies(dep)
                if ext == ".xlsx":
                    from cmuh_common.roster import export_xlsx
                    export_xlsx.export(path, data)
                else:
                    from cmuh_common.roster import export_docx
                    export_docx.export(path, data)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                logging.exception("[roster.ui] 日排班匯出失敗")
                err = str(e) or "已取消或安裝失敗"
            self.after(0, lambda: self._after_export(path, err))
        threading.Thread(target=work, name="roster-day-export", daemon=True).start()

    def _after_export(self, path, err) -> None:
        if err:
            messagebox.showerror("匯出失敗", f"匯出時發生錯誤：\n{err}")
        else:
            messagebox.showinfo("匯出完成", f"已匯出：\n{path}")

    def _on_finalize(self) -> None:
        if self._final_var.get():
            self._cancel_day_solve("月份已定案")
        on = bool(self._final_var.get())
        try:
            # ★留底內容在定案的同一個臨界區裡取★(外審 RS-19 R1-2):交給背景
            #   工作自己事後重組的話,帳本餘額已經不是定案那一刻的了。
            sections = self.service.finalize(self.app.ym, on)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("定案失敗", str(e))
            self._final_var.set(not on)
            return
        self._finalized = on
        self._apply_finalized_state()
        if on:                              # 定案 → 背景輸出 PDF 留底
            archive_finalize_pdf_async(self, self.service, self.app.ym,
                                       sections)

    def _apply_finalized_state(self) -> None:
        state = "disabled" if self._finalized else "normal"
        for w in (self._auto_btn, self._people_btn, self._local_btn,
                  self._clear_btn, self._undo_btn, self._lock_btn, *self._edit_btns):
            w.config(state=state)
        if self._day_solving:
            for w in (self._auto_btn, self._people_btn, self._local_btn,
                      self._undo_btn):
                w.config(state="disabled")
        if self._page_var.get() == "doctors":
            self._lock_btn.config(state="disabled")


def _prompt_codes(parent, title, initial) -> "str | None":
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.transient(parent)
    dlg.resizable(False, False)
    ttk.Label(dlg, text=title, padding=8).pack()
    ent = ttk.Entry(dlg, width=40)
    ent.insert(0, initial)
    ent.pack(padx=8, pady=4)
    out = {"v": None}

    def ok():
        out["v"] = ent.get()
        dlg.destroy()
    bar = ttk.Frame(dlg); bar.pack(pady=8)
    ttk.Button(bar, text="確定", command=ok).pack(side="left", padx=6)
    ttk.Button(bar, text="取消", command=dlg.destroy).pack(side="left", padx=6)
    ent.focus_set()
    dlg.grab_set()
    parent.wait_window(dlg)
    return out["v"]


class _ClinicClosureDialog(tk.Toplevel):
    """本月門診停診：選診間 + 起訖日期 + 時段 → 停診/恢復（寫月檔 grid_overrides）。

    預設起訖＝整月，直接按「停診」即整月停診；縮小日期範圍則只停指定期間
    （某診 VS 請假某幾天）。自動排班會據此不把人排進停診的診間。
    """

    def __init__(self, master, service, ym):
        super().__init__(master)
        self.service = service
        self.ym = ym
        self.title(f"本月門診停診 · {ym}")
        self.resizable(False, False)
        self.transient(master)
        y, m = int(ym[:4]), int(ym[5:7])
        days = month_dates(y, m)
        pad = {"padx": 8, "pady": 4}
        r = 0
        ttk.Label(self, text="診間").grid(row=r, column=0, sticky="e", **pad)
        self._room = ttk.Combobox(self, width=16, state="readonly",
                                  values=service.clinic_rooms_for_month(ym))
        if self._room["values"]:
            self._room.current(0)
        self._room.grid(row=r, column=1, sticky="w", **pad)
        r += 1
        ttk.Label(self, text="起始日").grid(row=r, column=0, sticky="e", **pad)
        self._start = ttk.Entry(self, width=16)
        self._start.insert(0, days[0].isoformat())
        self._start.grid(row=r, column=1, sticky="w", **pad)
        r += 1
        ttk.Label(self, text="結束日").grid(row=r, column=0, sticky="e", **pad)
        self._end = ttk.Entry(self, width=16)
        self._end.insert(0, days[-1].isoformat())
        self._end.grid(row=r, column=1, sticky="w", **pad)
        r += 1
        ttk.Label(self, text="時段").grid(row=r, column=0, sticky="e", **pad)
        sf = ttk.Frame(self)
        sf.grid(row=r, column=1, sticky="w", **pad)
        self._am = tk.BooleanVar(value=True)
        self._pm = tk.BooleanVar(value=True)
        ttk.Checkbutton(sf, text="上午", variable=self._am).pack(side="left")
        ttk.Checkbutton(sf, text="下午", variable=self._pm).pack(side="left",
                                                                padx=(8, 0))
        r += 1
        ttk.Label(self, text="目前停診：" + (self._summary() or "（無）"),
                  foreground="gray", wraplength=300, justify="left").grid(
            row=r, column=0, columnspan=2, sticky="w", **pad)
        r += 1
        bar = ttk.Frame(self)
        bar.grid(row=r, column=0, columnspan=2, pady=8)
        ttk.Button(bar, text="停診", command=lambda: self._apply(True)
                   ).pack(side="left", padx=6)
        ttk.Button(bar, text="恢復開診", command=lambda: self._apply(False)
                   ).pack(side="left", padx=6)
        ttk.Button(bar, text="關閉", command=self.destroy).pack(side="left", padx=6)
        self.grab_set()

    def _summary(self) -> str:
        cur = self.service.clinic_closures(self.ym)
        parts = [f"{iso[5:]}{session[0]}:{','.join(rooms)}"
                 for iso in sorted(cur)
                 for session, rooms in sorted(cur[iso].items())]
        return "  ".join(parts[:14]) + (" …" if len(parts) > 14 else "")

    def _sessions(self) -> list:
        out = []
        if self._am.get():
            out.append("上午")
        if self._pm.get():
            out.append("下午")
        return out

    def _apply(self, closed: bool) -> None:
        room = self._room.get().strip()
        if not room:
            messagebox.showwarning("缺診間", "請選擇診間", parent=self)
            return
        try:
            start = date.fromisoformat(self._start.get().strip())
            end = date.fromisoformat(self._end.get().strip())
        except ValueError:
            messagebox.showwarning("日期格式", "日期需為 YYYY-MM-DD", parent=self)
            return
        if end < start:
            messagebox.showwarning("日期範圍", "結束日不可早於起始日", parent=self)
            return
        sessions = self._sessions()
        if not sessions:
            messagebox.showwarning("缺時段", "至少選一個時段", parent=self)
            return
        try:
            res = self.service.set_clinic_closed(self.ym, room, start, end,
                                                  sessions, closed=closed)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("失敗", str(e), parent=self)
            return
        # [RS-03/RS-05] 回報:清掉多少既有指派、以及撞到鎖定未自動移除的時段。
        # ★成功也一定要看得到★(2026-08-20 使用者回報「按了沒反應」):
        #   原本沒清到指派就一句話都不說、直接關窗 —— 與「整段被跳過」無法
        #   分辨。現在成功一律先講做了幾個時段。
        res = res or {}
        cleared = res.get("cleared", 0)
        skipped = res.get("skipped_locked") or []
        msgs = [f"已{'停診' if closed else '恢復開診'} "
                f"{res.get('changed', 0)} 個時段。"]
        if cleared:
            msgs.append(f"已自現有班表移除 {cleared} 個指派，請重新自動排班。")
        if skipped:
            spans = "、".join(f"{iso} {sess}" for iso, sess in skipped)
            msgs.append(f"下列鎖定時段有停診診間的人，未自動移除（尊重鎖定），"
                        f"請自行處理：\n{spans}")
        messagebox.showinfo("停診完成" if closed else "恢復完成",
                            "\n\n".join(msgs), parent=self)
        self.destroy()


class _DayEditDialog(tk.Toplevel):
    """手動改某日某時段的各格（照光/治療室/切片室/房號/放假），逗號分隔代號。

    [2026-07-24 使用者] 每格加「＋選人」「✕清空」：＋ 列出本日可排人員（PGY 當月
    名單＋涵蓋當日的 Clerk 梯次），並標示【已排在本時段其他格】與【當天請假】——
    不必背代號、也不必先去別的頁查誰請假。輸入框保留（自由輸入/殘留房號仍可編輯）。
    """

    def __init__(self, master, service, ym, d, session, on_done):
        super().__init__(master)
        self.service = service
        self.ym = ym
        self.d = d
        self.session = session
        self.on_done = on_done
        self.title(f"手動編輯 · {d.month}/{d.day} {session}")
        self.resizable(False, False)
        self.transient(master)

        month = service.storage.load_month(ym)
        slots = (((month.get("day_slots") or {}).get(d.isoformat()) or {})
                 .get(session)) or {}
        grid = service.build_day_input(ym).grid
        rooms = (grid.get(d) or {}).get(session) or []
        # 併入「已存但已從模板移除/被關閉」的房號 → 殘留指派才可編輯/清除
        stale = [k for k in slots if k not in _SPECIAL_SLOTS and k not in rooms]
        self._slots = [PHOTO, TREATMENT, BIOPSY, *sorted({*rooms, *stale}), REST]
        # ★開窗時各格的內容＝這次編輯的基準★(外審排班第 2 輪 P1-02):
        #   沒動過的輸入框原封送回去,等於把他機這段期間的修改退回舊值。
        self._baseline = {slot: list(slots.get(slot) or []) for slot in self._slots}
        self._cands, self._leaves = self._load_candidates()
        self._entries: dict = {}
        for i, slot in enumerate(self._slots):
            ttk.Label(self, text=slot).grid(row=i, column=0, sticky="e",
                                            padx=8, pady=3)
            ent = ttk.Entry(self, width=24)
            ent.insert(0, "、".join(slots.get(slot, [])))
            ent.grid(row=i, column=1, padx=8, pady=3)
            self._entries[slot] = ent
            box = ttk.Frame(self)
            box.grid(row=i, column=2, sticky="w", padx=(0, 8))
            btn = ttk.Button(box, text="＋ 選人", width=7)
            btn.config(command=lambda s=slot, b=btn: self._pick_menu(s, b))
            btn.pack(side="left")
            ttk.Button(box, text="✕", width=3,
                       command=lambda s=slot: self._clear_slot(s)
                       ).pack(side="left", padx=(2, 0))
        ttk.Label(self, foreground="gray", justify="left",
                  text="＋ 選人＝點名單加入/移除（標示已排他格、當天請假）；"
                       "✕＝清空該格；輸入框仍可自由輸入代號"
                  ).grid(row=len(self._slots), column=0, columnspan=3,
                         sticky="w", padx=8, pady=(4, 0))
        bar = ttk.Frame(self)
        bar.grid(row=len(self._slots) + 1, column=0, columnspan=3, pady=8)
        ttk.Button(bar, text="儲存", command=self._save).pack(side="left", padx=6)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="left", padx=6)
        self.grab_set()

    def _load_candidates(self) -> tuple:
        """本日可排人員（PGY 當月名單 + 涵蓋當日的 Clerk 梯次成員）與請假表。
        取自 build_day_input（與自動排班同一份輸入）；讀取失敗 → 空名單,
        「＋選人」顯示提示但不影響原有的自由輸入編輯。"""
        try:
            inp = self.service.build_day_input(self.ym)
        except Exception:
            logging.debug("[roster.ui] 編輯視窗候選名單讀取失敗", exc_info=True)
            return [], {}
        self._family_cands = set(inp.family_roster)
        codes = list(inp.pgy_roster or []) + list(inp.external_roster or [])
        codes += [p for p in inp.family_roster
                  if (self.d, self.session) in inp.family_follow.get(p, set())]
        # ★候選人要套 RF-08 的勝者判準★(全審 2026-08-24 P2-03):同一天被多梯
        #   涵蓋時,自動排班只排【原始順序第一個】那一梯,敗者梯次的成員那天
        #   根本不上班 —— 把他們列進「＋選人」等於邀請使用者排一個自動排班
        #   絕不會排、而且結構驗證(切片室)會擋下來的人。判準與求解器共用
        #   `day_owner_batch`,不再對 covering 梯次做聯集。
        try:
            _owner = day_owner_batch(arbitration_order(inp), self.d)
            codes.extend((_owner.members or []) if _owner else [])
        except Exception:                # 壞梯次資料只跳過,不炸整個編輯視窗
            logging.debug("[roster.ui] 當日梯次判定失敗（略過 Clerk 候選）",
                          exc_info=True)
        leaves: dict = {}
        for scope in ("pgy", "clerk", "external", "family"):
            for c, days in ((inp.leaves or {}).get(scope) or {}).items():
                leaves.setdefault(c, set()).update(days or ())
        for scope in ("external", "family"):
            for c, slots in inp.session_leaves.get(scope, {}).items():
                if (self.d, self.session) in slots:
                    leaves.setdefault(c, set()).add(self.d)
        seen, out = set(), []
        for c in codes:                  # 去重且保留順序（PGY 在前、Clerk 在後）
            if c and c not in seen:
                seen.add(c)
                out.append(c)
        return out, leaves

    def _current(self) -> dict:
        """目前【畫面上】各格的代號（含尚未儲存的輸入）→ {slot: [codes]}。"""
        return {s: _split_codes(e.get()) for s, e in self._entries.items()}

    def _pick_menu(self, slot: str, btn) -> None:
        """「＋選人」選單：點一位即加入該格；已在該格者顯示 ✓ 並可點掉。
        標示【已排本時段其他格】與【當天請假】,但不阻擋（尊重手動決定）。"""
        cur = self._current()
        here = cur.get(slot) or []
        m = tk.Menu(self, tearoff=0)
        if not self._cands:
            m.add_command(label="（本月無 PGY / 當日無 Clerk 梯次名單）",
                          state="disabled")
        for c in self._cands:
            if c in getattr(self, "_family_cands", set()) and slot in (PHOTO, TREATMENT, REST) and c not in here:
                continue
            other = [s for s, v in cur.items() if s != slot and c in v]
            mark = ""
            if self.d in (self._leaves.get(c) or ()):
                mark += "　⚠當天請假"
            if other:
                mark += f"　(已排 {other[0]})"
            picked = c in here
            m.add_command(label=("✓ " if picked else "　") + c + mark
                          + ("　→移除" if picked else ""),
                          command=lambda cc=c, s=slot: self._toggle_code(s, cc))
        try:
            m.tk_popup(btn.winfo_rootx(),
                       btn.winfo_rooty() + btn.winfo_height())
        finally:
            m.grab_release()

    def _toggle_code(self, slot: str, code: str) -> None:
        codes = _split_codes(self._entries[slot].get())
        if code in codes:
            codes = [c for c in codes if c != code]
        else:
            codes.append(code)
        self._set_slot_text(slot, codes)

    def _clear_slot(self, slot: str) -> None:
        self._set_slot_text(slot, [])

    def _set_slot_text(self, slot: str, codes: list) -> None:
        ent = self._entries[slot]
        ent.delete(0, "end")
        ent.insert(0, "、".join(codes))

    def _save(self) -> None:
        # [RS-06] 一次覆寫整個時段（單次 load/save/git commit），取代逐格 set_day_slot。
        slots = {slot: _split_codes(ent.get())
                 for slot, ent in self._entries.items()}
        # 失敗不關窗——關掉等於告訴使用者「存好了」,而他其實可以重試或按取消。
        if not guard_write(
                lambda: self.service.set_day_session(
                    self.ym, self.d, self.session, slots,
                    baseline=self._baseline),
                title="手動編輯", parent=self):
            return
        self.destroy()
        self.on_done()


class _FamilyFollowDialog(tk.Toplevel):
    """Person-specific monthly AM/PM requirements; one atomic delta save."""
    def __init__(self, parent, service, ym):
        super().__init__(parent)
        self.title(f"{ym} 家醫科可跟診時段")
        self.service, self.ym = service, ym
        inp = service.build_day_input(ym)
        self.baseline = {p: set(inp.family_follow.get(p, set())) for p in inp.family_roster}
        self.variables = {}
        ttk.Label(self, text="勾選該員可參與皮膚科跟診或切片觀摩的時段，不必排滿。\n"
                  f"扣除請假後，跟診最低 {inp.training.family_low}%、"
                  f"目標 {inp.training.family_target}%、上限 {inp.training.family_high}%；未勾選時段不排班。",
                  padding=10).pack(fill="x")
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=10)
        import calendar
        y, m = map(int, ym.split("-"))
        for p in inp.family_roster:
            page = ttk.Frame(tabs, padding=5)
            tabs.add(page, text=p)
            self.variables[p] = {}
            for col, wd in enumerate(_WD):
                ttk.Label(page, text=f"週{wd}", anchor="center").grid(row=0, column=col)
                page.columnconfigure(col, weight=1)
            for row, week in enumerate(calendar.monthcalendar(y, m), 1):
                for col, n in enumerate(week):
                    if not n:
                        continue
                    d = date(y, m, n)
                    box = ttk.LabelFrame(page, text=str(n), padding=4)
                    box.grid(row=row, column=col, sticky="nsew", padx=2, pady=2)
                    for session in ("上午", "下午"):
                        var = tk.BooleanVar(self, value=(d, session) in self.baseline[p])
                        self.variables[p][d, session] = var
                        closed = not inp.grid.get(d, {}).get(session)
                        ttk.Checkbutton(box, text=session + ("（無診）" if closed else ""),
                                        variable=var).pack(anchor="w")
        bar = ttk.Frame(self, padding=10)
        bar.pack(fill="x")
        ttk.Button(bar, text="儲存可參與時段", command=self._save).pack(side="right")
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right", padx=6)
        self.transient(parent)

    def _save(self):
        specified = {p: {slot for slot, var in variables.items() if var.get()}
                     for p, variables in self.variables.items()}
        if guard_write(lambda: self.service.set_family_follow(
                self.ym, specified, baseline=self.baseline),
                title="家醫科可跟診時段", parent=self):
            self.destroy()
