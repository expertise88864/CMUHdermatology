# -*- coding: utf-8 -*-
"""中國醫皮膚科排班程式的進入點。

這裡只開視窗、放分頁、處理單一實例與自動更新。排班的規則、求解、存檔與畫面
都在 `cmuh_common/roster/`；想改功能先看 `docs/architecture_map.md`。
"""
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # 排班引擎附帶的計算套件用不到，卻會照核心數先向 Windows 登記 500 MB；要在載入以前設

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import atexit
import ctypes
import logging
import threading
import tkinter as tk
from datetime import date
from tkinter import ttk

# --- cmuh_common 共用基礎建設（stdlib/ctypes 基底，可於 ensure_dependencies 前先 import）---
from cmuh_common.version import CURRENT_VERSION
from cmuh_common.paths import (
    HANDSHAKE_READY, HANDSHAKE_WAITING_MUTEX, OWNER_OTHER, OWNER_SELF,
    OWNER_UNKNOWN, SPAWN_RECOVERY_FAILED, get_app_dir, get_logs_dir, get_settings_dir,
    mutex_retry_sec, restart_handshake_active, restart_handshake_signal,
    restart_self,
)
from cmuh_common.platform_win import get_idle_duration, set_app_user_model_id, set_dpi_awareness
from cmuh_common import glyph_warmup

FIRST_TAB = "值班排班 R/VS"
LETTERS_FILE = "cache_glyphs_scheduler.json"
if __name__ == "__main__":
    set_dpi_awareness()                 # 一定要最先：碰過螢幕之後 Windows 就不准改，畫面會模糊
    glyph_warmup.start(glyph_warmup.Letters(os.path.join(get_settings_dir(), LETTERS_FILE)), FIRST_TAB, first=True)
from cmuh_common.window_icon import apply_tk_window_icon
from cmuh_common.logging_setup import setup_logging
from cmuh_common.single_instance import (
    INSTANCE_ACQUIRED, INSTANCE_ALREADY_RUNNING, INSTANCE_UNKNOWN,
    acquire_single_instance, release_single_instance,
)
from cmuh_common.deps_runtime import ensure_dependencies

# 開啟排班視窗不要求 OR-Tools；首次按自動排班時才由對應分頁修復。
REQUIRED_LIBS = [
    ("requests", "requests"),
    ("Pillow", "PIL"),
    ("pywin32", "win32gui"),
]
ensure_dependencies(REQUIRED_LIBS, bootstrap=True)

# 需要第三方套件（requests）的模組，於 ensure_dependencies 之後才 import。
from cmuh_common import ui_theme as theme, ui_widgets  # noqa: E402
from cmuh_common import updater as _updater_mod  # noqa: E402
from cmuh_common.ui_layout import open_window  # noqa: E402

# 排班業務層與 UI（純 stdlib + cmuh_common；ortools 於「自動排班」時才 lazy 裝）。
from cmuh_common.roster.gitsync_storage import GitSyncStorage  # noqa: E402
from cmuh_common.roster.service import RosterService  # noqa: E402
from cmuh_common.roster.ui.day_tab import DayScheduleTab  # noqa: E402
from cmuh_common.roster.ui.duty import CalendarDutyTab  # noqa: E402
from cmuh_common.roster.ui.settings import SettingsTab  # noqa: E402

BASE_DIR = get_app_dir()
LOG_FILE = os.path.join(get_logs_dir(BASE_DIR), "automation_ui.log")    # [2026-12-10] 放在 <app>/logs
setup_logging(LOG_FILE)
_PREPARE_AFTER_IDLE_SEC, _PREPARE_EVERY_MS = 2, 1500     # 見 `ScheduleApp._prepare_tabs`
_LETTERS_AFTER_MS = 4000

SINGLE_INSTANCE_MUTEX = "Local\\CMUH_Skin_Scheduler_SingleInstance_v1"
WINDOW_TITLE = "中國醫皮膚科排班程式"

