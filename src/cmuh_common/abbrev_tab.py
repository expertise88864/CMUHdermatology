# -*- coding: utf-8 -*-
"""主程式的「縮寫速寫」頁面，以及縮寫功能的掛載與停用。

使用者打縮寫加空白鍵就展開成整段文字。鍵盤攔截與展開本身在 `abbrev_engine`；
這裡負責三件事：
  * 頁面：清單、新增、編輯、匯入匯出；
  * 掛載：把引擎接上全域鍵盤 hook。主程式每次重掛熱鍵之後都要呼叫
    `_install_abbrev_listeners`，否則縮寫會在所有程式裡一起失效；
  * 禮讓：偵測到別的展開軟體時先關掉它或暫停自己，避免同一段文字展開兩次。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import re
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common.abbrev_engine import (
    AbbrevEngine,
    AbbrevConfig,
    DEFAULT_ITEMS as ABBREV_DEFAULT_ITEMS,
    IME_SKIP_NATIVE,
    MAX_ABBREV_LENGTH,
    ensure_config_file as ensure_abbrev_config_file,
    load_config as load_abbrev_config,
    save_config as save_abbrev_config,
    sort_abbrev_items,
)
from cmuh_common.config_io import load_json_dict
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.paths import get_conf_path
from cmuh_common.ui_messages import UiStatusMessage, put_ui_message
from cmuh_common.window_icon import apply_tk_window_icon as _apply_tk_window_icon


class AbbrevTabMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主程式借用的東西。"""

    if TYPE_CHECKING:
        root: tk.Tk
        ui_queue: Any
        bg_executor: Any

        def _bind_mousewheel_recursive(self, widget, handler) -> None: ...
        def _install_hotkey_heartbeat(self) -> None: ...
        def _show_notice(self, *args, **kwargs) -> None: ...

    def _abbrev_settings_path(self):
        return get_conf_path('abbrev_settings.json')

    def _ensure_abbrev_engine(self):
        """確保 abbrev_engine 物件存在；keyboard 模組未就緒時回 None。"""
        if not getattr(self, '_heavy_modules_ready', False):
            return None
        if hotkey_modules.keyboard is None:
            return None
        eng = getattr(self, 'abbrev_engine', None)
        if eng is None:
            eng = AbbrevEngine(hotkey_modules.keyboard)
            self.abbrev_engine = eng
            # [AB-09] 「因輸入法而跳過展開」要說出來:那是唯一會依當前視窗不同的
            # 閘門(HIS 展得開、瀏覽器展不開的來源),舊版完全沒有回饋。
            try:
                eng.set_ime_skip_notifier(self._on_abbrev_ime_skip)
            except Exception:
                logging.debug("[abbrev] 掛 IME 跳過通報失敗", exc_info=True)
            # [v6] 啟動週期監看：外部文字展開程式 (PhraseExpress 等) 出現/消失
            # 時自動暫停/恢復本程式縮寫
            if not getattr(self, '_abbrev_monitor_started', False):
                self._abbrev_monitor_started = True
                try:
                    self.root.after(180000, self._abbrev_monitor_external)
                except Exception:
                    logging.debug("[abbrev] 啟動 external monitor 失敗",
                                  exc_info=True)
        return eng

    def _on_abbrev_ime_skip(self, reason: str, abbrev: str) -> None:
        """縮寫因輸入法被跳過時的通報(★由 keyboard hook 執行緒呼叫★)。

        所以這裡★只能走 put_ui_message 佇列★,不可以直接碰 Tk 元件。
        引擎端已限流(同一原因每 60s 一次),這裡不再擋。
        """
        try:
            if reason == IME_SKIP_NATIVE:
                text = (f"狀態: 縮寫「{abbrev}」未展開 —— 這個視窗的輸入法在中文模式,"
                        "按 Shift 切成英數即可(輸入法模式是逐視窗記憶的)")
            else:
                text = f"狀態: 縮寫「{abbrev}」未展開 —— 輸入法組字中,打完這個字即可"
            put_ui_message(self.ui_queue, UiStatusMessage(text=text))
        except Exception:
            logging.debug("[abbrev] IME 跳過通報推送失敗", exc_info=True)

    def _maybe_warn_abbrev_external_conflict(self, ext: str | None) -> None:
        """縮寫啟用且偵測到其他展開器時，單次提示使用者目前本程式會暫停縮寫。"""
        if not ext or getattr(self, '_abbrev_external_warning_shown', False):
            return
        self._abbrev_external_warning_shown = True
        logging.warning("[abbrev] 偵測到外部縮寫/展開程式 '%s'，本程式縮寫暫停", ext)

        def _show_warning() -> None:
            if getattr(self, '_shutting_down', False):
                return
            try:
                messagebox.showwarning(
                    "偵測到其他縮寫軟體",
                    f"目前偵測到其他縮寫/文字展開軟體正在執行：{ext}\n\n"
                    "為避免同一段文字被重複展開，本程式縮寫功能會先暫停。\n"
                    "若要改用本程式縮寫，請先關閉該軟體，或到縮寫設定中手動開啟"
                    "「允許自動關閉其他縮寫軟體」。",
                    parent=getattr(self, "root", None),  # pyright: ignore[reportArgumentType]
                )
            except Exception:
                logging.debug("[abbrev] 外部縮寫提示顯示失敗", exc_info=True)

        try:
            self.root.after(0, _show_warning)
        except Exception:
            _show_warning()

    def _maybe_notify_abbrev_closed_external(self, closed) -> None:
        """[2026-06-08] 縮寫啟用且這次 install 真的自動關閉了其他展開軟體 → 主動跳提示
        告知使用者(預設開啟自動關閉，但要讓使用者知道剛剛關掉了什麼)。"""
        if not closed:
            return
        names = "、".join(str(c) for c in closed)
        logging.warning("[abbrev] 已自動關閉其他展開軟體 %s，改用本程式縮寫", names)

        def _show() -> None:
            if getattr(self, '_shutting_down', False):
                return
            try:
                self._show_notice(
                    "已切換為本程式縮寫",
                    f"偵測到其他縮寫/文字展開軟體（{names}），已自動關閉它、改用本程式縮寫，"
                    "避免同一段文字被重複展開。\n"
                    "若想改用該軟體：請先在「縮寫設定」關閉「啟用縮寫速寫」，再開啟該軟體。",
                    level="info", auto_close_ms=6000)
            except Exception:
                logging.debug("[abbrev] 自動關閉提示顯示失敗", exc_info=True)

        try:
            self.root.after(0, _show)
        except Exception:
            _show()

    def _abbrev_monitor_external(self):
        """[v6] 週期檢查外部文字展開程式 (PhraseExpress 等)。
        狀態改變 (出現/消失) → 重新 install (install 內部會依偵測結果決定
        掛 hook 或暫停)，避免雙重展開衝突。[perf r5] 每 ~180s 跑一次（v9 由 20s→60s，
        本輪 60s→180s：detect 走 psutil.process_iter 全行程列舉、跑在 Tk main thread，
        屬粗粒度防呆，使用者極少在 session 中途開關 PhraseExpress，降頻減少 UI thread 負擔）。
        """
        try:
            eng = getattr(self, 'abbrev_engine', None)
            cfg = getattr(self, '_abbrev_config_cache', None)
            if (eng is not None and cfg is not None and cfg.enabled
                    and not getattr(self, '_shutting_down', False)):
                from cmuh_common.abbrev_engine import detect_external_expander
                ext = detect_external_expander()
                last = getattr(self, '_abbrev_last_external', None)
                if ext != last:
                    # [fix B 2026-06-09] last 改由 install 完成後依「實際結果」更新
                    # (_finish_install_abbrev)：自動關閉成功 → last=None，對方若自動重啟，
                    # 下一輪 ext!=None 會再次處理(受 close 冷卻保護)。原本這裡直接記
                    # last=ext，自動關閉成功後對方重啟 → ext==last → 永不再處理 →
                    # 兩套縮寫並存、同段文字雙重展開。
                    if ext:
                        logging.info(
                            "[abbrev] 偵測到外部展開程式 '%s' → 重新評估"
                            "(依設定自動關閉或禮讓暫停)", ext)
                    else:
                        logging.info(
                            "[abbrev] 外部展開程式已關閉 → 恢復本程式縮寫")
                    self._install_abbrev_listeners()
        except Exception:
            logging.debug("[abbrev] external monitor 例外", exc_info=True)
        finally:
            # reschedule (即使這次例外也要繼續監看)
            if not getattr(self, '_shutting_down', False):
                try:
                    self.root.after(180000, self._abbrev_monitor_external)
                except Exception:
                    logging.debug("[abbrev] reschedule monitor 失敗",
                                  exc_info=True)

    def _install_abbrev_listeners(self):
        """依目前 cfg 掛上 hook。keyboard 未就緒會自動 noop。"""
        eng = self._ensure_abbrev_engine()
        if eng is None:
            return
        # 此處是「unhook_all 後重新掛載」的共同匯流點（所有解除全域 hook 的路徑
        # 之後都會呼叫到這）。順手重掛健康監看 heartbeat，確保它不會在 unhook_all
        # 後永久消失。heartbeat 與縮寫無關，獨立於 abbrev enabled 狀態。
        self._install_hotkey_heartbeat()
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            try:
                cfg = load_abbrev_config(self._abbrev_settings_path())
            except Exception:
                logging.exception("[abbrev] 載入設定失敗，使用空 cfg")
                cfg = AbbrevConfig()
                # [fix D] 設定損毀原本只寫 log 就靜默停用縮寫，使用者不知道 → 主動提示
                self._show_notice(
                    "縮寫設定載入失敗",
                    "縮寫設定檔讀取失敗，縮寫功能已暫停。\n"
                    "請開啟「縮寫設定」重新儲存一次，或檢查 settings/abbrev_settings.json。",
                    level="error", auto_close_ms=8000)
            # [AB-08] load_abbrev_config 內部吞例外回 defaults、幾乎不 raise → 上面 except 是
            # 死路徑。改由 recovered_from_corrupt 旗標觸發提示：設定檔曾損壞、已 backup 為
            # .corrupt-* 並還原成預設，使用者才知道自訂縮寫可能要手動救回。
            if getattr(cfg, "recovered_from_corrupt", False):
                self._show_notice(
                    "縮寫設定曾損壞",
                    "縮寫設定檔內容損壞，已備份為 .corrupt-* 並還原成預設。\n"
                    "自訂縮寫可能遺失，請開啟「縮寫設定」重新確認，"
                    "或從 settings/ 的 .corrupt-* 備份手動還原。",
                    level="warn", auto_close_ms=8000)
            # [AB-04/codex P1] 設定「持續讀取失敗」回的是 fallback 預設 → 不可快取為權威
            # （否則日後存檔會用預設覆寫使用者好檔）。本次仍以 cfg 掛載（多半停用），但不快取，
            # 下輪 _install_abbrev_listeners 會重載重試，鎖解除後即恢復真正的設定。
            if getattr(cfg, "load_failed", False):
                logging.warning("[abbrev] 設定載入持續失敗，本次不快取，下輪重試")
            else:
                self._abbrev_config_cache = cfg
        # [fix A 2026-06-09] 自動關閉外部展開程式的 taskkill(最壞 3s/個)不可在 Tk UI
        # thread 跑(monitor/設定儲存/guardian 重掛都在 UI thread 呼叫本函式)。偵測到
        # 「可自動關閉」的展開程式時 → 先丟背景執行緒把 taskkill 做完，再回 UI thread
        # 掛 hook；其他情況(無外部程式/只剩 AHK)維持原同步路徑(engine 內部不會 taskkill)。
        try:
            if (cfg.enabled and cfg.close_external_expander
                    and not getattr(self, '_abbrev_bg_close_running', False)):
                from cmuh_common.abbrev_engine import (
                    detect_external_expander, is_auto_closable)
                _ext = detect_external_expander()
                if _ext and is_auto_closable(_ext):
                    self._abbrev_bg_close_running = True

                    def _bg_close():
                        closed = []
                        try:
                            from cmuh_common.abbrev_engine import (
                                close_auto_closable_expanders)
                            closed = close_auto_closable_expanders()
                        except Exception:
                            logging.debug("[abbrev] 背景關閉外部展開程式例外",
                                          exc_info=True)

                        def _finish(closed=closed):
                            self._abbrev_bg_close_running = False
                            self._finish_install_abbrev(eng, cfg, pre_closed=closed)
                        try:
                            self.root.after(0, _finish)
                        except Exception:
                            self._abbrev_bg_close_running = False
                    # [review C 2026-06-12] submit 可能被 BoundedExecutor 拒絕；原本被
                    # 外層 except 吃掉但旗標已設 True 且永不重置 → 整個 session 的背景
                    # 關閉路徑永久停用。失敗時重置旗標並 fall through 同步收尾路徑。
                    try:
                        self.bg_executor.submit(_bg_close)
                        return
                    except Exception:
                        self._abbrev_bg_close_running = False
                        logging.warning("[abbrev] 背景關閉任務提交失敗，改走同步路徑",
                                        exc_info=True)
        except Exception:
            logging.debug("[abbrev] 背景關閉前置判斷例外", exc_info=True)
        self._finish_install_abbrev(eng, cfg)

    def _finish_install_abbrev(self, eng, cfg, pre_closed=None):
        """install 的收尾(掛 hook + 依實際結果跳提示/警告 + 同步監看狀態)。
        pre_closed: [fix A] 背景執行緒已先關閉的展開程式清單(供跳提示)。"""
        try:
            eng.install(cfg)
            if cfg.enabled:
                # [2026-06-08] 若這次自動關閉了其他展開軟體 → 主動跳提示告知
                closed = list(pre_closed or []) + list(
                    getattr(eng, '_closed_expanders', None) or [])
                self._maybe_notify_abbrev_closed_external(closed)
                self._maybe_warn_abbrev_external_conflict(
                    getattr(eng, '_external_expander', None))
            # [fix B] 監看狀態同步：記「install 後的實際狀態」(自動關閉成功=None)。
            # 對方自動重啟時 ext!=None 才會再次觸發處理；冷卻保護避免無限互殺。
            self._abbrev_last_external = getattr(eng, '_external_expander', None)
        except Exception:
            logging.exception("[abbrev] install 失敗")

    def _uninstall_abbrev_listeners(self):
        eng = getattr(self, 'abbrev_engine', None)
        if eng is None:
            return
        try:
            eng.uninstall()
        except Exception:
            logging.debug("[abbrev] uninstall 失敗", exc_info=True)

    def _abbrev_save_and_reload(self):
        """把 self._abbrev_config_cache 寫回檔，再重新 install。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return
        try:
            save_abbrev_config(self._abbrev_settings_path(), cfg)
        except Exception:
            logging.exception("[abbrev] 存檔失敗")
            messagebox.showerror("縮寫速寫", "設定存檔失敗，請查看系統日誌。")
            return
        self._install_abbrev_listeners()

    def _abbrev_export_settings(self):
        """[新功能 2026-06-11] 匯出縮寫設定到使用者選的 json(換電腦搬設定用)。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None or not cfg.items:
            messagebox.showwarning("縮寫速寫", "目前沒有可匯出的縮寫。")
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="匯出縮寫設定",
            defaultextension=".json",
            initialfile=f"abbrev_settings_{date.today().isoformat()}.json",
            filetypes=[("JSON 設定檔", "*.json")])
        if not path:
            return
        try:
            save_abbrev_config(path, cfg)
            messagebox.showinfo(
                "縮寫速寫", f"已匯出 {len(cfg.items)} 筆縮寫到：\n{path}")
        except Exception:
            logging.exception("[abbrev] 匯出失敗")
            messagebox.showerror("縮寫速寫", "匯出失敗，請查看系統日誌。")

    def _abbrev_import_settings(self):
        """[新功能 2026-06-11] 從 json 匯入縮寫清單(完整取代、匯入前確認)。
        只取代縮寫項目；enabled/IME/自動關閉等開關維持本機現值(那些是機台偏好)。
        先驗證檔案確實含 items 清單，避免亂選檔案被 load 的預設值機制靜默變成
        「匯入了內建預設清單」。"""
        path = filedialog.askopenfilename(
            parent=self.root, title="匯入縮寫設定",
            filetypes=[("JSON 設定檔", "*.json"), ("所有檔案", "*.*")])
        if not path:
            return
        try:
            raw = load_json_dict(path, {}, merge_defaults=False)
        except Exception:
            raw = {}
        if (not isinstance(raw, dict)
                or not isinstance(raw.get("items"), list)
                or not raw.get("items")):
            messagebox.showerror(
                "縮寫速寫", "檔案格式不正確（找不到縮寫項目清單），已取消匯入。")
            return
        try:
            # 走既有驗證/去重/排序；persist_migrations=False 唯讀解析 ——
            # 匯入來源檔(可能是使用者 USB 上的備份)不可被遷移寫回改動。
            new_cfg = load_abbrev_config(path, persist_migrations=False)
        except Exception:
            logging.exception("[abbrev] 匯入解析失敗")
            messagebox.showerror("縮寫速寫", "檔案無法解析為縮寫設定，已取消匯入。")
            return
        if not new_cfg.items:
            messagebox.showwarning("縮寫速寫", "檔案內沒有有效縮寫項目，已取消匯入。")
            return
        cur = getattr(self, '_abbrev_config_cache', None)
        cur_n = len(cur.items) if cur is not None else 0
        if not messagebox.askyesno(
                "確認匯入",
                f"將以匯入檔的 {len(new_cfg.items)} 筆縮寫「完整取代」目前的 "
                f"{cur_n} 筆。\n\n確定要匯入嗎？\n（建議先用「匯出設定」備份目前清單）"):
            return
        if cur is not None:
            cur.items = new_cfg.items
        else:
            self._abbrev_config_cache = new_cfg
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()
        messagebox.showinfo("縮寫速寫", f"已匯入 {len(new_cfg.items)} 筆縮寫。")

    def _abbrev_refresh_tree(self):
        tree = getattr(self, '_abbrev_tree', None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return
        # 排序：縮寫字首 A -> Z，方便編輯時快速定位。
        items = sort_abbrev_items(cfg.items)
        for idx, it in enumerate(items):
            abbrev = str(it.get('abbrev', ''))
            expansion = str(it.get('expansion', ''))
            display = expansion if len(expansion) <= 80 else expansion[:77] + '...'
            tree.insert('', 'end', iid=f"row_{idx}", values=(abbrev, display))
        # 更新計數
        lbl = getattr(self, '_abbrev_count_label', None)
        if lbl is not None:
            try:
                lbl.config(text=f"共 {len(cfg.items)} 筆")
            except Exception:
                pass

    def _abbrev_on_toggle(self):
        """啟用 checkbox 變動時即時存檔 + reload。
        [2026-07-13 使用者] IME 暫停/保留結尾空白/自動關閉其他縮寫軟體不再讓使用者勾選，
        一律固定開啟（from_dict 已強制 True），這裡只同步「啟用」開關。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return
        cfg.enabled = bool(self.abbrev_enabled_var.get())
        cfg.skip_when_ime_active = True
        cfg.preserve_trailing_space = True
        cfg.close_external_expander = True
        self._abbrev_save_and_reload()

    def _abbrev_validate_input(self, abbrev_text, expansion_text, *, ignore_dup=None):
        """回傳 (abbrev_clean, error_msg)。error_msg=None 表示通過。"""
        abbrev = (abbrev_text or '').strip()
        if not abbrev:
            return abbrev, "縮寫不可為空"
        # 限制：只能英數，避免和 token regex 衝突
        if not re.fullmatch(r"[A-Za-z0-9]+", abbrev):
            return abbrev, "縮寫只能用英數字（不可有空白或符號）"
        if len(abbrev) > MAX_ABBREV_LENGTH:
            return abbrev, f"縮寫不可超過 {MAX_ABBREV_LENGTH} 個字元"
        if (expansion_text or '') == '':
            return abbrev, "展開內文不可為空"
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is not None:
            key = abbrev.lower()
            for it in cfg.items:
                if str(it.get('abbrev', '')).lower() == key and key != (ignore_dup or '').lower():
                    return abbrev, f"縮寫 '{abbrev}' 已存在"
        return abbrev, None

    def _abbrev_add_item(self):
        abbrev = self.abbrev_new_abbrev_var.get()
        expansion = self.abbrev_new_expansion_text.get("1.0", "end-1c")
        abbrev_clean, err = self._abbrev_validate_input(abbrev, expansion)
        if err:
            messagebox.showwarning("縮寫速寫", err)
            return
        cfg = self._abbrev_config_cache
        cfg.items.append({"abbrev": abbrev_clean, "expansion": expansion})
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()
        self.abbrev_new_abbrev_var.set("")
        self.abbrev_new_expansion_text.delete("1.0", "end")

    def _abbrev_delete_selected(self):
        tree = self._abbrev_tree
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("縮寫速寫", "請先選擇要刪除的縮寫")
            return
        cfg = self._abbrev_config_cache
        to_delete: set[str] = set()
        for iid in sel:
            try:
                abbrev = tree.item(iid, 'values')[0]
                to_delete.add(str(abbrev).lower())
            except Exception:
                continue
        if not to_delete:
            return
        if not messagebox.askyesno("縮寫速寫", f"確定刪除 {len(to_delete)} 筆縮寫？"):
            return
        cfg.items = [it for it in cfg.items
                     if str(it.get('abbrev', '')).lower() not in to_delete]
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()

    def _abbrev_edit_selected(self, event=None):
        tree = self._abbrev_tree
        sel = tree.selection()
        if not sel:
            return
        iid = sel[0]
        try:
            abbrev = tree.item(iid, 'values')[0]
        except Exception:
            return
        cfg = self._abbrev_config_cache
        target = None
        for it in cfg.items:
            if str(it.get('abbrev', '')).lower() == str(abbrev).lower():
                target = it
                break
        if target is None:
            return
        self._open_abbrev_editor(target)

    def _open_abbrev_editor(self, item_ref):
        """彈出編輯視窗。item_ref 是 cfg.items 中的 dict（原地修改）。"""
        dlg = tk.Toplevel(self.root)
        dlg.title("編輯縮寫")
        dlg.transient(self.root)
        dlg.grab_set()
        try:
            _apply_tk_window_icon(dlg)
        except Exception:
            pass
        dlg.resizable(True, True)
        dlg.geometry("560x360")

        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill='both', expand=True)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(1, weight=1)

        ttk.Label(frm, text="縮寫:", font=("Microsoft JhengHei UI", 10)).grid(row=0, column=0, sticky='w', padx=(0, 6), pady=(0, 6))
        abbrev_var = tk.StringVar(value=str(item_ref.get('abbrev', '')))
        abbrev_entry = ttk.Entry(frm, textvariable=abbrev_var, font=("Consolas", 12), width=18)
        abbrev_entry.grid(row=0, column=1, sticky='ew', pady=(0, 6))

        ttk.Label(frm, text="展開內文:", font=("Microsoft JhengHei UI", 10)).grid(row=1, column=0, sticky='nw', padx=(0, 6))
        text_widget = tk.Text(frm, wrap='word', font=("Microsoft JhengHei UI", 11), height=8)
        text_widget.grid(row=1, column=1, sticky='nsew')
        text_widget.insert("1.0", str(item_ref.get('expansion', '')))

        scrollbar = ttk.Scrollbar(frm, orient='vertical', command=text_widget.yview)
        scrollbar.grid(row=1, column=2, sticky='ns')
        text_widget.configure(yscrollcommand=scrollbar.set)

        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(10, 0))

        def on_save():
            new_abbrev = abbrev_var.get()
            new_expansion = text_widget.get("1.0", "end-1c")
            cleaned, err = self._abbrev_validate_input(
                new_abbrev, new_expansion,
                ignore_dup=str(item_ref.get('abbrev', '')))
            if err:
                messagebox.showwarning("縮寫速寫", err, parent=dlg)
                return
            item_ref['abbrev'] = cleaned
            item_ref['expansion'] = new_expansion
            self._abbrev_save_and_reload()
            self._abbrev_refresh_tree()
            dlg.destroy()

        def on_cancel():
            dlg.destroy()

        ttk.Button(btn_frame, text="儲存", command=on_save).pack(side='right', padx=(6, 0))
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side='right')

        abbrev_entry.focus_set()

    def _abbrev_reset_defaults(self):
        if not messagebox.askyesno(
            "縮寫速寫",
            "確定要把所有縮寫還原成內建預設？（你目前自訂的全部會被覆蓋）"
        ):
            return
        cfg = self._abbrev_config_cache
        cfg.items = [dict(it) for it in ABBREV_DEFAULT_ITEMS]
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()

    def _create_abbrev_tab(self, abbrev_tab):
        # 載入設定（首次啟動會自動寫入預設檔）
        try:
            cfg = ensure_abbrev_config_file(self._abbrev_settings_path())
        except Exception:
            logging.exception("[abbrev] 建立設定檔失敗，改用記憶體預設值")
            cfg = AbbrevConfig(
                enabled=False,
                skip_when_ime_active=True,
                preserve_trailing_space=True,
                items=[dict(it) for it in ABBREV_DEFAULT_ITEMS],
            )
        self._abbrev_config_cache = cfg

        # 控制變數（[2026-07-13 使用者] IME暫停/保留結尾空白/自動關閉其他縮寫軟體不再給勾選，固定開啟）
        self.abbrev_enabled_var = tk.BooleanVar(value=cfg.enabled)
        self.abbrev_new_abbrev_var = tk.StringVar()

        # [2026-06-15] 整頁可捲動:原本「動態日期 token」說明在最底,視窗不夠高時
        # 被截掉看不到下半。改與「設定」頁相同作法,用 Canvas 包一層可垂直捲動內容區。
        _abbrev_canvas = tk.Canvas(abbrev_tab, highlightthickness=0)
        _abbrev_sb = ttk.Scrollbar(abbrev_tab, orient="vertical",
                                   command=_abbrev_canvas.yview)
        _body = ttk.Frame(_abbrev_canvas)
        _body.bind("<Configure>", lambda e: _abbrev_canvas.configure(
            scrollregion=_abbrev_canvas.bbox("all")))
        _body_win = _abbrev_canvas.create_window((0, 0), window=_body, anchor="nw")
        _abbrev_canvas.bind("<Configure>", lambda e: _abbrev_canvas.itemconfig(
            _body_win, width=e.width))
        _abbrev_canvas.configure(yscrollcommand=_abbrev_sb.set)
        _abbrev_canvas.pack(side="left", fill="both", expand=True)
        _abbrev_sb.pack(side="right", fill="y")

        # 上方控制列
        ctrl_frame = ttk.LabelFrame(_body, text="總開關")
        ctrl_frame.pack(fill='x', pady=(0, 8))
        row1 = ttk.Frame(ctrl_frame)
        row1.pack(fill='x', padx=10, pady=(6, 2))
        ttk.Checkbutton(
            row1, text="啟用縮寫速寫（打縮寫 + 空白鍵自動展開）",
            variable=self.abbrev_enabled_var,
            command=self._abbrev_on_toggle,
        ).pack(side='left')
        self._abbrev_count_label = ttk.Label(
            row1, text=f"共 {len(cfg.items)} 筆", foreground="#607D8B")
        self._abbrev_count_label.pack(side='right')

        # [2026-07-13 使用者] 三項行為（中文組字中暫停、保留結尾空白、自動關閉其他縮寫
        # 軟體）啟用縮寫速寫後一律自動開啟；不再顯示勾選，也不顯示說明文字。
        # [AB-09 2026-09-03] 但「適用範圍」要講:縮寫掛的是全域鍵盤 hook,HIS 以外
        # (瀏覽器、記事本、Word…)本來就會展開。使用者回報「只有 HIS 有效」,實際是
        # 上面那個「中文組字中暫停」——它★依當前視窗的輸入法模式★判斷,而 Windows
        # 是逐視窗記住中/英模式的。這一行是回答那個困惑,不是把設定選項加回來。
        ttk.Label(
            ctrl_frame,
            text=("適用於所有程式（瀏覽器、記事本、Word 等），不限 HIS。"
                  "若某個視窗打了縮寫沒反應，多半是該視窗的輸入法在中文模式——"
                  "按 Shift 切成英數即可（中/英模式是逐視窗記憶的）。"),
            foreground="#607D8B", wraplength=560, justify="left",
        ).pack(anchor='w', padx=10, pady=(0, 6))

        # 縮寫列表
        list_frame = ttk.LabelFrame(_body, text="縮寫清單（雙擊可編輯）")
        list_frame.pack(fill='both', expand=True, pady=(0, 8))

        tree_container = ttk.Frame(list_frame)
        tree_container.pack(fill='both', expand=True, padx=8, pady=(6, 6))

        columns = ("abbrev", "expansion")
        tree = ttk.Treeview(tree_container, columns=columns, show='headings', height=12)
        tree.heading("abbrev", text="縮寫")
        tree.heading("expansion", text="展開內文")
        tree.column("abbrev", width=110, anchor='w', stretch=False)
        tree.column("expansion", width=560, anchor='w', stretch=True)
        ysb = ttk.Scrollbar(tree_container, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=ysb.set)
        tree.pack(side='left', fill='both', expand=True)
        ysb.pack(side='right', fill='y')
        tree.bind("<Double-1>", self._abbrev_edit_selected)
        self._abbrev_tree = tree

        btn_row = ttk.Frame(list_frame)
        btn_row.pack(fill='x', padx=8, pady=(0, 6))
        ttk.Button(btn_row, text="編輯選取", command=self._abbrev_edit_selected).pack(side='left')
        ttk.Button(btn_row, text="刪除選取", command=self._abbrev_delete_selected).pack(side='left', padx=(6, 0))
        # [新功能 2026-06-11] 匯出/匯入：方便換電腦搬縮寫設定
        ttk.Button(btn_row, text="匯出設定", command=self._abbrev_export_settings).pack(side='left', padx=(18, 0))
        ttk.Button(btn_row, text="匯入設定", command=self._abbrev_import_settings).pack(side='left', padx=(6, 0))
        ttk.Button(btn_row, text="重設為預設清單", command=self._abbrev_reset_defaults).pack(side='right')

        # 新增區塊
        add_frame = ttk.LabelFrame(_body, text="新增縮寫")
        add_frame.pack(fill='x', pady=(0, 8))
        add_inner = ttk.Frame(add_frame)
        add_inner.pack(fill='x', padx=10, pady=8)
        add_inner.columnconfigure(1, weight=1)

        ttk.Label(add_inner, text="縮寫:", font=("Microsoft JhengHei UI", 10)).grid(
            row=0, column=0, sticky='w', padx=(0, 6))
        abbrev_entry = ttk.Entry(
            add_inner, textvariable=self.abbrev_new_abbrev_var,
            font=("Consolas", 12), width=14)
        abbrev_entry.grid(row=0, column=1, sticky='w', pady=(0, 4))

        ttk.Label(add_inner, text="展開內文:", font=("Microsoft JhengHei UI", 10)).grid(
            row=1, column=0, sticky='nw', padx=(0, 6), pady=(4, 0))
        expansion_text = tk.Text(
            add_inner, wrap='word', height=4,
            font=("Microsoft JhengHei UI", 11))
        expansion_text.grid(row=1, column=1, sticky='ew', pady=(4, 4))
        self.abbrev_new_expansion_text = expansion_text

        ttk.Button(add_inner, text="加入清單", command=self._abbrev_add_item).grid(
            row=2, column=1, sticky='e', pady=(4, 0))

        # token 說明區
        hint_frame = ttk.LabelFrame(_body, text="動態日期 token（可寫在「展開內文」裡）")
        hint_frame.pack(fill='x', pady=(0, 8))
        hint_text = (
            "  da        → 今日日期（斜線），例：(2026/5/27)\n"
            "  da1       → 現在時間，例：23:34\n"
            "  da2       → 今日日期 + 現在時間，例：(2026/5/27) 23:34\n"
            "  da+N      → 今日 + N 天（斜線），例：da+7 → (2026/6/3)\n"
            "  da-N      → 今日 - N 天（斜線），例：da-21 → (2026/5/6)\n"
            "  da_zh     → 今日日期（中文），例：2026年5月27日\n"
            "  da_zh+N   → 今日 + N 天（中文），例：da_zh+7 → 2026年6月3日\n"
            "  da_zh-N   → 今日 - N 天（中文），例：da_zh-21 → 2026年5月6日\n"
            "\n"
            "  - 觸發方式：打縮寫後直接按「空白鍵」自動展開。\n"
            "  - 大小寫不敏感（DA / Da / dA / da 都可以）。\n"
            "  - 中文輸入法組字中會盡量自動暫停；若仍誤觸，可暫時取消上方\n"
            "    「啟用縮寫速寫」即可。"
        )
        ttk.Label(hint_frame, text=hint_text, justify='left', foreground="#37474F",
                  font=("Consolas", 10)).pack(anchor='w', padx=10, pady=8)

        # 列表填資料
        self._abbrev_refresh_tree()

        # 滑鼠滾輪:整頁捲動;游標在縮寫清單(tree)上時改捲動清單本身。
        def _abbrev_wheel(event):
            _abbrev_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"
        self._bind_mousewheel_recursive(abbrev_tab, _abbrev_wheel)

        def _tree_wheel(event):
            tree.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"
        tree.bind("<MouseWheel>", _tree_wheel)
