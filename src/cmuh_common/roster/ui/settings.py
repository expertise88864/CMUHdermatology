# -*- coding: utf-8 -*-
"""設定分頁：R/VS 名單、年度國定假日指定表、參數、手動週色、帳本檢視。

每一區塊變更即存檔（save_config / save_holiday_duty / save_week_colors /
save_ledger），並呼叫 on_changed() 通知排班分頁重載（名單/配色可能變）。
"""
from __future__ import annotations

import logging
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import messagebox, ttk

from cmuh_common.roster.weekend_share import (
    CONFIG_KEY as WEEKEND_CONFIG_KEY, DEFAULT_WEIGHTS as WEEKEND_DEFAULT_WEIGHTS,
    level_weights as weekend_level_weights,
)
from cmuh_common.roster.calendar_colors import week_colors_for_year
from cmuh_common.roster.ledger import reset_member, sync_members
from cmuh_common.roster.model import month_dates, week_key
from cmuh_common.roster.storage import StaleRosterDataError
from cmuh_common.roster.ui.common import fit_rows, guard_write
from cmuh_common.roster.ui.training_settings import TrainingSettings
from cmuh_common.roster.ui.vs_weekday_settings import VsWeekdaySettings
from cmuh_common.ui_layout import SidePages, px

_WD_CHOICES = ("無", "一", "二", "三", "四", "五", "六", "日")   # index-1 = weekday


def _member_weekdays(mem: dict) -> list:
    """成員的值班星期(0=週一);與 `Member.from_dict` 同一套解讀,壞值當沒設。"""
    raw = mem.get("fixed_weekdays")
    days = sorted({v for v in (raw if isinstance(raw, list) else ())
                   if type(v) is int and 0 <= v <= 4})
    if days:
        return days
    one = mem.get("fixed_weekday")
    return [one] if type(one) is int and 0 <= one <= 6 else []


def _field_changed(new, old) -> bool:
    """成員欄位是否真的被使用者改動過。

    對話框對「沒填」一律回空字串（級職）或 None（固定值班），而原紀錄可能根本
    沒有那個鍵 → 兩邊都視為「沒填」，不可算成一次變更（否則每次按確定都會塞
    `level: ""` 這種空欄位進去）。
    """
    if new in ("", None, []) and old in ("", None, []):
        return False
    return new != old


class _MemberDialog(tk.Toplevel):
    """新增/編輯成員。回填 self.result（dict）或 None（取消）。"""

    def __init__(self, master, title, initial: dict, with_level, with_wd,
                 id_locked: bool):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.transient(master)
        self.result = None
        pad = {"padx": 8, "pady": 4}
        row = 0
        ttk.Label(self, text="代號/ID").grid(row=row, column=0, sticky="e", **pad)
        self._id = ttk.Entry(self, width=18)
        self._id.insert(0, initial.get("id", ""))
        if id_locked:
            self._id.config(state="disabled")
        self._id.grid(row=row, column=1, sticky="w", **pad)
        row += 1
        ttk.Label(self, text="姓名").grid(row=row, column=0, sticky="e", **pad)
        self._name = ttk.Entry(self, width=18)
        self._name.insert(0, initial.get("name", ""))
        self._name.grid(row=row, column=1, sticky="w", **pad)
        row += 1
        self._level = None
        if with_level:
            ttk.Label(self, text="級職").grid(row=row, column=0, sticky="e", **pad)
            self._level = ttk.Combobox(self, width=15, state="readonly",
                                       values=("", "R1", "R2", "R3", "R4"))
            self._level.set(initial.get("level", ""))
            self._level.grid(row=row, column=1, sticky="w", **pad)
            row += 1
        self._wd = None
        if with_wd:
            ttk.Label(self, text="固定值班").grid(row=row, column=0, sticky="e", **pad)
            # [2026-11-24 使用者] 可複選:一天＝固定(必排),兩天以上＝盡量排他
            self._wd = {}
            chosen = _member_weekdays(initial)
            box = ttk.Frame(self)
            box.grid(row=row, column=1, sticky="w", padx=8, pady=4)
            # 舊設定可能選過六／日(本來就不生效):照樣列出,沒動就原樣保留
            for i in sorted({0, 1, 2, 3, 4, *chosen}):
                self._wd[i] = tk.BooleanVar(self, value=i in chosen)
                ttk.Checkbutton(box, text="一二三四五六日"[i],
                                variable=self._wd[i],
                                command=lambda k=i: self._on_weekday(k)).pack(side="left")
            row += 1
            ttk.Label(self, style="Note.TLabel", justify="left", text=(
                "勾一天：固定由此人值班。\n勾兩天以上：盡量由此人值班，點數平衡與其他"
                "規則優先，\n點數不夠才安排其他天；可能連值 4、5 天，\n"
                "班數上限至少放寬到 12（設定的上限更高則照設定）。")).grid(
                    row=row, column=0, columnspan=2, sticky="w", padx=8, pady=4)
            row += 1
        btns = ttk.Frame(self)
        btns.grid(row=row, column=0, columnspan=2, pady=8)
        ttk.Button(btns, text="確定", style="Primary.TButton", command=self._ok).pack(side="left", padx=6)
        ttk.Button(btns, text="取消", command=self.destroy).pack(side="left", padx=6)
        self._id.focus_set() if not id_locked else self._name.focus_set()
        self.grab_set()
        self.wait_window(self)

    def _on_weekday(self, i: int) -> None:
        """平日與舊的六／日不並存:勾了一邊就取消另一邊,畫面與存檔一致。"""
        if self._wd and self._wd[i].get():
            for k, var in self._wd.items():
                if (k > 4) != (i > 4):
                    var.set(False)

    def _ok(self) -> None:
        mid = self._id.get().strip()
        name = self._name.get().strip()
        if not mid:
            messagebox.showwarning("欄位不完整", "代號/ID 不可空白", parent=self)
            return
        out: dict = {"id": mid, "name": name}
        if self._level is not None:
            out["level"] = self._level.get().strip()
        if self._wd is not None:
            days = [i for i, var in self._wd.items() if var.get()]
            out["fixed_weekday"] = days[0] if len(days) == 1 else None
            out["fixed_weekdays"] = days if len(days) > 1 else None
        self.result = out
        self.destroy()