#: 「這次關閉是因為自動更新要重啟」——收尾時據此決定 push 交給誰
#: (外審排班 P2-02;`_run_app` 的 finally 讀它)。
_HANDING_OVER = False


def _check_updates_in_background(root: tk.Tk, app: "ScheduleApp") -> None:
    """背景執行緒檢查線上更新；若套用了需重啟的更新，回主執行緒重啟程式。

    與主程式共用同一套 manifest.json 更新機制（平行下載 + SHA256 + 原子寫入）。
    """
    def _worker() -> None:
        try:
            result = _updater_mod.check_and_update()
        except Exception:
            logging.exception("[update] 檢查更新失敗")
            return
        if getattr(result, "errors", None):
            logging.warning("[update] 更新發生錯誤：%s", result.errors)
            return
        if _updater_mod.need_restart_after_update(result):
            logging.info("[update] 已套用自動更新，將重新啟動。")
            root.after(0, lambda: _handover_and_restart(app))

    threading.Thread(target=_worker, name="update-check", daemon=True).start()


def _handover_and_restart(app: "ScheduleApp") -> None:
    """把 git repo 交給接班的新行程,然後重啟(在主執行緒跑)。

    ★順序是有預算的★(外審排班 RS-3 第 1 輪 P1):新行程搶單例 mutex 只重試
    1.5 秒,而 `restart_self` 為了確認它沒早夭已經先等掉約 0.6 秒 —— 也就是
    釋放 mutex 只剩下不到 1 秒的窗口。把 `quiesce_local()`(可能要等 git 鎖、
    join 背景執行緒)放進那個窗口,新行程會判定「已在執行中」而自行退出,
    舊行程稍後也退出 → ★整個排班程式消失★。
    所以:
      ① ★先在 spawn 之前★把本機收斂完(commit;不碰網路,不搶 mutex);
      ② `on_confirmed`(確認接班者活著、本行程即將退出時才呼叫)裡★第一件事★
         就是釋放 mutex —— 這是 `restart_self` 文件明訂的用法;
      ③ 接班沒成立(spawn 失敗/新行程早夭)→ 舊行程會繼續活著,把同步收回來,
         而且交棒旗標不設 → 之後的一般關閉仍會照舊 push。
    """
    quiesced = False
    try:
        app.storage.quiesce_local()          # ①(不碰網路,慢也不佔 mutex 窗口)
        quiesced = True
    except Exception:
        logging.debug("交棒前本機 git 收斂失敗", exc_info=True)

    def _on_preready() -> None:
        release_single_instance()            # ②★最前面★(子行程回報「即將搶 mutex」時)

    def _on_confirmed() -> None:
        globals()["_HANDING_OVER"] = True    # ★只有子行程 READY 才算交棒★

    def _on_recover() -> str:
        """[第九輪 §4 / 外審 r10] ★所有權探針★:此刻誰持有單例?

        * INSTANCE_ACQUIRED → OWNER_SELF:接班沒成立,本行程繼續(下面會把背景同步收回來);
        * INSTANCE_ALREADY_RUNNING → OWNER_OTHER:接班者真的拿到了單例 → 交棒成立;
        * 其餘 → OWNER_UNKNOWN:★不可以★恢復同步(兩個 writer 同時動 repo),由呼叫端退場。
        """
        st = None
        try:
            st = acquire_single_instance(SINGLE_INSTANCE_MUTEX)
        except Exception:
            logging.exception("[update] 查詢單例所有權失敗")
        if st == INSTANCE_ACQUIRED:
            logging.warning("[update] 單例已回到本行程 → 繼續運作")
            return OWNER_SELF
        if st == INSTANCE_ALREADY_RUNNING:
            logging.info("[update] 單例已由接班者持有 → 交棒成立")
            return OWNER_OTHER
        logging.critical("[update] 查不出誰持有單例(state=%s)→ 不當沒守衛的 writer", st)
        return OWNER_UNKNOWN

    outcome = restart_self(on_preready=_on_preready, on_confirmed=_on_confirmed,
                           on_recover=_on_recover,
                           on_repair_complete=lambda: app.root.after(
                               5000, lambda: _handover_and_restart(app)))
    # [外審 r10] 查不出擁有者 → 不恢復同步、也不留著當第二個 writer:記成交棒後關窗退場。
    if outcome == SPAWN_RECOVERY_FAILED:
        globals()["_HANDING_OVER"] = True
        try:
            app.root.after(0, app.root.destroy)
        except Exception:
            logging.exception("[update] 退場排程失敗")
        return
    # 走到這裡代表【沒有】重啟(Popen 失敗或新行程早夭,restart_self 保留舊行程)
    if quiesced and not _HANDING_OVER:
        logging.warning("[update] 重啟未成立 → 把背景同步收回來(本機仍可用)")
        try:
            app.storage.resume_sync()        # ③
        except Exception:
            logging.debug("恢復背景同步失敗", exc_info=True)


