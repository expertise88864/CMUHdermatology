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
from tkinter import filedialog, font as tkfont, messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common.abbrev_engine import (
    AbbrevEngine,
    AbbrevConfig,
    DEFAULT_ITEMS as ABBREV_DEFAULT_ITEMS,
    IME_SKIP_NATIVE,
    MAX_ABBREV_LENGTH,
    ensure_config_file as ensure_abbrev_config_file,
    load_config as load_abbrev_config,
    render_expansion,
    save_config as save_abbrev_config,
    sort_abbrev_items,
    split_cursor_marker,
)
from cmuh_common.config_io import load_json_dict
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.paths import get_conf_path
from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import ScrollArea, px, section, wrap_to
from cmuh_common.ui_messages import UiStatusMessage, put_ui_message


class AbbrevTabMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主程式借用的東西。"""

    if TYPE_CHECKING:
        root: tk.Tk
        ui_queue: Any
        bg_executor: Any
        _abbrev_config_cache: Any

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
                    f"已關閉 {names}，避免同一段文字展開兩次。\n"
                    "想改用它的話，請先在「縮寫速寫」關閉「啟用縮寫速寫」，再打開它。",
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
                    "縮寫速寫暫停使用",
                    "讀不到縮寫設定檔（settings/abbrev_settings.json）。\n"
                    "請到「縮寫速寫」確認清單，再打開「啟用縮寫速寫」。",
                    level="error", auto_close_ms=8000)
            # [AB-08] load_abbrev_config 內部吞例外回 defaults、幾乎不 raise → 上面 except 是
            # 死路徑。改由 recovered_from_corrupt 旗標觸發提示：設定檔曾損壞、已 backup 為
            # .corrupt-* 並還原成預設，使用者才知道自訂縮寫可能要手動救回。
            if getattr(cfg, "recovered_from_corrupt", False):
                self._show_notice(
                    "縮寫清單換回預設內容",
                    "原本的設定檔壞了，你自己加的縮寫可能不見了。\n"
                    "壞掉的檔案留在 settings 資料夾（檔名有 .corrupt-）。請到「縮寫速寫」確認清單。",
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

    def _abbrev_save_and_reload(self, items=None) -> bool:
        """把 self._abbrev_config_cache 寫回檔，再重新 install；`items` 是新的清單，沒給就不變。

        沒存成時清單維持原樣並回 False：畫面上看到的一定是真的存好的。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return False
        before = cfg.items
        if items is not None:
            cfg.items = items
        try:
            save_abbrev_config(self._abbrev_settings_path(), cfg)
        except Exception:
            logging.exception("[abbrev] 存檔失敗")
            cfg.items = before
            messagebox.showerror("縮寫速寫", "沒有存好，縮寫維持原樣。\n設定檔可能正被別的程式使用，請等一下再試。")
            return False
        self._install_abbrev_listeners()
        return True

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
            messagebox.showerror("縮寫速寫", "匯出失敗，請看「設定」的「系統日誌」。")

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
        if cur is None:
            self._abbrev_config_cache = new_cfg
        if not self._abbrev_save_and_reload(new_cfg.items):
            self._abbrev_config_cache = cur
            return
        self._abbrev_list_changed()
        self._show_notice(f"已匯入 {len(new_cfg.items)} 筆縮寫", f"取代了原本的 {cur_n} 筆。")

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
            tree.insert('', 'end', iid=f"row_{idx}", values=(abbrev, expansion))
        self._abbrev_shorten()
        # 更新計數
        lbl = getattr(self, '_abbrev_count_label', None)
        if lbl is not None:
            try:
                lbl.config(text=f"{len(cfg.items)} 筆")
            except Exception:
                pass

    def _abbrev_shorten(self, _event=None) -> None:
        """內文放不下的，剪短並加「…」；欄位變寬變窄時重算。"""
        tree = self._abbrev_tree
        font, room = tkfont.Font(tree, ttk.Style(tree).lookup("Treeview", "font") or "TkDefaultFont"), tree.column("expansion", "width") - px(tree, 12)
        full = {str(it.get("abbrev", "")): " ".join(str(it.get("expansion", "")).split()) for it in self._abbrev_config_cache.items}
        for row in tree.get_children():
            text = full.get(str(tree.item(row, "values")[0]), "")
            if font.measure(text) > room > 0:
                few, many = 0, len(text)                    # 二分找放得下的長度
                while few < many:
                    middle = (few + many + 1) // 2
                    few, many = (middle, many) if font.measure(text[:middle] + "…") <= room else (few, middle - 1)
                text = text[:few] + "…"
            if tree.set(row, "expansion") != text:
                tree.set(row, "expansion", text)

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
        if not self._abbrev_save_and_reload():
            cfg.enabled = not cfg.enabled
            self.abbrev_enabled_var.set(cfg.enabled)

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

    # ── 右邊：直接改選到的那一筆，或新增一筆 ──
    def _abbrev_typed(self) -> tuple[str, str]:
        return self.abbrev_var.get().strip(), self.abbrev_text.get("1.0", "end-1c")

    def _abbrev_changed(self) -> bool:
        return self._abbrev_typed() != self._abbrev_opened

    def _abbrev_open(self, item: dict | None) -> None:
        """右邊換成這一筆；`None` 是新增。"""
        name, text = (str(item.get("abbrev", "")), str(item.get("expansion", ""))) if item else ("", "")
        self._abbrev_editing, self._abbrev_opened = name or None, (name, text)
        self.abbrev_var.set(name)
        self.abbrev_text.delete("1.0", "end")
        self.abbrev_text.insert("1.0", text)
        self._abbrev_title.configure(text=name or "新增縮寫")
        self._abbrev_look()

    def _abbrev_look(self) -> None:
        """打字時：下面的「今天會是」跟著變，改過才能儲存。"""
        text = self._abbrev_typed()[1]
        try:
            shown = split_cursor_marker(render_expansion(text))[0]
        except (OverflowError, ValueError):             # da+ 後面的天數太大
            shown = text
        self._abbrev_shown.configure(text=shown if shown != text else "")
        (self._abbrev_shown_title.grid if shown != text else self._abbrev_shown_title.grid_remove)()
        changed, many = self._abbrev_changed(), len(self._abbrev_tree.selection())
        for button in self._abbrev_buttons:
            button.state(["!disabled" if changed else "disabled"])
        self._abbrev_delete.configure(text=f"刪除選取的 {many} 筆" if many > 1 else "刪除這一筆")
        if many:
            self._abbrev_delete.pack(side="right")
        else:
            self._abbrev_delete.pack_forget()

    def _abbrev_leave(self) -> bool:
        """要換另一筆之前：打了還沒存的先問。回 False 就留在原來那一筆。"""
        if not self._abbrev_changed():
            return True
        answer = messagebox.askyesnocancel("縮寫速寫", f"「{self._abbrev_editing or '新增的縮寫'}」改過還沒儲存，要儲存嗎？")
        return False if answer is None else self._abbrev_save_item() if answer else True

    def _abbrev_new(self) -> None:
        if self._abbrev_leave():
            self._abbrev_tree.selection_set(())
            self._abbrev_open(None)
            self.abbrev_entry.focus_set()

    def _abbrev_picked(self, _event=None) -> None:
        """點了左邊一列。"""
        names = [str(self._abbrev_tree.item(one, "values")[0]) for one in self._abbrev_tree.selection()]
        if not names or self._abbrev_editing in names:
            self._abbrev_look()
            return
        if not self._abbrev_leave():
            self._abbrev_point(self._abbrev_editing)
            return
        self._abbrev_open(next((it for it in self._abbrev_config_cache.items if str(it.get("abbrev", "")) == names[0]), None))
        self._abbrev_point(names[0])                    # 剛才存過的話清單重排了

    def _abbrev_point(self, name: str | None) -> None:
        """清單上標出這一筆。"""
        tree = self._abbrev_tree
        rows = [one for one in tree.get_children() if str(tree.item(one, "values")[0]) == name]
        if rows != list(tree.selection()) and not (rows and rows[0] in tree.selection()):
            tree.selection_set(rows)
        if rows:
            tree.see(rows[0])

    def _abbrev_save_item(self) -> bool:
        """儲存右邊這一筆；沒存成時打好的字都留著。"""
        old = self._abbrev_editing
        name, err = self._abbrev_validate_input(*self._abbrev_typed(), ignore_dup=old)
        if err:
            messagebox.showwarning("縮寫速寫", err)
            return False
        items, new = self._abbrev_config_cache.items, {"abbrev": name, "expansion": self._abbrev_typed()[1]}
        known = any(str(it.get("abbrev", "")) == old for it in items)
        if not self._abbrev_save_and_reload(
                [{**it, **new} if str(it.get("abbrev", "")) == old else it for it in items] if known else [*items, new]):
            return False
        self._abbrev_open(new)
        self._abbrev_refresh_tree()
        self._abbrev_point(name)
        return True

    def _abbrev_discard(self) -> None:
        name, text = self._abbrev_opened
        self._abbrev_open({"abbrev": name, "expansion": text} if self._abbrev_editing else None)

    def _abbrev_delete_selected(self):
        tree = self._abbrev_tree
        names = {str(tree.item(one, "values")[0]).lower() for one in tree.selection()}
        if not names:
            messagebox.showinfo("縮寫速寫", "請先選擇要刪除的縮寫")
            return
        which = f"「{next(iter(names))}」" if len(names) == 1 else f"這 {len(names)} 筆縮寫"
        if not messagebox.askyesno("縮寫速寫", f"要刪除{which}嗎？"):
            return
        if self._abbrev_save_and_reload([it for it in self._abbrev_config_cache.items if str(it.get("abbrev", "")).lower() not in names]):
            self._abbrev_list_changed()

    def _abbrev_list_changed(self) -> None:
        """刪除、匯入、重設之後：清單重畫，右邊回到新增。"""
        self._abbrev_refresh_tree()
        self._abbrev_open(None)

    def _abbrev_reset_defaults(self):
        if not messagebox.askyesno(
            "縮寫速寫",
            "確定要把所有縮寫還原成內建預設？（你目前自訂的全部會被覆蓋）"
        ):
            return
        if self._abbrev_save_and_reload([dict(it) for it in ABBREV_DEFAULT_ITEMS]):
            self._abbrev_list_changed()

    def _create_abbrev_tab(self, abbrev_tab):
        # 載入設定（首次啟動會自動寫入預設檔）；掛縮寫時已經讀到的就用那一份
        cfg = getattr(self, "_abbrev_config_cache", None)
        try:
            cfg = cfg or ensure_abbrev_config_file(self._abbrev_settings_path())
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
        self.abbrev_var = tk.StringVar()
        self._abbrev_editing: str | None = None         # 右邊正在改的那一筆；None 是新增
        self._abbrev_opened = ("", "")

        # [2026-07-13 使用者] 中文組字中暫停、保留結尾空白、自動關閉其他縮寫軟體一律開啟，不再給勾選。
        # [AB-09 2026-09-03] 說明要講適用範圍：Windows 逐視窗記住中/英模式，使用者曾以為「只有 HIS 有效」。
        abbrev_tab.rowconfigure(1, weight=1)
        abbrev_tab.columnconfigure(0, weight=5, uniform="half")
        abbrev_tab.columnconfigure(1, weight=4, uniform="half")
        gap = px(abbrev_tab, 32)
        top = ttk.Frame(abbrev_tab)
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Checkbutton(top, style="Switch.TCheckbutton", variable=self.abbrev_enabled_var,
                        command=self._abbrev_on_toggle).pack(side="left", padx=(0, px(top, 6)))
        words = ttk.Frame(top)
        words.pack(side="left", fill="x", expand=True)
        section(words, "啟用縮寫速寫", "打縮寫再按空白鍵就會展開，所有程式都能用。沒反應時，按 Shift 切成英數再試。", first=True, below=0)

        # 左邊：清單
        left = ttk.Frame(abbrev_tab)
        left.grid(row=1, column=0, sticky="nsew", pady=(px(left, 20), 0), padx=(0, gap))
        head = ttk.Frame(left)
        head.pack(fill="x", pady=(0, px(left, 8)))
        ttk.Label(head, text="縮寫清單", style="Section.TLabel", padding=0).pack(side="left")
        self._abbrev_count_label = ttk.Label(head, text=f"{len(cfg.items)} 筆", style="Note.TLabel", padding=0)
        self._abbrev_count_label.pack(side="left", padx=px(left, 12))
        ttk.Button(head, text="新增縮寫", command=self._abbrev_new).pack(side="right")
        buttons = ttk.Frame(left)
        buttons.pack(side="bottom", fill="x", pady=(px(left, 6), px(left, 8)))
        # 換電腦時搬縮寫用（2026-06-11）
        for text, command in (("匯出設定", self._abbrev_export_settings), ("匯入設定", self._abbrev_import_settings),
                              ("重設為預設清單", self._abbrev_reset_defaults)):
            ttk.Button(buttons, text=text, style="Link.TButton", command=command).pack(side="left")
        table = ttk.Frame(left)
        table.pack(fill="both", expand=True)
        tree = self._abbrev_tree = ttk.Treeview(table, columns=("abbrev", "expansion"), show="headings", height=6)
        tree.heading("abbrev", text="縮寫", anchor="w")
        tree.heading("expansion", text="內文", anchor="w")
        tree.column("abbrev", width=px(tree, 82), anchor="w", stretch=False)
        tree.column("expansion", width=px(tree, 200), anchor="w", stretch=True)
        bar = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", self._abbrev_picked)
        tree.bind("<Configure>", self._abbrev_shorten)
        tree.bind("<Delete>", lambda _e: self._abbrev_delete_selected())

        # 右邊：選到的那一筆直接改，以及可以寫在內文裡的日期
        area = ScrollArea(abbrev_tab, 760)
        area.grid(row=1, column=1, sticky="nsew", pady=(px(area, 20), 0))
        self._abbrev_title = ttk.Label(area.body, text="新增縮寫", style="Section.TLabel", padding=0)
        self._abbrev_title.pack(anchor="w", pady=(px(area, 6), px(area, 12)))
        form = ttk.Frame(area.body)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        side = {"sticky": "nw", "padx": (0, px(form, 12))}
        ttk.Label(form, text="縮寫", style="Note.TLabel", padding=0).grid(row=0, column=0, pady=(px(form, 6), 0), **side)
        self.abbrev_entry = ttk.Entry(form, textvariable=self.abbrev_var, width=14)
        self.abbrev_entry.grid(row=0, column=1, sticky="w")
        ttk.Label(form, text="內文", style="Note.TLabel", padding=0).grid(row=1, column=0, pady=(px(form, 14), 0), **side)
        self.abbrev_text = tk.Text(form, wrap="word", height=6, width=10)
        self.abbrev_text.grid(row=1, column=1, sticky="ew", pady=px(form, 8))
        self._abbrev_shown_title = ttk.Label(form, text="今天會是", style="Note.TLabel", padding=0)
        self._abbrev_shown_title.grid(row=2, column=0, pady=(0, px(form, 8)), **side)
        self._abbrev_shown = ttk.Label(form, padding=0, justify="left")
        self._abbrev_shown.grid(row=2, column=1, sticky="ew", pady=(0, px(form, 8)))
        form.bind("<Configure>", lambda e: wrap_to(self._abbrev_shown, max(px(form, 100), e.width - self._abbrev_shown.winfo_x() - 2)))
        act = ttk.Frame(form)
        act.grid(row=3, column=1, sticky="ew")
        self._abbrev_buttons = [ttk.Button(act, text="儲存", style="Primary.TButton", command=self._abbrev_save_item),
                                ttk.Button(act, text="捨棄修改", command=self._abbrev_discard)]
        for button in self._abbrev_buttons:
            button.pack(side="left", padx=(0, px(act, 8)))
        self._abbrev_delete = ttk.Button(act, text="刪除這一筆", style="Link.TButton", command=self._abbrev_delete_selected)
        self.abbrev_var.trace_add("write", lambda *_a: self._abbrev_look())
        self.abbrev_text.bind("<<Modified>>", lambda _e: (self.abbrev_text.edit_modified(False), self._abbrev_look()))

        section(area.body, "內文裡可以寫的日期", "展開時換成當天的；要用小寫。")
        dates = ttk.Frame(area.body)
        dates.pack(fill="x")
        dates.columnconfigure(2, weight=1)
        self._abbrev_dates: list[tuple[str, ttk.Label]] = []
        for line, (token, meaning) in enumerate((
                ("da", "今天"), ("da1", "現在時間"), ("da2", "今天加現在時間"), ("da+7", "7 天後"), ("da-21", "21 天前"),
                ("da_zh", "今天，中文"), ("da_zh+7", "7 天後，中文"), ("da_zh-21", "21 天前，中文"))):
            if line:
                tk.Frame(dates, background=theme.HAIRLINE, height=1).grid(row=2 * line - 1, column=0, columnspan=3, sticky="ew")
            example = ttk.Label(dates, padding=(0, px(dates, 3)))
            for column, label in enumerate((ttk.Label(dates, text=token, padding=(0, px(dates, 3))),
                                            ttk.Label(dates, text=meaning, style="Note.TLabel", padding=(0, px(dates, 3))), example)):
                label.grid(row=2 * line, column=column, sticky="w", padx=(0, px(dates, 20)))
            self._abbrev_dates.append((token, example))
        dates.bind("<Map>", lambda _e: self._abbrev_show_dates())          # 每次打開這一頁都是當天的
        self._abbrev_show_dates()
        area.follow_wheel()

        self._abbrev_refresh_tree()
        self._abbrev_look()

    def _abbrev_show_dates(self) -> None:
        for token, label in self._abbrev_dates:
            label.configure(text=render_expansion(token))