class SettingsTab(ttk.Frame):
    def __init__(self, master, service, on_changed=None):
        super().__init__(master)
        self.service = service
        self.on_changed = on_changed
        self._cfg = self.service.storage.load_config()
        self._cfg_rev = self.service.storage.canonical_revision("config.json")
        self._param_after_id = None                      # RF-21 參數存檔去抖 timer id
        # ★[2026-08-02 補審] 重讀 config 時 IntVar.set 會觸發 trace → 又存一次檔★
        self._suspend_param_save = False
        self.bind("<Destroy>", self._flush_params)       # 關窗前補存去抖中的參數

        self._pages = SidePages(self)
        self._pages.pack(fill="both", expand=True, padx=px(self, 16), pady=(px(self, 12), px(self, 8)))
        self._member_trees: dict = {}
        self._body = self._pages.add("人員名單")
        self._build_members("r", "R 住院醫師", with_level=True, with_wd=True)
        self._build_members("vs", "VS 主治醫師", with_level=False, with_wd=False)
        self._build_pgy_defaults()
        self._build_clerk_batches()
        self._body = self._pages.add("值班規則")
        self._build_params()
        self._vs_weekday = VsWeekdaySettings(self._body, self.service, self._cfg,
                                             self._notify)
        self._vs_weekday.pack(fill="x", padx=10, pady=6)
        self._build_week_colors()
        self._body = self._pages.add("國定假日")
        self._build_holiday_table()
        self._body = self._pages.add("門診週模板")
        self._build_clinic_template()
        self._body = self._pages.add("教學排班")
        self._training = TrainingSettings(self._body, self.service, self._cfg, self._notify)
        self._training.pack(fill="x", padx=10, pady=6)
        self._body = self._pages.add("點數累計差")
        self._build_ledger_view()
        self._pages.open("人員名單")

    # ── 共用 ─────────────────────────────────────────────────────────────
    def _save_cfg(self) -> bool:
        """存檔設定；成功回 True。**呼叫端必須看回傳值並中止後續寫入。**

        [2026-07-25 審查] storage 加了壞檔/鎖檔守門後會拋 ValueError；若不接，Tk
        callback 例外只會進 log（tk_exception 不跳窗）→ 使用者以為改好了。
        [codex R2] 但「失敗就重讀磁碟蓋掉 self._cfg」會更慘：檔案若仍被鎖著，
        非嚴格的 load_config() 回 {} → self._cfg 變空 → 呼叫端接著跑的
        _sync_ledger() 會拿到空名單，把【可寫的】ledger.json 裡的餘額與歷史永久刪掉。
        故：失敗時【絕不動 self._cfg】（記憶體仍是使用者的編輯，反正沒寫出去），
        只有在檔案確實可嚴格解析時才重讀重畫；並回 False 讓呼叫端停手。"""
        try:
            self.service.storage.save_config(
                self._cfg, expected_revision=getattr(self, "_cfg_rev", None))
        except StaleRosterDataError:
            # 他機在這段期間改過設定 —— ★不可以靜默覆蓋★:把畫面拉回磁碟真值,
            #   請使用者在最新內容上重做這一次修改。
            logging.info("[roster.ui] 設定已被其他電腦更新 → 這次修改未套用")
            messagebox.showwarning(
                "設定已被其他電腦更新",
                "這份設定在你編輯期間被另一台電腦改過。\n"
                "為避免蓋掉對方的修改，這次的變更沒有寫入；\n"
                "畫面已更新為最新內容，請再改一次。")
            self._refresh_cfg_from_disk()
            for scope in self._member_trees:
                self._reload_members(scope)
            self.on_shown()
            return False
        except Exception as e:  # noqa: BLE001
            logging.exception("[roster.ui] 設定存檔失敗")
            messagebox.showerror(
                "設定未儲存",
                f"設定未能寫入（檔案可能損壞或被防毒/同步軟體鎖住）：\n{e}\n\n"
                f"這次的變更尚未生效，請處理該檔後重試。")
            try:
                # 只有「磁碟上確實有一份可正確解析的設定」時才把畫面拉回磁碟真值；
                # 讀不到就維持現狀，不可用空白覆蓋記憶體（見上方 codex R2 說明）。
                self.service.storage.assert_readable("config.json")
                self._cfg = self.service.storage.load_config()
                for scope in self._member_trees:      # 只重載真的存在的成員樹
                    self._reload_members(scope)
                self.on_shown()          # 帳本/假日/週色/梯次/模板一併回磁碟真值
            except Exception:
                logging.info("[roster.ui] 設定檔仍無法讀取 → 保留目前畫面內容",
                             exc_info=True)
            return False
        if self.on_changed:
            self.on_changed()
        return True

    def _notify(self) -> None:
        if self.on_changed:
            self.on_changed()

    # ── config.json：讀-改-寫（不可用開程式當下的快照整包覆寫）───────────────
    def _refresh_cfg_from_disk(self) -> bool:
        """把 self._cfg 換成【磁碟上當下】的內容；讀不到就不動、回 False。

        ★[2026-08-02 補審] config.json 是唯一被「整包覆寫」的設定檔★
        名單／點數／班數範圍／診間容量／PGY 預設代號全住在裡面，而 `_save_cfg()`
        寫的是整份 `self._cfg`。若它仍是開程式當下的快照，他機經 GitSync 合併進
        磁碟的變更就會在下一次存檔時被【無聲覆蓋】——這正是今天早上在
        gitsync_storage 修的同一個病灶（使用者對著舊資料繼續編輯並蓋掉剛拉進來
        的變更），只是換到 UI 這一層。帳本更慘：名單變動後 `_sync_ledger` 會拿
        這份陳舊名單去 `sync_members`，把他機新成員的餘額與 history deltas
        一併刪掉，只留一行 INFO log。
        RF-19 已讓 `on_shown` 重讀了帳本/假日/週色/梯次/模板五個檢視，獨漏 config
        ——偏偏它是唯一整包覆寫的那一個。

        ★讀不到絕不可拿 {} 當基底★（2026-07-25 教訓，不得因為改成重讀而重新引進）：
        非嚴格的 `load_config()` 對壞檔/鎖檔靜默回 {}，用它當讀-改-寫的基底會把
        整份設定清空。故先 `assert_readable`，失敗就保留記憶體內容並回 False。
        """
        try:
            self.service.storage.assert_readable("config.json")
            # ★連 revision 一起記下★(外審排班 RS-5 第 1 輪 P1-3):`_save_cfg`
            #   寫的是整份 `self._cfg`(參數/PGY 預設那些是整份快照語意),
            #   帶著這個 revision 才能在他機改過時【拒絕】而不是靜默覆蓋。
            self._cfg_rev = self.service.storage.canonical_revision(
                "config.json")
            self._cfg = self.service.storage.load_config()
            return True
        except Exception:
            logging.warning("[roster.ui] 設定檔目前讀不到 → 保留畫面內容、不寫入",
                            exc_info=True)
            return False

    def _sync_cfg_before_edit(self) -> bool:
        """任何一次 config 編輯【寫入之前】都先與磁碟對齊；不成即中止並說明。"""
        if self._refresh_cfg_from_disk():
            return True
        messagebox.showerror(
            "設定未儲存",
            "目前讀不到設定檔（可能損壞或被防毒/同步軟體鎖住）。\n\n"
            "為避免覆蓋掉其他電腦已同步進來的設定，這次的變更沒有寫入，"
            "請處理該檔後重試。")
        return False

    def _reload_cfg(self) -> None:
        """重讀 config.json 並把它支撐的所有控制項拉回磁碟真值（純顯示，不寫檔）。"""
        # 去抖中的參數編輯先落地，否則下面的 var.set 會把使用者剛打的數字洗掉。
        self._flush_params()
        if not self._refresh_cfg_from_disk():
            return
        for scope in self._member_trees:
            self._reload_members(scope)
        self._reload_param_widgets()
        self._reload_pgy_widget()
        if hasattr(self, "_training"):
            self._training.reload(self._cfg)

    def _reload_param_widgets(self) -> None:
        if not hasattr(self, "_p_cap"):
            return                       # 尚未建構（防禦；正常流程不會走到）
        pts = self._cfg.get("points") or {}
        rng = self._cfg.get("duty_range_soft") or [9, 11]
        # trace 是同步觸發的 → 用旗標包住這一段即可，不必動 after。
        self._suspend_param_save = True
        try:
            self._p_wd.set(int(pts.get("weekday", 1)))
            self._p_we.set(int(pts.get("weekend", 2)))
            self._p_hol.set(int(pts.get("national_holiday", 1)))
            self._p_min.set(int(rng[0]))
            self._p_max.set(int(rng[1]))
            self._p_cap.set(int(self._cfg.get("room_capacity", 2)))
            wts = weekend_level_weights(self._cfg)
            for lvl, var in self._p_wk.items():
                var.set(float(wts.get(lvl, WEEKEND_DEFAULT_WEIGHTS[lvl])))
        except (tk.TclError, ValueError, IndexError, TypeError):
            logging.debug("[roster.ui] 參數控制項重載失敗（維持現值）", exc_info=True)
        finally:
            self._suspend_param_save = False
        self._params_loaded = self._param_snapshot()

    def _pgy_text(self) -> str:
        return "、".join(str(mm.get("id"))
                        for mm in (self._cfg.get("pgy_members") or []))

    def _reload_pgy_widget(self) -> None:
        """把 PGY 預設代號欄拉回磁碟真值 —— 但【使用者打到一半的內容不可洗掉】。

        ★[2026-08-02 補審 第2輪] 這一欄沒有自動存檔★ 參數微調鈕有去抖存檔
        （`_reload_cfg` 也會先 `_flush_params()` 把它落地），但 PGY 這欄要按「儲存」
        才寫。遠端同步（`_refresh_all_tabs` → `on_shown`）若無條件重填，就會把
        使用者正在打的字直接吃掉，而且他不會知道發生了什麼。
        故：內容與上次載入的不同（＝有未存的編輯）就整個不動；他按下「儲存」時
        `_sync_cfg_before_edit` 仍會先對齊磁碟，不會蓋到他機改的其他鍵。
        """
        if not hasattr(self, "_pgy_entry"):
            return
        try:
            if self._pgy_entry.get().strip() != (self._pgy_loaded or "").strip():
                return                       # 有未儲存的編輯 → 尊重使用者的輸入
            self._pgy_loaded = self._pgy_text()
            self._pgy_entry.delete(0, "end")
            self._pgy_entry.insert(0, self._pgy_loaded)
        except tk.TclError:
            logging.debug("[roster.ui] PGY 預設代號欄重載失敗", exc_info=True)

    def on_shown(self) -> None:
        """RF-19：切回設定分頁時重讀 storage 支撐的檢視（帳本為主——R/VS 分頁套用/
        重算/定案都會改 ledger.json；其餘一併同步多機 git 與他分頁變動）。"""
        self._reload_cfg()          # ★[2026-08-02 補審] 第六個檢視，原本漏了
        self._reload_ledger()
        self._reload_holidays()
        self._reload_week_colors()
        self._reload_batches()
        self._reload_template()

    # ── 區塊 1/2：R / VS 名單 ────────────────────────────────────────────
    def _members(self, scope: str) -> list:
        return self._cfg.setdefault(f"{scope}_members", [])

    def _build_members(self, scope, title, with_level, with_wd) -> None:
        lf = ttk.LabelFrame(self._body, text=title, padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        cols = ["id", "name"]
        heads = {"id": "代號", "name": "姓名"}
        if with_level:
            cols.append("level"); heads["level"] = "級職"
        if with_wd:
            cols.append("wd"); heads["wd"] = "固定值班"
        tree = ttk.Treeview(lf, columns=cols, show="headings", height=4)
        for c in cols:
            tree.heading(c, text=heads[c])
            tree.column(c, width=90, anchor="center")
        tree.pack(fill="x")
        self._member_trees[scope] = (tree, with_level, with_wd)
        self._reload_members(scope)

        bar = ttk.Frame(lf)
        bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="新增", command=lambda: self._member_add(scope)
                   ).pack(side="left")
        ttk.Button(bar, text="編輯", command=lambda: self._member_edit(scope)
                   ).pack(side="left", padx=4)
        ttk.Button(bar, text="刪除", command=lambda: self._member_del(scope)
                   ).pack(side="left")

    def _reload_members(self, scope) -> None:
        tree, with_level, with_wd = self._member_trees[scope]
        tree.delete(*tree.get_children())
        seen: set = set()
        for mem in self._members(scope):
            # RF-18：空代號或重複代號直接以資料值當 Treeview iid 會撞根節點/既有節點
            # 拋 TclError → SettingsTab 建構失敗 → 整個排班程式啟動即崩潰（多機人工解
            # JSON 衝突留成兩筆是設計內流程）。略過顯示、不動檔案，讓使用者能開程式自救。
            iid = str(mem.get("id") or "")
            if not iid or iid in seen:
                logging.warning("[roster.ui] 名單重複/空代號略過顯示：%r", mem)
                continue
            seen.add(iid)
            vals = [mem.get("id", ""), mem.get("name", "")]
            if with_level:
                vals.append(mem.get("level", ""))
            if with_wd:
                vals.append("、".join("一二三四五六日"[i] for i in _member_weekdays(mem))
                            or "無")
            tree.insert("", "end", iid=iid, values=vals)
        fit_rows(tree, least=3)
        if scope == "vs" and hasattr(self, "_vs_weekday"):
            self._vs_weekday.reload(self._cfg)      # 醫師選項跟著名單走

    def _member_add(self, scope) -> None:
        _tree, with_level, with_wd = self._member_trees[scope]
        dlg = _MemberDialog(self, "新增成員", {}, with_level, with_wd,
                            id_locked=False)
        if not dlg.result:
            return
        # ★[2026-08-02 補審] 先與磁碟對齊再改★ 否則這次存檔會把他機剛同步進來的
        #   名單變更整包蓋掉（順帶讓重複代號檢查也看得到他機新增的同代號）。
        # ★把「新增這一位」當成窄改動送出去★(外審排班第 2 輪 P1-01):
        #   舊寫法是「先與磁碟對齊 → 改記憶體整份 → 整份寫回」,而對齊與寫回
        #   之間背景 pull 仍可能換掉檔案(TOCTOU)—— 他機剛新增的人被靜默移除,
        #   接著 `_sync_ledger` 還會把那個人的餘額/歷史當成離職作廢。
        #   `update_config` 會在【當下最新的】名單上 append,被搶先就重讀重套。
        dup = {"hit": False}
        new_member = dict(dlg.result)      # closure 用區域值(型別/語意都明確)

        def _add(cfg):
            members = cfg.setdefault(f"{scope}_members", [])
            if any(str(m.get("id")) == str(new_member["id"]) for m in members):
                dup["hit"] = True          # 他機也剛新增同一個代號
                return
            dup["hit"] = False
            members.append(new_member)

        try:
            self.service.change_members_and_sync_ledger(scope, _add)
        except Exception as e:  # noqa: BLE001
            logging.exception("[roster.ui] 新增成員失敗")
            messagebox.showerror(
                "設定未儲存",
                f"新增成員未能寫入（檔案可能損壞或被防毒/同步軟體鎖住）：\n{e}")
            self._refresh_cfg_from_disk()
            self._reload_members(scope)
            return
        self._refresh_cfg_from_disk()
        if dup["hit"]:
            messagebox.showwarning("重複", f"代號 {dlg.result['id']} 已存在")
            self._reload_members(scope)
            return
        self._reload_members(scope)
        self._reload_ledger()          # 帳本同步已在 service 的臨界區內做完

    def _member_edit(self, scope) -> None:
        tree, with_level, with_wd = self._member_trees[scope]
        sel = tree.selection()
        if not sel:
            return
        members = self._members(scope)
        idx = next((i for i, m in enumerate(members) if m.get("id") == sel[0]), -1)
        if idx < 0:
            return
        old_id = str(members[idx].get("id"))
        # ★[2026-08-02 補審 第2輪] 對話框本身也是一份快照★
        #   _MemberDialog 回的是【全部欄位】（姓名/級職/固定值班），值都預填自開窗
        #   當下的紀錄。若整包蓋回去，開窗期間他機改的其他欄位（例如級職）就會被
        #   使用者沒動過的舊值悄悄還原。留下開窗當下的內容，稍後只套「真的被改的」欄位。
        before = dict(members[idx])
        # 代號可改：改代號＝行政遷移，需連動所有資料（見 service.rename_member），故 id 解鎖。
        dlg = _MemberDialog(self, "編輯成員", members[idx], with_level, with_wd,
                            id_locked=False)
        if not dlg.result:
            return
        if not self._sync_cfg_before_edit():      # ★同上：寫入前先對齊磁碟★
            return
        new_id = str(dlg.result.get("id")).strip()
        # [codex P2] 代號有變時，先做（交易式的）連動改名，成功後才套用其餘欄位——否則改名失敗卻
        # 已先存了姓名/級職，會留半套。改名走 service.rename_member（config+帳本+所有月份+切片一次到位）。
        eff_id = old_id
        if new_id and new_id != old_id:
            if any(str(m.get("id")) == new_id for m in self._members(scope)):
                messagebox.showwarning("重複", f"代號 {new_id} 已存在，代號未變更")
                return
            try:
                n = self.service.rename_member(scope, old_id, new_id)
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("改代號失敗", str(e))
                self._refresh_cfg_from_disk()   # 與磁碟同步（未變動）
                self._reload_members(scope)
                return
            # ★內容與 revision 必須一起更新★(外審排班 RS-8 第 1 輪 P2-01):
            #   只重讀內容而 `_cfg_rev` 停在改名【之前】的版本,接下來套用
            #   姓名/級職/固定星期的那次存檔一定會被自己的改名判成過期 ——
            #   使用者看到「設定已被另一台電腦更新」,而那台就是他自己。
            self._refresh_cfg_from_disk()                        # rename 改了 config
            eff_id = new_id
            self._notify()                                        # 通知排班分頁重載
            messagebox.showinfo(
                "改代號", f"已將 {old_id} 連動改為 {new_id}（更新 {n} 處資料）。")
        # 套用「非代號」欄位（姓名/級職/固定值班）到（改名後的）成員
        members = self._members(scope)
        j = next((i for i, m in enumerate(members) if str(m.get("id")) == eff_id), -1)
        if j < 0:
            # 對齊磁碟後才發現這個人已經不在名單（多半是另一台電腦剛刪掉）——
            # 說出來，不要讓「按了確定卻什麼都沒變」看起來像當掉。
            messagebox.showwarning(
                "成員已不存在",
                f"{eff_id} 已不在 {scope.upper()} 名單（可能已在另一台電腦刪除），"
                f"本次變更未套用。")
        if j >= 0:
            # 只把【使用者真的改動過的】欄位疊上磁碟現值（見上方 before 的說明）。
            edits = {k: v for k, v in dlg.result.items()
                     if k != "id" and _field_changed(v, before.get(k))}
            # ★值班星期的兩個鍵是【同一個】設定★(PR #29 審查):各自合併的話,他機
            #   剛存的複選會留在本機改的單選旁邊,硬性固定就默默變成「盡量」。
            wd_keys = ("fixed_weekday", "fixed_weekdays")
            if any(k in edits for k in wd_keys):
                edits.update({k: dlg.result[k] for k in wd_keys if k in dlg.result})
            updated = dict(members[j])
            updated.update(edits)
            updated["id"] = eff_id
            members[j] = updated
            if not self._save_cfg():      # [codex R2] 失敗即停,不裝作已生效
                self._reload_members(scope)
                return
        self._reload_members(scope)
        self._reload_ledger()

    def _member_del(self, scope) -> None:
        tree, _wl, _ww = self._member_trees[scope]
        sel = tree.selection()
        if not sel:
            return
        if not messagebox.askyesno(
                "刪除成員",
                f"刪除 {sel[0]}？該員在 {scope.upper()} 的累計差將一併作廢。"):
            return
        # ★同上:把「移除這一位」當成窄改動,不要整份寫回★
        def _remove(cfg):
            cfg[f"{scope}_members"] = [
                m for m in (cfg.get(f"{scope}_members") or [])
                if str(m.get("id")) != str(sel[0])]

        try:
            self.service.change_members_and_sync_ledger(scope, _remove)
        except Exception as e:  # noqa: BLE001
            logging.exception("[roster.ui] 刪除成員失敗")
            messagebox.showerror(
                "設定未儲存",
                f"刪除成員未能寫入（檔案可能損壞或被防毒/同步軟體鎖住）：\n{e}")
            self._refresh_cfg_from_disk()
            self._reload_members(scope)
            return
        self._refresh_cfg_from_disk()
        self._reload_members(scope)
        self._reload_ledger()          # 帳本同步已在 service 的臨界區內做完

    def _sync_ledger(self, scope) -> None:
        """名單變動 → 帳本同步（新人補 0、離開者作廢）。"""
        ids = [m.get("id") for m in self._members(scope)]
        # ★帳本同樣不可以整份寫回★:他機剛結算完的分錄會被這份舊快照吃掉。
        self.service.update_ledger(lambda led: sync_members(led, scope, ids))
        self._reload_ledger()

    # ── 區塊 3：年度國定假日指定表 ───────────────────────────────────────
    def _build_holiday_table(self) -> None:
        lf = ttk.LabelFrame(
            self._body, text="年度國定假日指定表（此表的日期＝當年度國定假日清單）",
            padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        cols = ("date", "r", "vs", "ex")
        self._hol_tree = ttk.Treeview(lf, columns=cols, show="headings", height=4)
        for c, t, w in (("date", "日期", 110), ("r", "R 指定", 80),
                        ("vs", "VS 指定", 80), ("ex", "不計入年度週末", 110)):
            self._hol_tree.heading(c, text=t)
            self._hol_tree.column(c, width=w, anchor="center")
        self._hol_tree.pack(fill="x")
        self._reload_holidays()

        bar = ttk.Frame(lf)
        bar.pack(fill="x", pady=(6, 0))
        ttk.Label(bar, text="日期 YYYY-MM-DD").pack(side="left")
        self._hol_date = ttk.Entry(bar, width=12)
        self._hol_date.pack(side="left", padx=4)
        ttk.Label(bar, text="R").pack(side="left")
        self._hol_r = ttk.Entry(bar, width=6)
        self._hol_r.pack(side="left", padx=2)
        ttk.Label(bar, text="VS").pack(side="left")
        self._hol_vs = ttk.Entry(bar, width=6)
        self._hol_vs.pack(side="left", padx=2)
        # [2026-10-19 使用者] 春節：所在週末塊不計入 R 每月 1–2 個週末與年度比例。
        self._hol_ex = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="不計入年度週末（春節）",
                        variable=self._hol_ex).pack(side="left", padx=(6, 2))
        ttk.Button(bar, text="新增/更新", command=self._holiday_put
                   ).pack(side="left", padx=4)
        ttk.Button(bar, text="刪除選取", command=self._holiday_del
                   ).pack(side="left")

    def _load_holiday_map(self) -> dict:
        return self.service.storage.load_holiday_duty()

    def _reload_holidays(self) -> None:
        self._hol_tree.delete(*self._hol_tree.get_children())
        table = self._load_holiday_map()
        all_dates = sorted(set(table["r"]) | set(table["vs"]))
        exempt = set(table.get("weekend_exempt") or ())
        for d in all_dates:
            iso = d.isoformat()
            self._hol_tree.insert("", "end", iid=iso, values=(
                iso, table["r"].get(d, ""), table["vs"].get(d, ""),
                "✓" if d in exempt else ""))
        fit_rows(self._hol_tree, least=3)

    def _holiday_put(self) -> None:
        raw = self._hol_date.get().strip()
        try:
            d = date.fromisoformat(raw)
        except ValueError:
            messagebox.showwarning("日期格式", "請輸入 YYYY-MM-DD")
            return
        r, vs = self._hol_r.get().strip(), self._hol_vs.get().strip()
        ex = bool(self._hol_ex.get())
        # ★把這一天的指定當成窄改動送出去★(外審排班 RS-5 第 1 輪 P1-3):
        #   整份 table 寫回去會把他機剛加的其他假日一起抹掉。
        def _mut(tbl):
            if r:
                tbl["r"][d] = r
            else:
                tbl["r"].pop(d, None)
            if vs:
                tbl["vs"][d] = vs
            else:
                tbl["vs"].pop(d, None)
            exempt: set = set(tbl.get("weekend_exempt") or ())
            # 不在國定假日表裡的日期不留著「不計入」(刪掉假日就一起拿掉)。
            if ex and d in (set(tbl["r"]) | set(tbl["vs"])):
                exempt.add(d)
            else:
                exempt.discard(d)
            tbl["weekend_exempt"] = exempt

        if not guard_write(lambda: self.service.update_holiday_duty(_mut),
                           title="年度國定假日表", parent=self):
            return
        self._reload_holidays()
        self._notify()

    def _holiday_del(self) -> None:
        sel = self._hol_tree.selection()
        if not sel:
            return
        def _mut(tbl):                     # 同上:只移除選到的那幾天
            exempt: set = set(tbl.get("weekend_exempt") or ())
            for iso in sel:
                dd = date.fromisoformat(iso)
                tbl["r"].pop(dd, None)
                tbl["vs"].pop(dd, None)
                exempt.discard(dd)
            tbl["weekend_exempt"] = exempt

        if not guard_write(lambda: self.service.update_holiday_duty(_mut),
                           title="年度國定假日表", parent=self):
            return
        self._reload_holidays()
        self._notify()

    # ── 區塊 4：參數 ─────────────────────────────────────────────────────
    def _build_params(self) -> None:
        lf = ttk.LabelFrame(self._body, text="參數", padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        pts = self._cfg.setdefault(
            "points", {"weekday": 1, "weekend": 2, "national_holiday": 1})
        rng = self._cfg.setdefault("duty_range_soft", [9, 11])
        self._cfg.setdefault("room_capacity", 2)

        def spin(parent, frm, to, init):
            var = tk.IntVar(value=int(init))
            # RF-21：只掛 trace，不掛 command——箭頭點擊會先寫 textvariable（觸發
            # trace）再 invoke command，兩者並掛＝一次點擊觸發兩次存檔。
            ttk.Spinbox(parent, from_=frm, to=to, width=5, textvariable=var
                        ).pack(side="left", padx=(2, 12))
            var.trace_add("write", lambda *_a: self._save_params())
            return var

        rowa = ttk.Frame(lf); rowa.pack(fill="x", pady=2)
        ttk.Label(rowa, text="點數 平日").pack(side="left")
        self._p_wd = spin(rowa, 0, 9, pts.get("weekday", 1))
        ttk.Label(rowa, text="週末").pack(side="left")
        self._p_we = spin(rowa, 0, 9, pts.get("weekend", 2))
        ttk.Label(rowa, text="平日國定假日").pack(side="left")
        self._p_hol = spin(rowa, 0, 9, pts.get("national_holiday", 1))

        rowb = ttk.Frame(lf); rowb.pack(fill="x", pady=2)
        ttk.Label(rowb, text="R 班數範圍").pack(side="left")
        self._p_min = spin(rowb, 0, 31, rng[0])
        ttk.Label(rowb, text="—").pack(side="left")
        self._p_max = spin(rowb, 0, 31, rng[1])
        ttk.Label(rowb, text="診間容量").pack(side="left")
        self._p_cap = spin(rowb, 1, 9, self._cfg.get("room_capacity", 2))

        # [2026-10-19 使用者] R 年度週末比例(8 月～隔年 7 月;R1 最多、R3 最少)。
        rowc = ttk.Frame(lf); rowc.pack(fill="x", pady=2)
        ttk.Label(rowc, text="R 年度週末比例").pack(side="left")
        wts = weekend_level_weights(self._cfg)
        self._p_wk = {}
        for lvl in ("R1", "R2", "R3"):
            ttk.Label(rowc, text=lvl).pack(side="left", padx=(6, 0))
            var = tk.DoubleVar(value=float(wts.get(lvl, WEEKEND_DEFAULT_WEIGHTS[lvl])))
            ttk.Spinbox(rowc, from_=0.1, to=10.0, increment=0.1, width=5,
                        format="%.1f", textvariable=var
                        ).pack(side="left", padx=(2, 4))
            var.trace_add("write", lambda *_a: self._save_params())
            self._p_wk[lvl] = var
        ttk.Label(lf, text="週末比例預設 3.6 : 3.3 : 3.1，只在不影響其他規則與點數時調整。改了會自動儲存。",
                  style="Note.TLabel").pack(anchor="w")
        # 「上次載入/存檔當下的值」——與現值比對即知使用者真的動了哪幾格
        self._params_loaded = self._param_snapshot()

    def _param_snapshot(self) -> dict:
        snap: dict = {"weekday": self._p_wd.get(), "weekend": self._p_we.get(),
                "national_holiday": self._p_hol.get(),
                "min": self._p_min.get(), "max": self._p_max.get(),
                "cap": self._p_cap.get()}
        for lvl, var in getattr(self, "_p_wk", {}).items():
            snap[f"wk_{lvl}"] = round(float(var.get()), 2)
        return snap

    def _save_params(self) -> None:
        if self._suspend_param_save:       # 重讀磁碟時的 var.set，不是使用者的編輯
            return
        # RF-21：去抖 800ms——每個鍵擊/箭頭都觸發，直接存會每次全量 save_config +
        # GitSync commit + 兩個 duty 分頁重繪 → UI 卡頓、git 雜訊 commit、暫態外洩。
        if getattr(self, "_param_after_id", None):
            try:
                self.after_cancel(self._param_after_id)
            except (tk.TclError, ValueError):
                pass
        self._param_after_id = self.after(800, self._save_params_now)

    def _save_params_now(self) -> None:
        self._param_after_id = None
        try:                                         # 先取值：暫態非數字就地放棄，免無謂 IO
            snap = self._param_snapshot()
            pts = {k: snap[k] for k in
                   ("weekday", "weekend", "national_holiday")}
            rng = [snap["min"], snap["max"]]
            cap = snap["cap"]
            wk = {k[3:]: v for k, v in snap.items() if k.startswith("wk_")}
            if any(v <= 0 for v in wk.values()):
                return                               # 0 或負的權重不存(暫態)
        except (tk.TclError, ValueError):
            return                                   # 輸入中的暫態非數字
        # ★[2026-08-02 補審] 點數/班數範圍/診間容量與名單同住 config.json——
        #   只是動一下微調鈕，也會把整份陳舊快照寫回去。先對齊磁碟。
        if not self._sync_cfg_before_edit():
            return
        # ★[第3輪外審] 而且只能覆蓋【使用者真的動過的那幾格】★
        #   六個數字任一改動都會觸發一次存檔；若整組寫回，另一台電腦剛改的
        #   points.weekday 就會被本機沒碰過的舊值還原。與成員編輯同一個修法：
        #   基底取磁碟現值，只疊上「與上次載入不同」的欄位。
        was = self._params_loaded or {}
        base = dict(self._cfg.get("points") or {})
        for key in ("weekday", "weekend", "national_holiday"):
            if key not in base or pts[key] != was.get(key):
                base[key] = pts[key]
        self._cfg["points"] = base
        cur_rng = list(self._cfg.get("duty_range_soft") or [])
        if len(cur_rng) != 2:                     # 磁碟上沒有/格式壞 → 用畫面上的
            cur_rng = list(rng)
        if rng[0] != was.get("min"):
            cur_rng[0] = rng[0]
        if rng[1] != was.get("max"):
            cur_rng[1] = rng[1]
        self._cfg["duty_range_soft"] = cur_rng
        if "room_capacity" not in self._cfg or cap != was.get("cap"):
            self._cfg["room_capacity"] = cap
        # 年度週末比例:同樣只疊上使用者真的動過的級別。
        cur_wk = dict(self._cfg.get(WEEKEND_CONFIG_KEY) or {})
        for lvl, v in wk.items():
            if lvl not in cur_wk or v != was.get(f"wk_{lvl}"):
                cur_wk[lvl] = v
        if cur_wk:
            self._cfg[WEEKEND_CONFIG_KEY] = cur_wk
        if self._save_cfg():
            self._params_loaded = dict(snap)

    def _flush_params(self, event=None) -> None:
        """關窗前把去抖中尚未存的參數立即存檔（避免關窗前 800ms 內的修改遺失）。"""
        if event is not None and getattr(event, "widget", None) is not self:
            return
        if not getattr(self, "_param_after_id", None):
            return
        try:
            self.after_cancel(self._param_after_id)
        except (tk.TclError, ValueError):
            pass
        self._param_after_id = None
        try:
            self._save_params_now()
        except tk.TclError:
            pass                                     # destroy 時 var.get 可能已失效

    # ── PGY 預設代號 ─────────────────────────────────────────────────────
    def _build_pgy_defaults(self) -> None:
        lf = ttk.LabelFrame(self._body, text="PGY 預設代號（每月可於 PGY 分頁再調整）",
                            padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        self._pgy_entry = ttk.Entry(lf, width=40)
        # 記下「載入當下的內容」——與現值不同即代表有未儲存的編輯（見 _reload_pgy_widget）
        self._pgy_loaded = self._pgy_text()
        self._pgy_entry.insert(0, self._pgy_loaded)
        self._pgy_entry.pack(side="left", padx=(0, 6))
        ttk.Button(lf, text="儲存", command=self._save_pgy_defaults
                   ).pack(side="left")

    @staticmethod
    def _pgy_codes(text: str) -> list:
        return [c.strip() for c in (text or "").replace("，", ",")
                .replace("、", ",").split(",") if c.strip()]

    def _save_pgy_defaults(self) -> None:
        # ★送 delta 不送整串★(RS-14):欄位顯示的是開窗/重載時預填的整份
        #   名單,不是意圖 —— 「先對齊磁碟再整份覆寫」對齊的只是 revision,
        #   欄位開著期間他機加進 config 的人照樣被這串舊值明確排除。
        #   基準=上次載入的內容(`_pgy_loaded`,與「未儲存編輯」判定同源)。
        codes = self._pgy_codes(self._pgy_entry.get())
        baseline = self._pgy_codes(self._pgy_loaded)
        if not guard_write(
                lambda: self.service.set_pgy_default_members(
                    codes, baseline=baseline),
                title="PGY 預設代號", parent=self):
            return
        # 存檔成功 → 以【合併後】的磁碟真值刷新欄位與基準(合併結果可能
        # 與使用者打的字不同:他機的新增會留在名單裡)。
        if self._refresh_cfg_from_disk():
            self._pgy_loaded = self._pgy_text()
            self._pgy_entry.delete(0, "end")
            self._pgy_entry.insert(0, self._pgy_loaded)

    # ── 門診週模板（開診格網來源）─────────────────────────────────────────
    def _build_clinic_template(self) -> None:
        lf = ttk.LabelFrame(
            self._body, text="門診週模板（週幾×時段開哪些診間；自費診勾選後不排學生）",
            padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        cols = ("wd", "session", "room", "doctor", "paid")
        self._tpl_tree = ttk.Treeview(lf, columns=cols, show="headings", height=5)
        for c, t, w in (("wd", "週幾", 50), ("session", "時段", 60),
                        ("room", "診間", 70), ("doctor", "醫師", 80),
                        ("paid", "自費", 50)):
            self._tpl_tree.heading(c, text=t)
            self._tpl_tree.column(c, width=w, anchor="center")
        self._tpl_tree.pack(fill="x")
        bar = ttk.Frame(lf); bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="新增", command=self._template_add).pack(side="left")
        ttk.Button(bar, text="刪除選取", command=self._template_del
                   ).pack(side="left", padx=4)
        self._reload_template()

    def _load_template(self) -> dict:
        return self.service.storage.load_clinic_template()

    def _reload_template(self) -> None:
        self._tpl_tree.delete(*self._tpl_tree.get_children())
        # ★畫面上的第幾列不是持久身分★(外審次輪 P2-04):他機在前面插一筆,
        #   同一個 index 就指到別人。這裡記下每列的【真實身分】(新資料=id、
        #   舊資料=內容),刪除時交給服務層比對。
        self._tpl_rows: dict = {}
        tpl = (self._load_template().get("template") or {})
        for wd in sorted(tpl):
            for session in ("上午", "下午"):
                for i, e in enumerate(tpl[wd].get(session) or []):
                    iid = f"{wd}|{session}|{i}"
                    self._tpl_rows[iid] = (
                        wd, session, str(e.get("id") or ""),
                        self.service.clinic_template_identity(e))
                    self._tpl_tree.insert("", "end", iid=iid, values=(
                        _WD_CHOICES[int(wd) + 1], session, e.get("room", ""),
                        e.get("doctor", ""), "✓" if e.get("is_self_paid") else ""))
        fit_rows(self._tpl_tree, least=3)

    def _template_add(self) -> None:
        dlg = _ClinicRoomDialog(self)
        if not dlg.result:
            return
        wd, session, room, doctor, paid = dlg.result
        # 新增的列由服務層配一個穩定 id(見 P2-04);UI 不自己組 entry。
        if not guard_write(
                lambda: self.service.add_clinic_template_entry(
                    wd, session, room, doctor, bool(paid)),
                title="門診週模板", parent=self):
            return
        self._reload_template()
        self._notify()

    def _template_del(self) -> None:
        sel = self._tpl_tree.selection()
        row = getattr(self, "_tpl_rows", {}).get(sel[0] if sel else "")
        if row is None:
            return
        wd, session, entry_id, identity = row
        # ★交出身分,不交出行號★(外審次輪 P2-04):服務層以 id(舊資料退回
        #   完整內容)找那一筆;找不到就明說已被他機刪改,絕不按行號猜。
        if not guard_write(
                lambda: self.service.delete_clinic_template_entry(
                    wd, session, entry_id=entry_id, identity=identity),
                title="門診週模板", parent=self):
            self._reload_template()
            return
        self._reload_template()
        self._notify()

    # ── Clerk 梯次（兩週一梯，起始必週一）+ 切片室開放格網 ──────────────────
    def _build_clerk_batches(self) -> None:
        lf = ttk.LabelFrame(self._body, text="Clerk 梯次（兩週一梯，起始必為週一）",
                            padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        cols = ("start", "members")
        self._batch_tree = ttk.Treeview(lf, columns=cols, show="headings", height=4)
        self._batch_tree.heading("start", text="起始週一")
        self._batch_tree.heading("members", text="成員代號")
        self._batch_tree.column("start", width=110, anchor="center")
        self._batch_tree.column("members", width=200, anchor="w")
        self._batch_tree.pack(fill="x")
        bar = ttk.Frame(lf); bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="新增", command=self._batch_add).pack(side="left")
        ttk.Button(bar, text="編輯", command=self._batch_edit
                   ).pack(side="left", padx=4)
        ttk.Button(bar, text="刪除", command=self._batch_del).pack(side="left")
        ttk.Button(bar, text="切片室開放…", command=self._batch_biopsy
                   ).pack(side="left", padx=(12, 0))
        self._reload_batches()

    @staticmethod
    def _batch_key(b: dict) -> str:
        """樹列 iid 與查找共用的鍵（id 缺失的舊資料退回 start_monday，前後一致）。"""
        return str(b.get("id") or b.get("start_monday") or "")

    def _reload_batches(self) -> None:
        self._batch_tree.delete(*self._batch_tree.get_children())
        seen: set = set()
        for b in self.service.storage.load_clerk_batches():
            # RF-18：無 id 且無 start_monday（回傳 ""）或重複鍵 → 撞 Treeview iid 拋
            # TclError → 啟動即崩潰。略過顯示、不動檔案（讓使用者能開程式自行刪修）。
            key = self._batch_key(b)
            if not key or key in seen:
                logging.warning("[roster.ui] Clerk 梯次重複/空鍵略過顯示：%r", b)
                continue
            seen.add(key)
            self._batch_tree.insert("", "end", iid=key,
                                    values=(b.get("start_monday", ""),
                                            "、".join(b.get("members") or [])))
        fit_rows(self._batch_tree, least=3)

    def _batch_add(self) -> None:
        dlg = _ClerkBatchDialog(self, {})
        if dlg.result:
            # 只加這一梯(整份寫回會抹掉他機剛新增的梯次)
            # 唯一性守門在服務層(外審 2026-08-21 P1-01):重複代號會讓
            # 同一位 Clerk 在同一時段被排進切片室又進診間。
            if not guard_write(
                    lambda: self.service.add_clerk_batch(dlg.result),
                    title="Clerk 梯次", parent=self):
                return
            batches = self.service.storage.load_clerk_batches()
            self._seed_biopsy_from_prev(dlg.result, batches)   # 預設複製上一梯次模式
            self._reload_batches()
            self._notify()

    def _seed_biopsy_from_prev(self, new_batch: dict, batches: list) -> None:
        """新梯次切片格網預設＝複製「前一梯次」的模式（依相對週幾對齊，C3 定案）。"""
        grid_all = self.service.storage.load_biopsy_grid()
        if grid_all.get(new_batch["id"]):
            return                                   # 已有設定就不覆蓋
        prevs = [b for b in batches
                 if b.get("id") and b["id"] != new_batch["id"]
                 and b.get("start_monday", "") < new_batch["start_monday"]]
        if not prevs:
            return
        prev = max(prevs, key=lambda b: b["start_monday"])
        prev_grid = grid_all.get(prev["id"]) or {}
        if not prev_grid:
            return
        ns = date.fromisoformat(new_batch["start_monday"])
        ps = date.fromisoformat(prev["start_monday"])
        seeded: dict = {}
        for i in range(14):                          # 相對第 i 天對齊（皆週一起 → 同週幾）
            pg = prev_grid.get((ps + timedelta(days=i)).isoformat())
            if pg:
                seeded[(ns + timedelta(days=i)).isoformat()] = dict(pg)
        if seeded:
            # ★setdefault 不是 __setitem__★(RS-14):上面的「已有設定就不覆蓋」
            #   檢查讀的是進 mutator 之前的一份 —— 兩機同時建梯時,後到的
            #   整包會蓋掉先到的。setdefault 讓「只在還沒有時才寫」這件事
            #   發生在最新版正典檔上,守衛與寫入同一次。
            if not guard_write(
                    lambda: self.service.update_biopsy_grid(
                        lambda g_all: g_all.setdefault(
                            new_batch["id"], seeded)),
                    title="切片室開放格網", parent=self):
                return

    def _batch_edit(self) -> None:
        sel = self._batch_tree.selection()
        if not sel:
            return
        batches = self.service.storage.load_clerk_batches()
        cur = next((b for b in batches if self._batch_key(b) == sel[0]), None)
        if cur is None:
            return
        before = dict(cur)             # ★開窗當時的那一份＝這次編輯的基準★
        dlg = _ClerkBatchDialog(self, cur)
        if dlg.result:
            # ★UI 只負責交出「開窗那一份」與「現在畫面上的值」★
            #   delta 與衝突判定在服務層(只有一份實作,而且測得到);
            #   整包寫回去會把他機剛改的起始日還原成舊值 —— 那等於改變
            #   「這個梯次存在於哪些日期」:求解候選人、切片格網覆蓋範圍、
            #   跨月統計全部跟著錯,而畫面上看不出來。
            applied: dict = {}

            def _do():
                applied.update(self.service.update_clerk_batch_fields(
                    sel[0], before, dlg.result))
            if not guard_write(_do, title="Clerk 梯次", parent=self):
                return
            edits = applied
            cur.update(edits)          # 本地顯示用
            # 切片格網的平移已併入 update_clerk_batch_fields(RS-14):
            # 服務層在同一個呼叫內以【最新】格網為底平移 —— UI 不再自己讀
            # 一份舊格網算好整包丟回去(那會把他機剛改的格子吃掉)。
            self._reload_batches()
            self._notify()

    def _batch_del(self) -> None:
        sel = self._batch_tree.selection()
        if not sel or not messagebox.askyesno("刪除梯次", f"刪除梯次 {sel[0]}？"):
            return
        def _mut(bs):                  # 只移除選到的那一梯
            bs[:] = [b for b in bs if self._batch_key(b) != sel[0]]

        if not guard_write(lambda: self.service.update_clerk_batches(_mut),
                           title="Clerk 梯次", parent=self):
            return
        self._reload_batches()
        self._notify()

    def _batch_biopsy(self) -> None:
        sel = self._batch_tree.selection()
        if not sel:
            messagebox.showinfo("切片室開放", "請先選一個梯次")
            return
        batch = next((b for b in self.service.storage.load_clerk_batches()
                      if self._batch_key(b) == sel[0]), None)
        if not batch:
            return
        if not batch.get("id"):     # 切片格網以 id 為鍵（build_day_input 亦然）
            messagebox.showinfo("切片室開放",
                                "此梯次尚無 id，請先按「編輯」儲存一次以指派 id")
            return
        _BiopsyGridDialog(self, self.service, batch)
        self._notify()

    # ── 區塊 5：行事曆週色（決定性自動套色，可手動覆蓋）─────────────────────
    def _build_week_colors(self) -> None:
        lf = ttk.LabelFrame(
            self._body,
            text="行事曆週色（依 115 行事曆 4 週交替自動套色；雙擊該週可手動覆蓋）",
            padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        bar = ttk.Frame(lf); bar.pack(fill="x")
        ttk.Label(bar, text="年").pack(side="left")
        self._wc_year = tk.IntVar(value=date.today().year)
        ttk.Spinbox(bar, from_=2020, to=2100, width=6, textvariable=self._wc_year,
                    command=self._reload_week_colors).pack(side="left", padx=4)
        ttk.Label(bar, text="（自動色往後年度自動延續，通常免手動）",
                  style="Note.TLabel").pack(side="left", padx=8)
        cols = ("week", "range", "color")
        self._wc_tree = ttk.Treeview(lf, columns=cols, show="headings", height=12)
        for c, t, w in (("week", "第幾週", 90), ("range", "起訖", 150),
                        ("color", "色", 80)):
            self._wc_tree.heading(c, text=t)
            self._wc_tree.column(c, width=w, anchor="center")
        self._wc_tree.pack(fill="x", pady=(6, 0))
        self._wc_tree.bind("<Double-1>", self._week_color_cycle)
        self._reload_week_colors()

    def _year_weeks(self, year: int) -> list:
        """該年所有 ISO 週 → [(week_key, 起, 訖)]，起訖取落在該年的日期範圍。"""
        buckets: dict = {}
        for m in range(1, 13):
            for d in month_dates(year, m):
                buckets.setdefault(week_key(d), []).append(d)
        out = []
        for wk, days in buckets.items():
            out.append((wk, min(days), max(days)))
        return sorted(out, key=lambda t: t[1])

    def _reload_week_colors(self) -> None:
        self._wc_tree.delete(*self._wc_tree.get_children())
        year = self._wc_year.get()
        auto = week_colors_for_year(year)
        manual = self.service.storage.load_week_colors()
        # ★記下【這次畫上去的】手動覆蓋★(外審排班 RS-8 第 2 輪 P2):
        #   雙擊時的下一個顏色要照使用者看到的算;在那當下再讀一次磁碟,
        #   等於照他看不到的最新值跳 —— 會跳到一個他沒有要求的顏色。
        self._wc_shown = dict(manual)
        label = {"pink": "粉", "green": "綠"}
        for wk, lo, hi in self._year_weeks(year):
            eff = manual.get(wk, auto.get(wk, ""))
            tag = "（手動）" if wk in manual else "（自動）"
            self._wc_tree.insert("", "end", iid=wk, values=(
                f"第 {int(wk[-2:])} 週", f"{lo.month}/{lo.day}–{hi.month}/{hi.day}",
                f"{label.get(eff, '?')}{tag}"))

    def _week_color_cycle(self, _event) -> None:
        """雙擊循環：自動 → 手動粉 → 手動綠 → 自動（移除覆蓋回歸決定性色）。"""
        sel = self._wc_tree.selection()
        if not sel:
            return
        wk = sel[0]
        # ★只切【這一週】,不要整組取代★(外審排班 RS-5 第 1 輪 P1-3):
        #   replace=True 是「整份覆蓋集寫回去」—— 他機剛設的別週覆蓋會消失。
        # ★下一個顏色由【畫面上的值】算,再把「想要的顏色」送出去★
        #   (第 2 輪 P2-02):使用者看著粉色雙擊,他要的就是綠色;對他看不到
        #   的最新值取下一個狀態,會跳到一個他沒有要求的顏色。
        want = self.service.WEEK_COLOR_CYCLE.get(self._wc_shown.get(wk))
        if not guard_write(
                lambda: self.service.set_week_color(
                    self._wc_year.get(), wk, want),
                title="手動週色", parent=self):
            return
        self._reload_week_colors()
        self._notify()

    # ── 區塊 6：帳本檢視 ─────────────────────────────────────────────────
    def _build_ledger_view(self) -> None:
        lf = ttk.LabelFrame(self._body, text="點數累計差（帶到下個月；正的是多值，負的是欠）",
                            padding=8)
        lf.pack(fill="x", padx=10, pady=6)
        cols = ("scope", "member", "balance")
        self._led_tree = ttk.Treeview(lf, columns=cols, show="headings", height=5)
        for c, t, w in (("scope", "類別", 70), ("member", "成員", 90),
                        ("balance", "餘額", 90)):
            self._led_tree.heading(c, text=t)
            self._led_tree.column(c, width=w, anchor="center")
        self._led_tree.pack(fill="x")
        ttk.Button(lf, text="選取者歸零", command=self._ledger_reset
                   ).pack(side="left", pady=(6, 0))
        self._reload_ledger()

    def _reload_ledger(self) -> None:
        if not hasattr(self, "_led_tree"):
            return
        self._led_tree.delete(*self._led_tree.get_children())
        ledger = self.service.storage.load_ledger()
        # [2026-10-19] 顯示【本週期】(8 月起)的餘額 —— 與排班時用的同一個數。
        #   週期取「最近一個已結算的月份」所在週期(還沒結算過就用今天)。
        from cmuh_common.roster.cycle import ledger_in_cycle
        settled = [str(e.get("month") or "")
                   for e in (ledger.get("history") or []) if e.get("month")]
        ref = max(settled) if settled else date.today().strftime("%Y-%m")
        for scope in ("r", "vs"):
            for mid, bal in sorted(ledger_in_cycle(ledger, scope, ref).items()):
                self._led_tree.insert("", "end", iid=f"{scope}:{mid}", values=(
                    scope.upper(), mid, f"{float(bal):+.2f}"))
        fit_rows(self._led_tree, least=3)

    def _ledger_reset(self) -> None:
        sel = self._led_tree.selection()
        if not sel or ":" not in sel[0]:
            return
        scope, mid = sel[0].split(":", 1)
        if not messagebox.askyesno("歸零", f"將 {mid} 的累計差歸零？"):
            return
        # 只歸零這一位(整份寫回會吃掉他機剛結算的分錄)
        self.service.update_ledger(
            lambda led: reset_member(led, scope, mid))
        self._reload_ledger()
        logging.info("[roster.ui] 帳本歸零 %s/%s", scope, mid)


# ─── Phase 3 設定用對話框 ───────────────────────────────────────────────────
class _ClinicRoomDialog(tk.Toplevel):
    """新增一筆門診格（週幾×時段×診間）。回填 self.result 或 None。"""
    _WD5 = ("一", "二", "三", "四", "五")

    def __init__(self, master):
        super().__init__(master)
        self.title("新增門診格")
        self.resizable(False, False)
        self.transient(master)
        self.result = None
        pad = {"padx": 8, "pady": 4}
        ttk.Label(self, text="週幾").grid(row=0, column=0, sticky="e", **pad)
        self._wd = ttk.Combobox(self, width=8, state="readonly", values=self._WD5)
        self._wd.current(0)
        self._wd.grid(row=0, column=1, sticky="w", **pad)
        ttk.Label(self, text="時段").grid(row=1, column=0, sticky="e", **pad)
        self._sess = ttk.Combobox(self, width=8, state="readonly",
                                  values=("上午", "下午"))
        self._sess.current(0)
        self._sess.grid(row=1, column=1, sticky="w", **pad)
        ttk.Label(self, text="診間房號").grid(row=2, column=0, sticky="e", **pad)
        self._room = ttk.Entry(self, width=12)
        self._room.grid(row=2, column=1, sticky="w", **pad)
        ttk.Label(self, text="醫師（選填）").grid(row=3, column=0, sticky="e", **pad)
        self._doc = ttk.Entry(self, width=12)
        self._doc.grid(row=3, column=1, sticky="w", **pad)
        self._paid = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text="自費/美容診（不排學生）", variable=self._paid
                        ).grid(row=4, column=0, columnspan=2, **pad)
        bar = ttk.Frame(self)
        bar.grid(row=5, column=0, columnspan=2, pady=8)
        ttk.Button(bar, text="確定", style="Primary.TButton", command=self._ok).pack(side="left", padx=6)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="left", padx=6)
        self._room.focus_set()
        self.grab_set()
        self.wait_window(self)

    def _ok(self):
        room = self._room.get().strip()
        if not room:
            messagebox.showwarning("欄位", "請填診間房號", parent=self)
            return
        self.result = (self._wd.current(), self._sess.get(), room,
                       self._doc.get().strip(), bool(self._paid.get()))
        self.destroy()


class _ClerkBatchDialog(tk.Toplevel):
    """新增/編輯 Clerk 梯次（起始必週一）。回填 self.result 或 None。"""

    def __init__(self, master, initial: dict):
        super().__init__(master)
        self.title("Clerk 梯次")
        self.resizable(False, False)
        self.transient(master)
        self.result = None
        self._initial_id = initial.get("id")     # 編輯時沿用原 id（切片格網掛在 id 上）
        pad = {"padx": 8, "pady": 4}
        ttk.Label(self, text="起始日（週一）YYYY-MM-DD").grid(
            row=0, column=0, sticky="e", **pad)
        self._start = ttk.Entry(self, width=14)
        self._start.insert(0, initial.get("start_monday", ""))
        self._start.grid(row=0, column=1, sticky="w", **pad)
        ttk.Label(self, text="成員代號（頓/逗號分隔）").grid(
            row=1, column=0, sticky="e", **pad)
        self._members = ttk.Entry(self, width=22)
        self._members.insert(0, "、".join(initial.get("members") or []))
        self._members.grid(row=1, column=1, sticky="w", **pad)
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, columnspan=2, pady=8)
        ttk.Button(bar, text="確定", style="Primary.TButton", command=self._ok).pack(side="left", padx=6)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="left", padx=6)
        self.grab_set()
        self.wait_window(self)

    def _ok(self):
        raw = self._start.get().strip()
        try:
            d = date.fromisoformat(raw)
        except ValueError:
            messagebox.showwarning("日期", "請輸入 YYYY-MM-DD", parent=self)
            return
        if d.weekday() != 0:
            messagebox.showwarning("起始日", "梯次起始必為週一", parent=self)
            return
        members = [c.strip() for c in self._members.get().replace("，", ",")
                   .replace("、", ",").split(",") if c.strip()]
        # 穩定唯一 id（不綁 start_monday）→ 同週一可多梯不撞、改起始日不斷開切片格網
        bid = self._initial_id or ("b" + datetime.now().strftime("%Y%m%d%H%M%S%f"))
        # [RP3-19] 存正規化 ISO（d 已驗證）→ "20260706" 之類基本格式輸入不會以未正規化
        # 字串落檔,避免排序/字串比較不一致。
        self.result = {"id": bid, "start_monday": d.isoformat(), "members": members}
        self.destroy()