class ScheduleApp:
    """醫師排班程式主視窗：ttk.Notebook 五分頁（lazy 建）。

    共用基礎建設（logging / single-instance / 圖示 / 線上更新 / 例外攔截）已於
    main() 接好。所有排班讀寫經 RosterService；R/VS 分頁共用 self.ym（月份）。
    PGY / Clerk 分頁為 Phase 3，先放占位。
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(WINDOW_TITLE)
        ui_widgets.install(root)
        root.configure(background=theme.SURFACE)
        open_window(root, 1080, 720, least=(820, 560))      # 取消最大化後的還原尺寸
        # [2026-07-24 使用者] 開啟直接全螢幕（最大化）——月曆兩列卡片需要空間
        try:
            self.root.state("zoomed")
        except tk.TclError:
            logging.debug("視窗最大化失敗（非 Windows?）", exc_info=True)
        try:
            apply_tk_window_icon(self.root)
        except Exception:
            logging.debug("套用視窗圖示失敗", exc_info=True)

        self._duty_tabs: dict = {}
        self._day_tabs: dict = {}
        self._diverged_warned = False

        # GitSyncStorage：roster 目錄若是 git repo（使用者設好 private repo）→
        # 開檔 pull、存檔背景 push、週期性 pull 跨機同步；否則退化為純本機 storage。
        # 同步狀態/遠端變更 callback 在背景 thread 觸發，於此 marshal 回主執行緒。
        self.storage = GitSyncStorage(
            os.path.join(get_settings_dir(), "roster"),
            on_sync_state=self._on_sync_state,
            on_remote_change=self._on_remote_change, commit_behind=True)
        self.service = RosterService(self.storage)
        # ★上次沒完成的結算,開程式就用月檔收斂★(外審排班 P2-01):
        #   跨檔寫入無法原子,所以順序選成「月檔先、帳本後」——中斷後帳本只會
        #   落後,而它可以從月檔重算。這裡把它做掉,不必靠人記得。
        # 舊版寫出來的梯次沒有 id(切片格網以 id 當鍵 → 兩梯會互相覆蓋);
        # 補一個【確定性】的 id,兩台各自跑會得到同一份內容(外審 RS-21 P1-02)。
        # 上一次改名做到一半(斷電/被砍)→ 盤上一半舊一半新;往前做完
        # (改名對每個檔都是冪等的,見 `reconcile_pending_renames`)。
        try:
            self.service.reconcile_pending_renames()
        except Exception:
            logging.exception("[roster] 收斂未完成的改名失敗（不擋開啟）")
        try:
            self.service.migrate_legacy_clerk_batch_ids()
        except Exception:
            logging.exception("[roster] 舊梯次補 id 失敗（不擋開啟）")
        try:
            self.service.reconcile_pending_settles()
        except Exception:
            logging.exception("[roster] 收斂未完成的結算失敗（不擋開啟）")
        # 升級前就已經與實排不一致的帳本不會自己好 —— 用月檔重建一次
        # (外審 RS-21 P2-05;不是「蓋一顆識別上去」,見該方法說明)。
        try:
            self.service.migrate_legacy_ledger_digests()
        except Exception:
            logging.exception("[roster] 舊帳本分錄重建失敗（不擋開啟）")
        # 同理:梯次起始日改了、切片格網還沒跟著平移(外審次輪 P2-05)。
        # 格網若停在舊日期,那些格子會落在梯次涵蓋範圍外而被直接忽略 ——
        # 切片室整梯看起來沒開,而畫面上完全看不出來。
        try:
            self.service.reconcile_pending_grid_shifts()
        except Exception:
            logging.exception("[roster] 收斂未完成的格網平移失敗（不擋開啟）")
        # 跨機合併後才成立的名單衝突(兩台各改一個檔,git 乾淨合併但結果違規)
        # —— 開程式時記一筆,日排班分頁的警告面板也會顯示(外審 P2-03)。
        try:
            for _msg in self.service.validate_roster_identity_invariants():
                logging.warning("[roster] ★名單身分衝突★ %s", _msg)
        except Exception:
            logging.exception("[roster] 名單不變量檢查失敗（不擋開啟）")
        # [2026-07-13 使用者] 打開就預設【下個月】——通常打開排班程式就是要排下個月的班
        # （7 月開 → 顯示 8 月；12 月開 → 顯示隔年 1 月）。R/VS/PGY/Clerk 共用此月份。
        today = date.today()
        ny, nm = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        self.ym = f"{ny:04d}-{nm:02d}"

        self._build_ui()

    def _build_ui(self) -> None:
        # 先放最下面這一列，內容放不下時才不會把它擠掉
        bottom = ttk.Frame(self.root)
        bottom.pack(side="bottom", fill="x")
        # 同步狀態（跨機 git 同步）：預設空字串，由 _on_sync_state 更新。
        self._sync_label = ttk.Label(bottom, text="", anchor="w", style="Small.TLabel", foreground=theme.MUTED)
        self._sync_label.pack(side="left", padx=(6, 0))
        ttk.Label(bottom, text=f"v{CURRENT_VERSION}", anchor="e", style="Small.TLabel",
                  foreground=theme.MUTED).pack(side="right", padx=(0, 6))
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True)
        self._nb = nb
        self._containers: dict = {}
        self._builders: dict = {}
        self._built: dict = {}
        self._letters = glyph_warmup.Letters(os.path.join(get_settings_dir(), LETTERS_FILE))
        self._letters_kept: set[str] = set()

        # [2026-07-23 使用者整合] R+VS 合併為「值班排班」單一分頁（月曆每格顯示
        # 一線/三線、右側兩個結算）；PGY+Clerk 合併為「PGY/Clerk 排班」（本來就共用
        # day_slots，右側兩個統計）。
        specs = [
            (FIRST_TAB, self._build_duty),
            ("PGY / Clerk / 外訓 / 家醫科 排班", self._build_day),
            ("設定", self._build_settings),
        ]
        for name, builder in specs:
            cont = ttk.Frame(nb)
            nb.add(cont, text=name)
            self._containers[name] = cont
            self._builders[name] = builder
        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self._ensure_built(specs[0][0])   # 首頁先建好
        self.root.after(_PREPARE_EVERY_MS, self._prepare_tabs)
        self.root.after(300, lambda: glyph_warmup.start(self._letters, FIRST_TAB, first=False, rest=0.002))

    def _prepare_tabs(self) -> None:
        """沒有人在用電腦時，一次先建好一個分頁；第一次打開「設定」就不必等半秒。
        分頁顯示時本來就會重讀資料（`on_shown`），所以早一點建好，內容也不會是舊的。"""
        waiting = [name for name in self._builders if name not in self._built]
        if not waiting:
            return
        if get_idle_duration() >= _PREPARE_AFTER_IDLE_SEC:
            try:
                self._ensure_built(waiting[0])
            except Exception:  # noqa: BLE001 — 沒先建好也沒關係，使用者打開時會再建一次
                logging.warning("[分頁] 先建立「%s」失敗", waiting[0], exc_info=True)
                return
        self.root.after(_PREPARE_EVERY_MS, self._prepare_tabs)

    def _on_tab_changed(self, _event) -> None:
        try:
            name = self._nb.tab(self._nb.select(), "text")
        except tk.TclError:
            return
        self._ensure_built(name)
        inst = self._built.get(name)
        if hasattr(inst, "on_shown"):
            inst.on_shown()          # 切到 R/VS → 同步共用月份並重畫
        self.root.after(_LETTERS_AFTER_MS, self._remember_letters, name)

    def _remember_letters(self, name: str) -> None:
        """這一頁用到哪些字，記下來下次開程式先準備（`glyph_warmup`）；每頁一次就好。"""
        container = self._containers[name]
        if name not in self._letters_kept and container.winfo_ismapped():
            self._letters_kept.add(name)
            self._letters.keep(name, glyph_warmup.seen(self.root, [one for one in self._containers.values() if one is not container]))

    def _ensure_built(self, name: str) -> None:
        if name in self._built:
            return
        self._built[name] = self._builders[name](self._containers[name])

    def _build_settings(self, cont):
        tab = SettingsTab(cont, self.service, on_changed=self._on_settings_changed)
        tab.pack(fill="both", expand=True)
        self._settings_tab = tab
        return tab

    def _build_duty(self, cont):
        tab = CalendarDutyTab(cont, self.service, self)
        tab.pack(fill="both", expand=True)
        self._duty_tabs["rvs"] = tab
        return tab

    def _build_day(self, cont):
        tab = DayScheduleTab(cont, self.service, self)
        tab.pack(fill="both", expand=True)
        self._day_tabs["day"] = tab
        return tab

    def _on_settings_changed(self) -> None:
        """設定變動（名單/假日/週色/參數）→ 已建的 R/VS 分頁重畫。"""
        for tab in self._duty_tabs.values():
            try:
                tab.refresh()
            except Exception:
                logging.exception("[roster.ui] 設定變更後重繪失敗")

    # ── 跨機 git 同步 callback（背景 thread → marshal 回主執行緒）──────────
    def _on_sync_state(self, state: str, detail: str = "") -> None:
        """GitSyncStorage 回報同步狀態（背景 thread）→ 更新底部狀態列。"""
        try:
            self.root.after(0, lambda: self._apply_sync_state(state, detail))
        except (tk.TclError, RuntimeError):
            pass                                  # mainloop 已結束（關閉/flush 階段）

    def _apply_sync_state(self, state: str, detail: str) -> None:
        texts = {
            "ok": ("已同步", theme.MUTED),
            "offline": ("連不上，變更只存在這台電腦", theme.NEAR.ink),
            "behind": ("另一台也改過，下次存檔時合併", theme.NEAR.ink),
            "diverged": ("兩台改了同一份班表，沒有合併", theme.STOPPED.ink),
            "error": ("同步設定異常", theme.STOPPED.ink),
        }
        text, color = texts.get(state, (state, theme.MUTED))
        try:
            self._sync_label.config(text=text, foreground=color)
        except (tk.TclError, AttributeError):
            return
        if state == "diverged" and not self._diverged_warned:
            self._diverged_warned = True
            try:
                from tkinter import messagebox
                messagebox.showwarning(
                    "兩台電腦改了同一份班表",
                    "程式不知道該留哪一份，所以沒有合併，兩份都還在。\n\n"
                    "這台現在的修改只存在這台，另一台看不到。\n\n"
                    "請先只用一台排班，另一台不要再改，並通知開發者處理。\n\n"
                    "（給開發者：在這台的 settings/roster 執行 git pull --rebase 並解決衝突。）")
            except Exception:
                logging.debug("[roster.ui] 同步衝突提示失敗", exc_info=True)

    def _on_remote_change(self) -> None:
        """週期性 pull 抓到遠端新資料（背景 thread）→ 重畫所有已建分頁。"""
        try:
            self.root.after(0, self._refresh_all_tabs)
        except (tk.TclError, RuntimeError):
            pass

    def _refresh_all_tabs(self) -> None:
        for tab in list(self._duty_tabs.values()) + list(self._day_tabs.values()):
            try:
                tab.refresh()
            except Exception:
                logging.exception("[roster.ui] 遠端變更後重繪失敗")
        # ★[2026-08-02 補審] 設定分頁同樣讀 storage，而且它握著 config.json 的整份
        #   快照並【整包覆寫】——不重讀的話，使用者會對著舊名單編輯，下一次存檔就把
        #   剛同步進來的變更蓋掉（名單回退，帳本餘額還會被 _sync_ledger 作廢）。
        tab = getattr(self, "_settings_tab", None)
        if tab is not None:
            try:
                tab.on_shown()
            except Exception:
                logging.exception("[roster.ui] 遠端變更後設定分頁重讀失敗")


def main() -> None:
    # 清掉依賴安裝器可能殘留的 Tk 變數，避免背景執行緒 Variable.__del__ 崩潰。
    import gc
    gc.collect()

    set_dpi_awareness()
    set_app_user_model_id()

    # 單例：防雙開搶 log rotate / 排班檔寫入撞檔。
    # ★三態★(外審排班 P2-03):以前 mutex API 壞掉時一律當成「拿到了」——
    #   那是把【不知道】說成【安全】。排班程式是整批 whole-file writer 加一個
    #   git working tree,雙開的後果比一般 UI app 嚴重。
    #   ★這裡不 fail-closed★:單例壞掉時把使用者完全擋在門外(排不了班)代價
    #   更大,而「同時兩個 instance 各自整份覆寫」那條路已由 RS-1 的 CAS 擋住
    #   (寫回時會發現盤上不是自己讀到的那一份 → 重讀重套 / 拒絕)。
    #   所以:明確告訴使用者現在無法確認、附上復原指引,由人決定要不要繼續。
    # [第九輪 §4] 由 restart_self 帶起來的子行程:先回報「即將搶 mutex」(PRE-READY),父行程
    # 看到才放 mutex;重試窗放大(冷啟動仍 1.5s)。冷啟動沒有交握 → signal 是 no-op。
    restart_handshake_signal(HANDSHAKE_WAITING_MUTEX)
    _state = acquire_single_instance(SINGLE_INSTANCE_MUTEX, retry_sec=mutex_retry_sec())
    if _state == INSTANCE_ALREADY_RUNNING:
        # [外審 r10-2] 交握起來的子行程要靜默退出(理由同主程式:對話框要人工按掉,
        # 而重啟會重試 → 累積)。使用者自己開的(冷啟動)才需要被告知。
        if restart_handshake_active():
            logging.info("[單例] 交棒未成立(舊行程已收回單例)→ 本行程靜默結束")
            sys.exit(0)
        ctypes.windll.user32.MessageBoxW(
            0, "排班程式已在執行中。", WINDOW_TITLE, 0x40 | 0x1000)
        sys.exit(0)
    if _state == INSTANCE_UNKNOWN:
        logging.error("[單例] 無法確認是否已有另一個排班程式在執行"
                      "（mutex 機制異常）")
        if ctypes.windll.user32.MessageBoxW(
                0,
                "無法確認是否已經有另一個排班程式在執行（系統的單例機制異常）。"
                "\n\n若你確定沒有另一個視窗開著，可以按「確定」繼續；"
                "\n不確定的話請按「取消」，先關掉所有排班程式視窗、重開機後再試。"
                "\n\n"
                "（跨機同步的資料保護仍然有效：存檔時若發現內容已被別人改過，"
                "會重讀最新版再套用你的修改，不會直接覆蓋。）",
                WINDOW_TITLE, 0x30 | 0x1 | 0x1000) != 1:      # 1 = IDOK
            sys.exit(0)
    atexit.register(release_single_instance)

    root = tk.Tk()

    # 全域例外 → log，避免背景執行緒崩潰造成閃退（與主程式一致）。
    def _handle_exception(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            root.quit()
            return
        logging.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_tb))
    sys.excepthook = _handle_exception

    if hasattr(threading, "excepthook"):
        def _thread_excepthook(args):
            logging.error(
                "Uncaught exception in thread %s",
                getattr(args.thread, "name", "?"),
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )
        threading.excepthook = _thread_excepthook

    # Tk callback 例外進 log（否則進 stderr 黑洞）。
    try:
        from cmuh_common.tk_exception import install_tk_exception_handler
        install_tk_exception_handler(root)
    except Exception:
        logging.debug("Tk callback exception hook 安裝失敗", exc_info=True)

    try:
        app = ScheduleApp(root)
        # [第九輪 §4] mutex 已取得、主視窗建好 → 向父行程回報 READY(冷啟動時 no-op)。
        # [外審 r10-2] 送不到要留 CRITICAL(理由同主程式)。
        if restart_handshake_active() and not restart_handshake_signal(HANDSHAKE_READY):
            logging.critical('[交握] READY 送不到父行程 —— 本行程其實已就緒')
    except Exception:
        # [EH-03] 建構失敗原本只進 log(sys.excepthook)、視窗閃一下就消失,使用者一頭霧水(以為當機)。
        # 比照主程式 AutomationApp 建構的處理:記完整 traceback + 跳可見錯誤框提示看 log,再乾淨退出。
        logging.exception("排班程式初始化失敗 (ScheduleApp 建構)")
        try:
            ctypes.windll.user32.MessageBoxW(
                0, "排班程式初始化失敗，請查看 log 後重新啟動。", WINDOW_TITLE, 0x10)  # MB_ICONERROR
        except Exception:
            logging.debug("排班初始化失敗錯誤框顯示失敗", exc_info=True)
        sys.exit(1)
    _check_updates_in_background(root, app)

    logging.info("--- 排班程式骨架啟動 (v%s) ---", CURRENT_VERSION)
    _run_app(root, app)


def _run_app(root: tk.Tk, app: "ScheduleApp") -> None:
    """跑 mainloop，並在任何離開路徑（正常關閉 / KeyboardInterrupt / 自動更新
    restart_self 的 SystemExit 穿出 mainloop）都收尾。

    ★收尾方式取決於「有沒有接班的人」★——見下方註解(外審排班 P2-02)。
    """
    try:
        root.mainloop()
    finally:
        # ★兩種關閉要分開處理★(外審排班 P2-02)
        #   ① 因更新而重啟:`restart_self` 已經 spawn 了新行程,它只等 mutex
        #      1.5 秒。舊寫法「先放 mutex 再 flush」會讓新一代在舊的還在
        #      fetch/merge/push(離線可達 30 秒)時就開始 startup pull ——
        #      ★兩代同時操作同一個 `.git`★(working tree/index/HEAD),症狀是
        #      index.lock / pull failed / push 延遲。
        #      → 只做 `quiesce_local()`(停背景 pull + 本機 commit,不碰網路),
        #        放掉 mutex,剩下的 push 由新一代開機時補推。
        #   ② 一般關閉(使用者關視窗):★沒有接班的人★ —— 這時若不 push,本機
        #      的變更要等到下次有人打開這台的排班程式才會出去,他機看不到。
        #      → 照舊 `flush()` 推完再放 mutex。
        handing_over = bool(globals().get("_HANDING_OVER"))
        if handing_over:
            # 交棒的收斂與釋放已經在 `_handover_and_restart` 做完(而且順序
            # 有時間預算,見那裡的說明)——這裡不要再碰 git,repo 現在是新
            # 行程的。`release_single_instance` 冪等,再叫一次是 no-op。
            release_single_instance()
        else:
            try:
                app.storage.flush()
            except Exception:
                logging.debug("關閉前 git 同步 flush 失敗", exc_info=True)
            release_single_instance()
        logging.info("--- Script Finished ---")


if __name__ == "__main__":
    main()
