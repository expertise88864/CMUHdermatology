# -*- coding: utf-8 -*-
"""R/VS 排班分頁（CalendarDutyTab）+ 請假/指定編輯器（LeaveEditor）。

一個類別、scope 參數化：R 分頁=CalendarDutyTab(scope="r")、VS=scope="vs"。
所有讀寫經 RosterService；ortools 於按「自動排班」時 lazy 安裝/import。
"""
from __future__ import annotations

import logging
import os
import threading
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from cmuh_common import ui_theme as theme
from cmuh_common.deps_runtime import ensure_dependencies
from cmuh_common.roster.model import day_point, is_weekend, week_key
from cmuh_common.roster.ui.common import (
    BRUSH_ACTIVE_BORDER, BRUSH_IDLE_BORDER, EMPTY_FG, LEAVE_MARK, LINE_CHIP, OVR_FONT, OVR_STYLE,
    TALLY_GONE_FG, TALLY_NEG_FG, TALLY_POS_FG, WARN_SEVERITY_FG, WEEK_COLOR_CHIP, WEEKDAY_HEADERS,
    MonthSelector, StatusBar, WarningList, archive_finalize_pdf_async, calendar_matrix, day_mark,
    fg_for, fit_rows, guard_write, member_color, next_in_cycle, right_click_menu, shade_color, tint_color,
    vs_member_color,
)
from cmuh_common.roster.ui.month_board import Day, Line, MonthBoard, Tag, day_card
from cmuh_common.ui_layout import ScrollArea, px, section


_SCOPE_TITLE = {"r": "R 排班", "vs": "VS 排班"}
_ORTOOLS_DEP = [("ortools==9.15.6755", "ortools")]
# [2026-07-24 UI] 閒置時狀態列＝操作提示（左鍵輪換/右鍵選單原本無處可發現）。
_IDLE_HINT = ("就緒｜圖例點一位＝筆刷,之後點格直接指派｜月曆格：左鍵輪換、"
              "右鍵指定/鎖定/請假/清空｜⚠＝該人當天請假")


class LeaveEditor(tk.Toplevel):
    """月曆點選式編輯請假/指定（mode="leave"/"must"）。點日期 toggle，確定即存。"""

    def __init__(self, master, service, scope, ym, mode, members=None):
        super().__init__(master)
        self.service = service
        self.scope = scope
        self.ym = ym
        self.mode = mode
        self.title(f"{'請假' if mode == 'leave' else '一定要值班'}編輯 · {ym}")
        self.resizable(False, False)
        self.transient(master)
        # members 可由呼叫端指定（PGY 當月人員 / Clerk 梯次成員）；否則抓 config
        self._members = (members if members is not None
                         else service.storage.load_config().get(f"{scope}_members")
                         or [])
        self._selected: set = set()
        self._buttons: dict = {}
        self._loaded_mid = None              # [RP3-20] 目前載入 _selected 的成員 id
        self._loaded_index = -1              # 載入的是下拉的第幾項(同代號可跨梯次重複)
        self._loaded_baseline: set = set()   # 載入當下的勾選(偵測切換時是否有變)

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="成員").pack(side="left")
        self._mvar = tk.StringVar()
        self._combo = ttk.Combobox(
            top, width=18, state="readonly", textvariable=self._mvar,
            values=[m.get("label") or f"{m.get('id')} {m.get('name', '')}".strip()
                    for m in self._members])
        self._combo.pack(side="left", padx=6)
        self._combo.bind("<<ComboboxSelected>>",
                         lambda _e: self._on_member_change())
        if self._members:
            self._combo.current(0)

        self._grid = ttk.Frame(self, padding=8)
        self._grid.pack()
        self._build_grid()

        btns = ttk.Frame(self, padding=8)
        btns.pack(fill="x")
        ttk.Button(btns, text="儲存", command=self._save).pack(side="right")
        ttk.Button(btns, text="取消", command=self.destroy).pack(side="right", padx=6)

        if self._members:
            self._load_member()
        self.grab_set()

    def _member_id(self):
        i = self._combo.current()
        return self._members[i].get("id") if 0 <= i < len(self._members) else None

    def _build_grid(self) -> None:
        for c, h in enumerate(WEEKDAY_HEADERS):
            ttk.Label(self._grid, text=h, width=4, anchor="center").grid(
                row=0, column=c, padx=1, pady=1)
        y, m = int(self.ym[:4]), int(self.ym[5:7])
        for r, week in enumerate(calendar_matrix(y, m), start=1):
            for c, d in enumerate(week):
                if d is None:
                    continue
                b = tk.Button(self._grid, text=str(d.day), width=4,
                              command=lambda dd=d: self._toggle(dd))
                b.grid(row=r, column=c, padx=1, pady=1)
                self._buttons[d] = b

    def _on_member_change(self) -> None:
        # [RP3-20] 切成員前先把上一位的未存變更落檔,否則切走即遺失。
        # ★[2026-08-02 補審] 落檔失敗就【不可以】把畫面切過去★
        #   原本 _commit_current() 一拋例外,_load_member() 就不會執行,而下拉已經
        #   顯示 B、格子與 _loaded_mid 卻還是 A。使用者以為在編輯 B,接下來勾的
        #   每一天都會寫進 A —— 兩邊都錯:A 被塞了不該有的假、B 一天也沒進去。
        #   請假直接餵給求解器,寫錯人＝該休的人被排班。
        if not self._commit_current():
            self._restore_combo()
            return
        self._load_member()

    def _restore_combo(self) -> None:
        """把成員下拉拉回【目前畫面實際載入的那一位】,恢復「看到的＝會被寫的」。
        ★用載入時的項次,不用代號★:Clerk 代號跨梯次重複(兩梯都有 3 號)。"""
        if 0 <= self._loaded_index < len(self._members):
            self._combo.current(self._loaded_index)

    def _allowed_days(self):
        """[2026-11-13 使用者] 目前成員可以點的日子;None = 整月都可以。
        Clerk 依梯次:只有該梯次上課的日子可點(代號跨梯次重複,點別梯的日子
        等於替別梯的同代號請假)。"""
        i = self._combo.current()
        if 0 <= i < len(self._members):
            days = self._members[i].get("days")
            return None if days is None else set(days)
        return None

    def _apply_day_state(self, d, button) -> bool:
        """按鈕可不可以點(不在梯次範圍 → 停用)。回傳是否可點。"""
        allowed = self._allowed_days()
        ok = allowed is None or d in allowed
        button.config(state="normal" if ok else "disabled")
        return ok

    def _commit_current(self) -> bool:
        """把目前載入成員的勾選落檔（僅在相對載入基準確有變動時才寫）。

        回傳是否可以繼續（沒東西要寫也算成功）；失敗已跳訊息。"""
        if self._loaded_mid is None or self._selected == self._loaded_baseline:
            return True
        label = "請假" if self.mode == "leave" else "指定值班"
        # ★送出的是「我加了這幾天、拿掉了這幾天」★(外審排班第 2 輪 P1-02):
        #   `_loaded_baseline` 是開窗/切換成員時載入的那一份 —— 整份勾選原封
        #   送回去的話,視窗開著的期間他機同步進來的請假會被靜默覆蓋,而請假
        #   直接餵給求解器:該休的人會被排班。
        base = set(self._loaded_baseline)
        if self.mode == "leave":
            def _do():
                self.service.set_leaves(self.scope, self.ym, self._loaded_mid,
                                        self._selected, baseline=base)
        else:
            def _do():
                self.service.set_must(self.scope, self.ym, self._loaded_mid,
                                      self._selected, baseline=base)
        if not guard_write(_do, title=f"{self._loaded_mid} 的{label}未儲存",
                           parent=self):
            return False
        self._loaded_baseline = set(self._selected)
        return True

    def _load_member(self) -> None:
        mid = self._member_id()
        if self.mode == "leave":                     # 請假：任一 scope 皆可
            self._selected = set(self.service.get_leaves(self.scope, self.ym, mid))
        else:                                        # 指定值班：僅 R/VS 有此概念
            ctx = self.service.build_context(self.scope, self.ym)
            self._selected = set(ctx.must_duty.get(mid) or set())
        self._loaded_mid = mid                       # [RP3-20] 記住載入者與基準
        self._loaded_index = self._combo.current()
        self._loaded_baseline = set(self._selected)
        self._refresh_buttons()

    def _toggle(self, d: date) -> None:
        allowed = self._allowed_days()
        if allowed is not None and d not in allowed:
            return
        if d in self._selected:
            self._selected.discard(d)
        else:
            self._selected.add(d)
        self._refresh_buttons()

    def _refresh_buttons(self) -> None:
        for d, b in self._buttons.items():
            on = d in self._selected
            self._apply_day_state(d, b)
            day_mark(b, 1 if on else 0)

    def _save(self) -> None:
        # [RP3-20] 存目前成員(含這次)的變更後關閉;先前切換過的成員已在切換時落檔。
        # 失敗不關窗——關掉等於告訴使用者「存好了」,而他其實可以重試或按取消。
        if not self._commit_current():
            return
        self.destroy()