class _BiopsyGridDialog(tk.Toplevel):
    """某梯次 14 天的切片室開放格網（週三下午恆關、週末不排）。存即生效。"""

    def __init__(self, master, service, batch: dict):
        super().__init__(master)
        self.service = service
        self.batch_id = batch.get("id")
        start = date.fromisoformat(batch["start_monday"])
        self.title(f"切片室開放 · 梯次 {self.batch_id}")
        self.resizable(False, False)
        self.transient(master)
        cur = service.storage.load_biopsy_grid().get(self.batch_id) or {}
        self._vars: dict = {}
        # ★開窗當時每一格的值＝這次編輯的基準★(RS-14):存檔只送「相對它
        #   改過的格子」,沒動的格子以盤上現值為準 —— 整梯替換會把他機在
        #   視窗開著期間改的格子悄悄蓋回去。
        self._baseline: dict = {}
        # ★這些格子被顯示時所依據的起始日★(deep R1-1):格子的絕對日期
        #   只有相對它才有意義;他機改了起始日,服務層要能據此拒絕。
        self._start_monday = batch["start_monday"]
        ttk.Label(self, text="勾選＝該時段切片室開放（週三下午恆關）",
                  padding=6).grid(row=0, column=0, columnspan=3)
        row = 1
        for i in range(14):
            d = start + timedelta(days=i)
            if d.weekday() >= 5:
                continue
            iso = d.isoformat()
            ttk.Label(self, text=f"{d.month}/{d.day}"
                      f"({'一二三四五六日'[d.weekday()]})").grid(
                row=row, column=0, sticky="w", padx=8, pady=1)
            sess_cur = cur.get(iso) or {}
            for c, session in enumerate(("上午", "下午"), start=1):
                wed_pm = (d.weekday() == 2 and session == "下午")
                v = tk.BooleanVar(value=bool(sess_cur.get(session)) and not wed_pm)
                ttk.Checkbutton(self, text=session, variable=v,
                                state="disabled" if wed_pm else "normal").grid(
                    row=row, column=c, padx=4)
                if not wed_pm:
                    self._vars[(iso, session)] = v
                    self._baseline[(iso, session)] = bool(sess_cur.get(session))
            row += 1
        bar = ttk.Frame(self)
        bar.grid(row=row, column=0, columnspan=3, pady=8)
        ttk.Button(bar, text="儲存", style="Primary.TButton", command=self._save).pack(side="left", padx=6)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="left", padx=6)
        self.grab_set()
        self.wait_window(self)

    def _save(self):
        # ★送 delta 不送整梯★(RS-14):UI 只交出「開窗那一份」與「現在畫面
        #   上的值」,合併與衝突判定在服務層(只有一份實作,而且測得到)。
        edited = {k: v.get() for k, v in self._vars.items()}
        if not guard_write(
                lambda: self.service.set_biopsy_cells(
                    self.batch_id, edited, baseline=self._baseline,
                    batch_start=self._start_monday),
                title="切片室開放格網", parent=self):
            return
        self.destroy()