class CalendarDutyTab(ttk.Frame):
    """[2026-07-23 使用者整合] R（一線值班）+ VS（三線值班）合併為單一分頁：
    同一份月曆每格同時顯示一線/三線值班者（各自可點選編輯），右側兩個結算面板。
    線別以色籤區分（一線紅系、三線藍系）。"""

    def __init__(self, master, service, app):
        super().__init__(master)
        self.service = service
        self.app = app
        self._finalized = False
        self._busy_flag = False
        self._toolbar: list = []
        # [2026-07-24 使用者] 筆刷：圖例點一位成員後,點月曆格即直接指派該人
        # （取代「左鍵輪換 N 次」）。None＝未選,維持原本輪換行為。
        self._brush: dict = {"r": None, "vs": None}
        self._legend_chips: dict = {}
        #: 畫面上每一格【顯示的】鎖定狀態(右鍵選單照它算目標狀態)。要在第一次重畫之前準備好。
        self._shown_locked: dict = {}

        self._build_toolbar()
        # 先放最下面這一列，內容放不下時才不會把它擠掉
        self._status = StatusBar(self)
        self._status.pack(fill="x", side="bottom")
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        side = ttk.Frame(body, width=px(self, 330))
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        self._legend_holder = ttk.Frame(left, padding=(4, 2, 4, 0))
        self._legend_holder.pack(fill="x")
        self._board = MonthBoard(left, self._on_press)
        self._board.pack(fill="both", expand=True, padx=px(self, 4))
        self._side = ScrollArea(side)
        self._side.pack(fill="both", expand=True, padx=(px(self, 10), px(self, 6)), pady=(0, px(self, 6)))
        self._build_side(self._side.body)

        self.refresh()
        self._status.set(_IDLE_HINT)     # [2026-07-24] 閒置時顯示操作提示

    # ── 版面 ─────────────────────────────────────────────────────────────
    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self, padding=(px(self, 8), px(self, 8), px(self, 8), px(self, 4)))
        bar.pack(fill="x")
        self._selector = MonthSelector(bar, self.app.ym, self._on_month_change)
        self._selector.pack(side="left")
        self._toolbar = []
        # 匯出不進 _toolbar/finalized 停用集：定案月仍可匯出（唯讀輸出、不改資料）
        ttk.Button(bar, text="匯出…", command=self._on_export).pack(side="right")
        self._final_var = tk.BooleanVar(value=False)
        self._final_chk = ttk.Checkbutton(bar, text="定案", variable=self._final_var, command=self._on_finalize)
        self._final_chk.pack(side="right", padx=px(self, 14))
        self._toolbar.append(self._final_chk)

        lines = ttk.Frame(self, padding=(px(self, 8), 0))
        lines.pack(fill="x")
        self._auto_btns: dict = {}
        self._clear_btns: dict = {}
        self._undo_btns: dict = {}
        self._report_btns: dict = {}
        self._resettle_btns: dict = {}
        # 每線一組操作鈕；復原見 undo.py
        for scope in ("r", "vs"):
            ttk.Label(lines, text=f"{scope.upper()} {LINE_CHIP[scope][2]}", style="Heading.TLabel").pack(
                side="left", padx=(0 if scope == "r" else px(self, 28), px(self, 8)))
            for kept, text, action in ((self._auto_btns, "自動排班", self._on_auto),
                                       (self._clear_btns, "清除未鎖定", self._on_clear_unlocked),
                                       (self._undo_btns, "復原…", self._on_undo),
                                       (self._report_btns, "報告", self._on_report),
                                       (self._resettle_btns, "重算帳本", self._on_resettle)):
                button = ttk.Button(lines, text=text, command=lambda s=scope, act=action: act(s))
                button.pack(side="left", padx=(0, px(self, 5)))
                kept[scope] = button
                self._toolbar.append(button)

    def _side_table(self, parent, title: str, columns, hint: str = "") -> ttk.Treeview:
        """右側的一張統計表；欄位是（代號, 標題, 寬）。"""
        section(parent, title, hint)
        tree = ttk.Treeview(parent, columns=[c[0] for c in columns], show="headings", height=1)
        for key, text, width in columns:
            tree.heading(key, text=text)
            tree.column(key, width=px(self, width), minwidth=px(self, 20), anchor="w" if key == "who" else "center")
        tree.pack(fill="x")
        return tree

    def _build_side(self, parent) -> None:
        section(parent, "警告", first=True)
        self._warnings = WarningList(parent)
        self._warnings.pack(fill="x")
        self._warns = self._warnings.list
        # [2026-07-23 整合] R（一線）與 VS（三線）各一張結算
        self._sum = {}
        for scope in ("r", "vs"):
            tree = self._side_table(parent, f"{scope.upper()} {LINE_CHIP[scope][2]}結算", (
                ("id", "代號", 52), ("m", "姓名", 66), ("wd", "平日", 44), ("we", "假日", 44),
                ("pt", "點", 38), ("bal", "帳本", 50)))
            # [2026-07-24 易讀性] 帳本結轉正負一眼分：負(欠班)紅、正綠、已離名單灰
            tree.tag_configure("neg", foreground=TALLY_NEG_FG)
            tree.tag_configure("pos", foreground=TALLY_POS_FG)
            tree.tag_configure("gone", foreground=TALLY_GONE_FG)
            self._sum[scope] = tree
        # [2026-07-13 使用者] 週六 R2/R3 切片累計次數（存在 biopsy.json）。
        # 此帳本＝跨月累計「次數」，與上方點數帳本(結轉)不同。
        self._bx = self._side_table(parent, "週六切片累計", (("who", "住院醫師", 200), ("cnt", "次數", 60)), "R2、R3 跨月的次數。")
        # [2026-10-19 使用者] R 一線年度週末(8 月～隔年 7 月;春節不計)。
        self._wk = self._side_table(parent, "R 年度週末", (
            ("who", "住院醫師", 118), ("now", "至今", 40), ("done", "含本月", 50), ("to", "至本月", 50),
            ("yr", "全年", 44)), "8 月到隔年 7 月，春節不計。")
        # [2026-11-24 使用者] 三線也統計;加入之前的月份不算
        # [2026-11-28 使用者] 跟「在輪期間的平均份」比:12 月才加入的人次數少,
        #   差額仍在 0 附近 → 看得出不是被少排。
        # 應值/差額與「含本月」同一段(算到本月底);「至今」只到今天
        self._wk_vs = self._side_table(parent, "VS 週末", (
            ("who", "主治醫師", 74), ("start", "開始", 36), ("now", "至今", 34), ("done", "含本月", 46),
            ("exp", "應值", 36), ("diff", "差額", 38), ("yr", "全年", 36)), "應值是在輪期間的平均份。")

    def _reload_biopsy_counts(self, ctx) -> None:
        """讀 biopsy.json 的累計次數，配 biopsy_pair（R 名單）認出 R2/R3 顯示。"""
        if not getattr(self, "_bx", None):
            return
        from cmuh_common.roster.cycle import biopsy_in_cycle
        from cmuh_common.roster.saturday_biopsy import biopsy_pair
        self._bx.delete(*self._bx.get_children())
        # [2026-10-19] 只顯示本週期(8 月起)的次數 —— 與排切片時用的同一個數。
        book = self.service.storage.load_biopsy()
        counts = biopsy_in_cycle(book, f"{ctx.year:04d}-{ctx.month:02d}")
        pair, _notes = biopsy_pair(ctx.members)
        if not pair:
            self._bx.insert("", "end", values=("（名單缺 R2/R3）", "—"))
            return
        for m in pair:
            who = (f"{m.id} {m.name}（{m.level}）" if m.name
                   else f"{m.id}（{m.level}）")
            self._bx.insert("", "end", values=(who, int(counts.get(m.id, 0))))

    def _reload_weekend_year(self, ctx, month: dict) -> None:
        """年度週末：至今已值／含本月班表／至本月目標／全年目標（service.weekend_year_summary）。

        [2026-11-28 使用者] 「至今」= 到今天為止實際值過的週末(只算週六日、春節不計);
        「含本月」= 再加上本月班表裡還沒到的週末;VS 的「應值/差額」與含本月同一段。"""
        tree = getattr(self, "_wk" if ctx.scope == "r" else "_wk_vs", None)
        if not tree:
            return
        from cmuh_common.roster.weekend_share import duty_map
        tree.delete(*tree.get_children())
        try:
            rows = self.service.weekend_year_summary(
                ctx, duty_map(month, ctx.scope), bool(month.get("finalized")))
        except Exception:  # noqa: BLE001 —— 顯示失敗不可擋住整個分頁
            logging.exception("[roster.ui] 年度週末統計失敗（略過）")
            rows = []
        for r in rows:
            level = f"（{r['level']}）" if ctx.scope == "r" else ""
            who = f"{r['id']} {r['name']}{level}" if r["name"] else f"{r['id']}{level}"
            if ctx.scope == "r":
                values = (who, r.get("so_far", ""), r["done"], r["to_date"], r["year"])
            else:
                start = r.get("start")
                values = (who, f"{int(start[5:7])} 月" if start else "—",
                          r.get("so_far", ""), r["done"], r.get("expected", ""),
                          f"{r['diff']:+.1f}" if "diff" in r else "", r["year"])
            tree.insert("", "end", values=values)

    # ── 資料 → 畫面 ──────────────────────────────────────────────────────
    def _member_map(self, scope: str) -> dict:
        cfg = self.service.storage.load_config()
        # [2026-07-24 使用者] R 亮色盤 / VS 深色盤（零重疊）→ 同格一線/三線不撞色
        pick = member_color if scope == "r" else vs_member_color
        out = {}
        for i, m in enumerate(cfg.get(f"{scope}_members") or []):
            mid = m.get("id")
            out[mid] = {"id": mid, "name": m.get("name") or mid,
                        "color": pick(i)}
        return out

    @staticmethod
    def _who_label(pid, info) -> str:
        """月曆格/切片列的顯示：代號＋姓名（姓名空或同代號時只顯示代號）。"""
        if not info:
            return str(pid) if pid else ""
        nm = info.get("name")
        return f"{pid} {nm}" if nm and nm != pid else str(pid)

    def refresh(self) -> None:
        """重畫整個分頁（月曆格＝一線+三線 + 兩個結算 + 警告 + 定案狀態）。"""
        # ★每次重畫前清掉上一輪的顯示狀態★:格子可能不再存在,留著舊值
        #   會讓右鍵選單照一個畫面上已經沒有的狀態算目標。
        self._shown_locked = {}
        ym = self.app.ym
        month = self.service.storage.load_month(ym)
        self._finalized = bool(month.get("finalized"))
        self._final_var.set(self._finalized)
        ctx_r = self.service.build_context("r", ym)
        ctx_vs = self.service.build_context("vs", ym)
        holidays = ctx_r.holidays          # 假日集合=年度指定表 r/vs 鍵聯集,兩者相同
        params = ctx_r.params
        members = {"r": self._member_map("r"), "vs": self._member_map("vs")}
        duty = {"r": month.get("r_duty") or {}, "vs": month.get("vs_duty") or {}}
        biopsy = month.get("saturday_biopsy") or {}
        # [RS-12] 「本週不切片」的哨兵集合 → 紫籤明示(與「還沒排到」區分)
        biopsy_skips = {iso for iso, mid in
                        (month.get("biopsy_override") or {}).items()
                        if mid == ""}
        # [2026-07-24] 請假表：格內 ⚠ 標記 + 右鍵選單標示（手動排班看得到限制）
        leaves = {"r": (ctx_r.leaves or {}), "vs": (ctx_vs.leaves or {})}
        ctxs = {"r": ctx_r, "vs": ctx_vs}
        tallies = {s: self._compute_tally(ctxs[s], duty[s], members[s])
                   for s in ("r", "vs")}
        # [codex R1] 設定頁刪除成員/改代號後會觸發本 refresh,但筆刷仍指著舊 id:
        # 圖例已無該籤(使用者看不到筆刷還開著),點格卻仍會寫入 —— 而 set_cell 不驗證
        # 成員是否存在 → 幽靈代號被塗進月曆甚至匯出。名單裡沒有就主動失效。
        dropped = False
        for s in ("r", "vs"):
            if self._brush[s] and self._brush[s] not in members[s]:
                self._brush[s] = None
                dropped = True
        # [codex R2] 筆刷失效【必須同步更新狀態列】:否則圖例已無選中籤、狀態列卻還寫
        # 著「筆刷:R B」,使用者照著提示點格 → 變成輪換、寫進非預期的人。求解/匯出中
        # 不覆蓋(那時狀態列是進度訊息)。
        if dropped and not self._busy_flag:
            self._status.set(self._idle_status())
        self._build_legend(members, tallies)

        self._board.show([[d and self._day(d, duty, holidays, params, members, biopsy, week_colors=ctx_r.week_colors,
                                           leaves=leaves, biopsy_skips=biopsy_skips) for d in week]
                          for week in calendar_matrix(int(ym[:4]), int(ym[5:7]))], active=not self._finalized)
        for s in ("r", "vs"):
            self._refresh_side(ctxs[s], members[s], self._sum[s], tallies[s])
        self._reload_biopsy_counts(ctx_r)
        for s in ("r", "vs"):
            self._reload_weekend_year(ctxs[s], month)
        for tree in (*self._sum.values(), self._bx, self._wk, self._wk_vs):
            fit_rows(tree)
        self._refresh_warnings()
        self._side.follow_wheel()
        self._apply_finalized_state()

    @staticmethod
    def _compute_tally(ctx, duty, members) -> dict:
        """由目前格子即時統計每人平日/假日/點數（圖例與結算面板共用同一份）。

        [RS-02/RF-11] 已離目前名單的值班者也用 setdefault 納入,否則月曆排得出人、
        結算卻整列消失、數字對不上。[RS-02] 平日的國定假日算「假日班」。"""
        tally = {mid: {"wd": 0, "we": 0, "pt": 0} for mid in members}
        for iso, cell in duty.items():
            p = (cell or {}).get("person")
            if not p:
                continue
            try:
                d = date.fromisoformat(iso)
            except (ValueError, TypeError):
                continue
            t = tally.setdefault(p, {"wd": 0, "we": 0, "pt": 0})
            if is_weekend(d) or d in ctx.holidays:
                t["we"] += 1
            else:
                t["wd"] += 1
            t["pt"] += day_point(d, ctx.holidays, ctx.params)
        return tally

    def _build_legend(self, members, tallies) -> None:
        """[2026-07-24 使用者] 月曆上方成員圖例：色塊＋代號姓名＋平日/假日次數。
        點一位＝設為「筆刷」,之後點月曆格即直接指派該人（免左鍵輪換 N 次）；
        再點一次同一位＝取消筆刷。定案月不顯示（唯讀,無從編輯）。"""
        for w in self._legend_holder.winfo_children():
            w.destroy()
        self._legend_chips = {}
        if self._finalized:
            return
        for scope in ("r", "vs"):
            info_map = members[scope]
            if not info_map:
                continue
            chip_bg, chip_fg, line = LINE_CHIP[scope]
            row = ttk.Frame(self._legend_holder)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=line, bg=chip_bg, fg=chip_fg, padx=4,
                     font=(OVR_FONT, 8, "bold")).pack(side="left")
            for mid, info in info_map.items():
                t = tallies[scope].get(mid) or {"wd": 0, "we": 0}
                base = info["color"]
                # 一線實心/三線淡底——與月曆格內同一套結構性區分,圖例才對得上格子
                if scope == "r":
                    pbg, pfg = base, fg_for(base)
                else:
                    pbg, pfg = tint_color(base), shade_color(base)
                active = (self._brush[scope] == mid)
                chip = tk.Label(
                    row, text=f"{self._who_label(mid, info)} {t['wd']}/{t['we']}",
                    bg=pbg, fg=pfg, padx=5, pady=1, cursor="hand2",
                    highlightthickness=2,
                    highlightbackground=(BRUSH_ACTIVE_BORDER if active
                                         else BRUSH_IDLE_BORDER),
                    font=(OVR_FONT, 9, "bold" if active else "normal"))
                chip.pack(side="left", padx=2)
                chip.bind("<Button-1>",
                          lambda _e, s=scope, mm=mid: self._on_brush_pick(s, mm))
                self._legend_chips[(scope, mid)] = chip
            tk.Label(row, text="（點成員＝筆刷；數字＝平日/假日）",
                     fg=theme.MUTED, font=(OVR_FONT, 8)).pack(side="left", padx=6)

    def _on_brush_pick(self, scope: str, mid) -> None:
        """圖例點選 → 設/取消筆刷。設定後點月曆格即指派該人（不再輪換）。"""
        if self._finalized or self._busy_flag:
            return
        self._brush[scope] = None if self._brush[scope] == mid else mid
        self.refresh()
        self._status.set(self._idle_status())

    def _idle_status(self) -> str:
        """閒置狀態列：有筆刷時顯示筆刷提示（否則一般操作提示）。
        求解/匯出結束後回到這裡,才不會把仍生效的筆刷狀態洗掉造成誤解。"""
        parts = []
        for scope in ("r", "vs"):
            mid = self._brush.get(scope)
            if not mid:
                continue
            _bg, _fg, line = LINE_CHIP[scope]
            info = self._member_map(scope).get(mid)
            parts.append(f"{line} {self._who_label(mid, info)}")
        if parts:
            return ("筆刷：" + "、".join(parts)
                    + "｜點月曆格＝直接指派（點已是該人的格＝清空）；"
                      "再點一次圖例取消筆刷")
        return _IDLE_HINT

    def _day(self, d: date, duty: dict, holidays, params, members: dict, biopsy: dict, week_colors, leaves: dict,
             biopsy_skips) -> Day:
        """[2026-07-23 整合] 一天的格子：一線(R)、三線(VS)各一列，週六多一列切片。
        [2026-07-24 易讀性] 一線實心、三線淡底，即使色相接近也分得出來；週六標題加粉週/綠週
        （ColorRule 的週色,「連續兩週末同色須換人」在月曆上看得懂）。"""
        iso = d.isoformat()
        week = WEEK_COLOR_CHIP.get((week_colors or {}).get(week_key(d), "")) if d.weekday() == 5 else None
        lines = []
        for scope in ("r", "vs"):
            cell = duty[scope].get(iso) or {}
            pid, locked = str(cell.get("person") or ""), bool(cell.get("locked"))
            # ★記下【畫面上這一格顯示的】鎖定狀態★(外審排班 RS-8 第 2 輪 P2):
            #   右鍵選單的動作要照使用者【看到的】去算目標狀態;在按下去的
            #   當下再讀一次磁碟,就又變回「對他看不到的最新值取反」——
            #   他機剛鎖起來時,按「鎖定」照樣把它解開。
            self._shown_locked[(iso, scope)] = locked
            info = members[scope].get(pid)
            fill, ink, line = LINE_CHIP[scope]
            text, name_fill, name_ink = "—", "", EMPTY_FG
            if pid:
                base = info["color"] if info else "#9E9E9E"
                name_fill, name_ink = (base, fg_for(base)) if scope == "r" else (tint_color(base), shade_color(base))
                # [2026-07-24] 當天請假 → ⚠：手動指派或筆刷點錯時當場看得見
                on_leave = d in (leaves.get(scope, {}).get(pid) or ())
                text = self._who_label(pid, info) + (f" {LEAVE_MARK}" if on_leave else "")
            lines.append(Line(Tag(line, fill, ink), text + (" 🔒" if locked else ""), name_ink, name_fill, hit=scope))
        if d.weekday() == 5:
            # [2026-07-27 使用者] 週六一律有這一列（還沒排顯示「—」），右鍵可以指定人選。
            # [RS-12] "" 哨兵＝這週指定不切片 → 要寫出來,不能只顯示「—」。
            cell = biopsy.get(iso) or {}
            who = str(cell.get("person") or "")
            text = ("不切片　📌" if iso in biopsy_skips
                    else (self._who_label(who, members["r"].get(who)) if who else "—")
                    + ("　📌" if cell.get("reason") == "手動指定" else ""))
            fill, ink = OVR_STYLE["biopsy"]
            lines.append(Line(Tag("切片", fill, ink), text, theme.INK if who else theme.MUTED, hit="biopsy"))
        return day_card(d, d in holidays, d == date.today(), note=f"{day_point(d, holidays, params)}點",
                        tag=Tag(week[2], week[0], week[1]) if week else None, lines=tuple(lines))

    def _on_press(self, event, d: date, hit: str) -> None:
        """月曆被點到：左鍵改人、右鍵開選單；切片那一列只有右鍵。"""
        if hit == "biopsy":
            if event.num == 3:
                self._on_biopsy_right(event, d)
        elif hit:
            if event.num == 3:
                self._on_cell_right(event, d, hit)
            else:
                self._on_cell_left(d, hit)

    def _refresh_warnings(self) -> None:
        """兩線警告合併顯示（[R]/[VS] 前綴）。
        [2026-07-24 易讀性] 逐列依嚴重度上色（error 紅/warn 橘/info 灰）——
        原本整面黑字,掃不出哪列是真擋排班的錯。"""
        mark = {"error": "✗", "warn": "⚠", "info": "・"}
        self._warnings.fill([(f"[{scope.upper()}]{mark.get(ck.severity, '?')} {ck.msg}",
                              WARN_SEVERITY_FG.get(ck.severity, theme.INK))
                             for scope in ("r", "vs")
                             for ck in self.service.quick_validate(scope, self.app.ym)], "（無）")

    def _refresh_side(self, ctx, members, tree, tally) -> None:
        """結算面板（統計由 _compute_tally 預先算好,與上方圖例同一份數字）。
        [2026-07-24 易讀性] 帳本結轉依正負上色（負＝欠班紅、正＝綠）、已離名單灰。"""
        tree.delete(*tree.get_children())
        for mid, t in tally.items():
            if mid in members:
                name = members[mid]["name"]
                bal_val = float(ctx.ledger.get(mid, 0.0))
                bal = f"{bal_val:+.1f}"
                tag = ("neg" if bal_val < 0 else "pos" if bal_val > 0 else "")
            else:                      # 已離名單:代號欄仍顯示 id、帳本欄不適用
                name = "（已離名單）"
                bal, tag = "—", "gone"
            tree.insert("", "end", tags=((tag,) if tag else ()),
                        values=(mid, name, t["wd"], t["we"], t["pt"], bal))

    # ── 互動：手動改格 ───────────────────────────────────────────────────
    def _on_month_change(self, ym) -> None:
        self.app.ym = ym
        self.refresh()

    def on_shown(self) -> None:
        """由 app 在切到本分頁時呼叫：同步共用月份並重畫。"""
        if self._selector.ym != self.app.ym:
            self._selector.set_ym(self.app.ym)
        self.refresh()

    def _member_ids(self, scope: str) -> list:
        return list(self._member_map(scope).keys())

    def _on_cell_left(self, d: date, scope: str) -> None:
        if self._finalized or self._busy_flag:       # RF-17：求解中不得手排
            return
        duty = (self.service.storage.load_month(self.app.ym)
                .get(f"{scope}_duty") or {})
        cur = (duty.get(d.isoformat()) or {}).get("person")
        brush = self._brush.get(scope)
        # [codex R1] 第二道:設定頁的變更若在上次 refresh 之後才到(改名/刪除),
        # 這裡再驗一次才寫入,絕不把不在名單的代號塗進月曆。
        # [codex R2] 且【中止本次點擊】——使用者的手勢意思是「塗上那個人」,那個人已
        # 不存在時把它改判成輪換,等於替他寫進一個沒打算選的人。清掉筆刷、更新提示,
        # 讓下一次點擊是使用者在知情下做的決定。
        if brush and brush not in self._member_map(scope):
            self._brush[scope] = None
            self.refresh()
            self._status.set(self._idle_status())
            return
        if brush:
            # [2026-07-24 筆刷] 已選成員 → 直接指派；點「已是該人」的格＝清空
            # （同一手勢可塗可擦,不必為了清空改用右鍵）。
            nxt = None if cur == brush else brush
        else:
            nxt = next_in_cycle(cur, self._member_ids(scope))
        guard_write(lambda: self.service.set_cell(scope, self.app.ym, d, nxt),
                    title="改格", parent=self)
        self.refresh()          # 失敗也重畫:讓畫面回到磁碟上的真實內容

    def _on_cell_right(self, event, d: date, scope: str) -> None:
        if self._finalized or self._busy_flag:       # RF-17：求解中不得開右鍵選單
            return
        _bg, _fg, line = LINE_CHIP[scope]
        menu = right_click_menu(self)
        pick = tk.Menu(menu, tearoff=0)
        # [2026-07-24 易讀性] 選單直接帶「目前值班者 ✓ / 本月平日+假日次數 / 當天請假」,
        # 免翻右側面板就能判斷該指派誰（挑人本來就是看誰班少、誰沒請假）。
        month = self.service.storage.load_month(self.app.ym)
        duty_map = month.get(f"{scope}_duty") or {}
        cur = (duty_map.get(d.isoformat()) or {}).get("person")
        try:
            ctx = self.service.build_context(scope, self.app.ym)
            members = self._member_map(scope)
            tally = self._compute_tally(ctx, duty_map, members)
            leaves = ctx.leaves or {}
        except Exception:               # 讀取失敗 → 退回純名單選單（不擋編輯）
            logging.debug("[roster.ui] 右鍵選單統計讀取失敗", exc_info=True)
            members, tally, leaves = self._member_map(scope), {}, {}
        for mid, info in members.items():
            t = tally.get(mid) or {"wd": 0, "we": 0}
            on_leave = d in (leaves.get(mid) or ())
            pick.add_command(
                label=("✓ " if mid == cur else "　")
                      + f"{mid} {info['name']}　平{t['wd']}/假{t['we']}"
                      + (f"　{LEAVE_MARK}當天請假" if on_leave else ""),
                command=lambda mm=mid: self._set_cell_and_refresh(d, mm, scope))
        menu.add_cascade(label=f"指定{line}人選", menu=pick)
        shown = bool(self._shown_locked.get((d.isoformat(), scope)))
        menu.add_command(label=f"{'解鎖' if shown else '鎖定'}{line} 🔒",
                         command=lambda: self._set_lock(d, scope, not shown))
        menu.add_separator()
        menu.add_command(label=f"{line}請假…",
                         command=lambda: self._open_leave_editor("leave", scope))
        menu.add_command(label=f"{line}指定值班…",
                         command=lambda: self._open_leave_editor("must", scope))
        menu.add_separator()
        menu.add_command(label=f"清空{line}此格",
                         command=lambda: self._set_cell_and_refresh(d, None,
                                                                    scope))
        menu.tk_popup(event.x_root, event.y_root)

    def _on_biopsy_right(self, event, d: date) -> None:
        """[2026-07-27 使用者] 週六切片右鍵：強制指定人選 / 改回自動。
        候選只列本月 R2/R3（切片本來就只由這兩級輪），選單帶 ✓目前、累計次數、
        當天請假標記。指定會存進月檔並在之後所有重排中沿用。"""
        if self._finalized or self._busy_flag:
            return
        from cmuh_common.roster.saturday_biopsy import biopsy_pair
        try:
            ctx = self.service.build_context("r", self.app.ym)
            pair, _notes = biopsy_pair(ctx.members)
            counts = (self.service.storage.load_biopsy().get("counts") or {})
            leaves = ctx.leaves or {}
        except Exception:
            logging.debug("[roster.ui] 切片右鍵選單讀取失敗", exc_info=True)
            pair, counts, leaves = [], {}, {}
        month = self.service.storage.load_month(self.app.ym)
        cell = (month.get("saturday_biopsy") or {}).get(d.isoformat()) or {}
        cur = cell.get("person")
        pinned = (month.get("biopsy_override") or {}).get(d.isoformat())
        menu = right_click_menu(self)
        if pair:
            pick = tk.Menu(menu, tearoff=0)
            for mm in pair:
                on_leave = d in (leaves.get(mm.id) or ())
                pick.add_command(
                    label=("✓ " if mm.id == cur else "　")
                          + f"{mm.id} {mm.name or mm.id}"
                          + f"　累計{int(counts.get(mm.id, 0))}"
                          + (f"　{LEAVE_MARK}當天請假" if on_leave else ""),
                    command=lambda mid=mm.id: self._set_biopsy(d, mid))
            menu.add_cascade(label="指定切片人選", menu=pick)
        else:
            menu.add_command(label="（本月無 R2/R3，無法指定）", state="disabled")
        # [2026-08-20 使用者] 不是每個週六早上都要切片 → 可指定「本週不切片」
        #   (存 "" 哨兵:不排人、不累計次數、不影響輪替)。
        menu.add_command(label=("✓ " if pinned == "" else "　") + "本週不切片",
                         command=lambda: self._set_biopsy(d, ""))
        # ★"" 也是有效的指定★:用 truthiness 判會讓「不切片」狀態下這個
        #   選項變灰,使用者就改不回自動了。
        menu.add_command(label="改回自動排（清除指定）",
                         command=lambda: self._set_biopsy(d, None),
                         state=("normal" if pinned is not None else "disabled"))
        menu.tk_popup(event.x_root, event.y_root)

    def _set_biopsy(self, d, mid) -> None:
        try:
            self.service.set_biopsy_person(self.app.ym, d, mid)
        except Exception as e:                                  # noqa: BLE001
            logging.exception("[roster.ui] 指定週六切片失敗")
            messagebox.showwarning("指定切片", f"未能寫入：\n{e}")
        self.refresh()

    def _set_cell_and_refresh(self, d, mid, scope) -> None:
        guard_write(lambda: self.service.set_cell(scope, self.app.ym, d, mid),
                    title="改格", parent=self)
        self.refresh()

    def _set_lock(self, d, scope, want: bool) -> None:
        """★送「想要的狀態」★(外審排班第 2 輪 P2-02):`want` 由呼叫端依
        【畫面上顯示的】狀態算好 —— 在這裡再讀一次磁碟取反的話,等於把同一個
        缺陷往上搬一層:他機剛鎖起來時,使用者按「鎖定」照樣把它解開。"""
        guard_write(lambda: self.service.set_lock(scope, self.app.ym, d,
                                                  bool(want)),
                    title="鎖定" if want else "解鎖", parent=self)
        self.refresh()

    def _open_leave_editor(self, mode, scope) -> None:
        ed = LeaveEditor(self, self.service, scope, self.app.ym, mode)
        self.wait_window(ed)
        self.refresh()

    # ── 自動排班（threaded）──────────────────────────────────────────────
    def _busy(self, text) -> None:
        self._busy_flag = True
        self._status.set(text)
        self._selector.set_enabled(False)        # RF-05：求解中鎖住月份切換
        for w in self._toolbar:
            w.config(state="disabled")

    def _unbusy(self) -> None:
        # RF-16：無條件恢復再套定案狀態——否則求解結束時若停在已定案月，「報告」鈕與
        # 「定案」勾選會被永久停用（切回未定案月也救不回）。
        self._busy_flag = False
        self._status.set(self._idle_status())
        self._selector.set_enabled(True)
        for w in self._toolbar:
            w.config(state="normal")
        self._apply_finalized_state()

    def _on_auto(self, scope: str) -> None:
        if self._finalized or self._busy_flag:
            return
        ym = self.app.ym                             # RF-05：捕捉觸發當下的月份
        try:
            import ortools  # noqa: F401
        except ImportError:
            if not messagebox.askyesno(
                    "需要安裝排班引擎",
                    "首次使用自動排班需下載 Google OR-Tools（約 30MB）。現在安裝？"):
                return
            self._install_then_solve(ym, scope)
            return
        self._start_solve(ym=ym, scope=scope)

    def _install_then_solve(self, ym, scope) -> None:
        self._busy("安裝排班引擎中（首次約需 1-2 分鐘）…")

        def work():
            err = ""
            # 同匯出：ensure_dependencies 取消/失敗會 SystemExit，需一併攔截，
            # 否則 _after_install 不排程，UI 卡在「安裝中…」。
            try:
                ensure_dependencies(_ORTOOLS_DEP)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                err = str(e) or "已取消或安裝失敗"
            self.after(0, lambda: self._after_install(err, ym, scope))
        threading.Thread(target=work, name="ortools-install", daemon=True).start()

    def _after_install(self, err, ym, scope) -> None:
        if err:
            self._unbusy()
            messagebox.showerror(
                "安裝失敗",
                f"排班引擎安裝失敗，請檢查網路後重試。\n詳見 dependency_install.log\n{err}")
            return
        self._start_solve(ym=ym, scope=scope)

    def _start_solve(self, allow_disable_color=False, ym=None,
                     scope: str = "r", allow_relax=()) -> None:
        self._busy(f"{_SCOPE_TITLE[scope]} 排班中…")
        ym = ym or self.app.ym                        # RF-05：一路帶著求解目標月

        def work():
            try:
                # [RS-32] 自動排班只排【明天起】:真時鐘只在 UI 進入。
                res = self.service.run_solve(
                    scope, ym, allow_disable_color=allow_disable_color,
                    today=date.today(), allow_relax=tuple(allow_relax))
                self.after(0, lambda: self._on_solved(res, ym, scope))
            except Exception as e:  # noqa: BLE001
                logging.exception("[roster.ui] 求解例外")
                self.after(0, lambda exc=e: self._on_solve_error(exc))
        threading.Thread(target=work, name="roster-solve", daemon=True).start()

    def _on_solve_error(self, exc) -> None:
        self._unbusy()
        messagebox.showerror("排班失敗", f"求解時發生錯誤：\n{exc}")

    def _on_solved(self, res, ym, scope) -> None:
        self._unbusy()
        # RF-05：求解期間若月份已被切走，結果屬「別的月」→ 一律捨棄不套用/不預覽，
        # 避免 need_confirm_color 對切換後的月份放寬重解、或預覽混搭錯月內容。
        if ym != self.app.ym:
            messagebox.showinfo(
                "排班結果已捨棄",
                f"求解期間月份已由 {ym} 切至 {self.app.ym}，結果未套用，"
                f"請切回 {ym} 重新排班。")
            return
        if res.status == "ok":
            self._preview_and_accept(res, ym, scope)
        elif res.status in ("need_confirm_color", "need_confirm_relax"):
            # ★[2026-10-19 使用者] 放寬一律要你按確認才放行★(9–11 班、每月
            #   1–2 個週末、色塊連週)。按「否」就不排,班表維持原狀。
            if messagebox.askyesno(
                    "需要放寬規則才能排出班表",
                    "\n".join(res.diagnosis) + "\n\n是否同意放寬並重新排班？"):
                self._start_solve(ym=ym, scope=scope,
                                  allow_relax=tuple(res.relax_proposal))
        else:   # precheck_failed / infeasible / error
            self._show_report_text(
                self.service.render_report(scope, ym, res),
                title=f"{_SCOPE_TITLE[scope]}（{res.status}）")

    def _preview_and_accept(self, res, ym, scope) -> None:
        text = self.service.render_report(scope, ym, res)
        win = tk.Toplevel(self)
        win.title(f"排班預覽 · {_SCOPE_TITLE[scope]} · {ym}")
        win.transient(self)
        txt = tk.Text(win, wrap="none", width=64, height=28,
                      font=("Consolas", 10))
        txt.insert("1.0", text)
        txt.config(state="disabled")
        txt.pack(fill="both", expand=True, padx=6, pady=6)
        bar = ttk.Frame(win)
        bar.pack(fill="x", pady=(0, 6))

        def apply():
            try:
                # [RS-32] 套用當下的 today:跨日才按套用 → 指紋不符 → 重排。
                self.service.accept_solution(scope, ym, res,
                                             today=date.today())
            except ValueError as e:
                messagebox.showwarning("結果已過期", str(e), parent=win)
                win.destroy()
                return
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("套用失敗", str(e), parent=win)
                return
            win.destroy()
            self.refresh()
        ttk.Button(bar, text="套用", command=apply).pack(side="right", padx=6)
        ttk.Button(bar, text="取消", command=win.destroy).pack(side="right")
        win.grab_set()

    # ── 其他工具鈕 ───────────────────────────────────────────────────────
    def _on_clear_unlocked(self, scope: str) -> None:
        if self._finalized or self._busy_flag:       # RF-17：求解中不得清除
            return
        if not messagebox.askyesno(
                "清除未鎖定",
                f"清除 {_SCOPE_TITLE[scope]} 所有未鎖定的排班格？"):
            return
        # RF-20：一次 load/save（非逐格 set_cell → 免 N 次驗證/git commit、UI 不凍結），
        # 並清掉舊決策報告（清除後與 report 不符 → 誤導）。
        try:
            self.service.clear_unlocked(scope, self.app.ym)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("清除失敗", str(e))
            return
        self.refresh()

    def _on_undo(self, scope: str) -> None:
        if self._finalized or self._busy_flag:       # 求解中不得復原
            return
        from .undo_dialog import UndoDialog
        try:
            dlg = UndoDialog(self, self.service, scope, self.app.ym,
                             title=_SCOPE_TITLE[scope])
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("復原排班", str(e))
            return
        self.wait_window(dlg)
        if dlg.restored:
            self.refresh()

    def _on_export(self) -> None:
        """匯出整月班表（R+VS）。副檔名決定 Excel/Word；重依賴 lazy 安裝。"""
        from cmuh_common.roster.export_common import default_filename
        # ★見 day_tab 的同一段★(外審 2026-08-22 P1-02):來源 fail-closed 之後
        #   要有人話提示,不然只剩一個 Tk traceback。
        try:
            data = self.service.build_export(self.app.ym)
        except Exception as e:  # noqa: BLE001
            logging.exception("[roster.ui] 匯出:讀取排班資料失敗")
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
        if ext not in (".xlsx", ".docx"):        # 只認這兩種，免寫出錯副檔名的檔
            messagebox.showerror(
                "不支援的格式",
                f"僅支援 Excel(.xlsx) 或 Word(.docx)，收到：{ext or '（無副檔名）'}")
            return
        dep = ([("openpyxl", "openpyxl")] if ext == ".xlsx"
               else [("python-docx", "docx")])
        self._status.set("匯出中…")

        def work():
            err = ""
            # ensure_dependencies 取消/失敗會 sys.exit(1)→SystemExit（非 Exception 子類），
            # 必須一併攔截，否則 _after_export 不會被排程，UI 卡在「匯出中…」。
            try:
                ensure_dependencies(dep)
                if ext == ".xlsx":
                    from cmuh_common.roster import export_xlsx
                    export_xlsx.export(path, data)
                else:
                    from cmuh_common.roster import export_docx
                    export_docx.export(path, data)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                logging.exception("[roster.ui] 匯出失敗")
                err = str(e) or "已取消或安裝失敗"
            self.after(0, lambda: self._after_export(path, err))
        threading.Thread(target=work, name="roster-export", daemon=True).start()

    def _after_export(self, path, err) -> None:
        self._status.set(self._idle_status())
        if err:
            messagebox.showerror("匯出失敗", f"匯出時發生錯誤：\n{err}")
        else:
            messagebox.showinfo("匯出完成", f"已匯出：\n{path}")

    def _on_resettle(self, scope: str) -> None:
        """以目前（含手動換班）排班重算帳本結轉，並刷新結算面板。"""
        if self._finalized or self._busy_flag:      # 求解中不得動帳本（避免據舊帳本套用）
            return
        try:
            self.service.resettle_from_duty(scope, self.app.ym)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("重算帳本失敗", str(e))
            return
        self.refresh()
        messagebox.showinfo("重算帳本",
                            f"已依目前 {_SCOPE_TITLE[scope]} 排班重算帳本結轉。")

    def _on_report(self, scope: str) -> None:
        # ★Accept 之後手改過班的話,這份報告講的是舊班表★ → 服務層會在最前面
        #   標明它與現況的關係(外審 2026-08-22 P1-03)。
        text = (self.service.report_for_display(scope, self.app.ym)
                or "（本月尚未排班，無報告）")
        self._show_report_text(text, title=f"{_SCOPE_TITLE[scope]} 決策報告")

    def _show_report_text(self, text, title) -> None:
        win = tk.Toplevel(self)
        win.title(title)
        win.transient(self)
        t = tk.Text(win, wrap="none", width=64, height=30,
                    font=("Consolas", 10))
        t.insert("1.0", text)
        t.config(state="disabled")
        t.pack(fill="both", expand=True, padx=6, pady=6)
        ttk.Button(win, text="關閉", command=win.destroy).pack(pady=(0, 6))

    def _on_finalize(self) -> None:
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
        self.refresh()
        if on:                              # 定案 → 背景輸出 PDF 留底
            archive_finalize_pdf_async(self, self.service, self.app.ym,
                                       sections)

    def _apply_finalized_state(self) -> None:
        # RF-17：求解中（_busy_flag）也要保持停用——refresh（切月/切分頁/設定變更）
        # 會走到這裡，若只看 _finalized 會把編輯鈕在求解中重新啟用。
        # RF-16：報告鈕/定案勾選【不在此停用】——已定案月仍可看報告、可解除定案。
        state = "disabled" if (self._finalized or self._busy_flag) else "normal"
        for scope in ("r", "vs"):
            for w in (self._auto_btns[scope], self._clear_btns[scope],
                      self._undo_btns[scope], self._resettle_btns[scope]):
                w.config(state=state)
