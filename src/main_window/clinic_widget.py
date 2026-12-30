# -*- coding: utf-8 -*-
"""診間浮動小視窗：何時顯示、顯示哪些診間、位置與透明度的存取。

畫面本身在 `cmuh_common/floating_clinic.py`；這裡決定要給它什麼內容。資料來自
`clinic_tab` 抓到的燈號，本檔不自己上網。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING, Any

from cmuh_common.atomic_io import atomic_write_json as _atomic_write_json
from cmuh_common.clinic_state import CLINIC_ROOM_COUNT
from cmuh_common.config_io import load_json_dict
from cmuh_common.paths import get_conf_path
from cmuh_common.reg64_utils import reg64_slot_cn
from cmuh_common.ui_messages import put_ui_message, UiToggleFloatingClinicMessage

_SAVE_OPACITY_MS = 600


def _seen_at(result: dict) -> datetime | None:
    """這一筆是什麼時候查到的；拿舊資料頂著、又沒有留下時間時回 None。"""
    if not result.get("from_cache"):
        return datetime.now()
    try:
        return datetime.fromisoformat(str(result.get("saved_at") or ""))
    except ValueError:
        return None


class ClinicWidgetMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主視窗借用的東西。"""

    _opacity_save_id = ""

    if TYPE_CHECKING:
        _floating_error_streak: dict
        _floating_status_by_room: dict
        _reg64_room_reachable: dict
        clinic_room_vars: Any
        clinic_widget_mode: Any
        floating_clinic_opacity: Any
        floating_clinic_win: Any
        root: Any
        ui_queue: Any

        def _fill_diagnoses(self) -> None: ...
        def _prepare_diagnoses(self) -> None: ...

    # ─── 浮動門診動態小視窗 ────────────────────────────────────────────
    @staticmethod
    def _normalize_widget_mode(mode):
        """門診動態顯示方式正規化:只認 off / floating。
        [2026-06-19] 邊緣常駐條(appbar)已移除(保留空間會與強制近全螢幕的醫囑系統衝突)
        → 舊設定 "appbar" 一律遷移為 "floating"。"""
        m = str(mode).strip().lower() if mode is not None else "off"
        if m == "appbar":
            return "floating"
        return m if m in ("off", "floating") else "off"

    def _load_floating_clinic_settings(self):
        defaults = {"mode": "off", "opacity": 0.85, "geometry": ""}
        try:
            cfg = load_json_dict(
                get_conf_path('floating_clinic_settings.json'), dict(defaults))
        except Exception:
            logging.debug("[浮動門診] 讀取設定失敗", exc_info=True)
            cfg = dict(defaults)
        # 欄位型別正規化:設定檔可能被手改成壞值(opacity=null/字串),__init__ 會直接
        # float() → 不正規化會在建構期就炸掉整個程式。clamp_opacity 對壞值回 0.85。
        from cmuh_common.floating_clinic import clamp_opacity
        cfg["opacity"] = clamp_opacity(cfg.get("opacity"))
        # 顯示方式:相容舊版只有 "enabled" 布林的設定檔 → 推導 mode;舊 "appbar" → "floating"。
        _mode = cfg.get("mode")
        if _mode in ("off", "floating", "appbar"):
            _mode = self._normalize_widget_mode(_mode)   # appbar 一律遷移為 floating
        else:
            _mode = "floating" if bool(cfg.get("enabled", False)) else "off"
        cfg["mode"] = _mode
        if not isinstance(cfg.get("geometry"), str):
            cfg["geometry"] = ""
        return cfg

    def _save_floating_clinic_settings(self):
        try:
            cfg = {
                "mode": self._normalize_widget_mode(self.clinic_widget_mode.get()),
                "opacity": round(float(self.floating_clinic_opacity.get()), 2),
                "geometry": self._floating_clinic_settings.get("geometry", ""),
            }
            self._floating_clinic_settings = cfg
            _atomic_write_json(get_conf_path('floating_clinic_settings.json'), cfg)
        except Exception:
            logging.debug("[浮動門診] 儲存設定失敗", exc_info=True)

    def _on_floating_clinic_geometry(self, geometry):
        # 視窗關閉/銷毀時回呼;先存起來,下次 save 時寫檔
        self._floating_clinic_settings["geometry"] = geometry

    def _on_floating_clinic_user_closed(self):
        # 使用者按了視窗右上角 X → 顯示方式改 off、存檔、銷毀視窗
        try:
            self.clinic_widget_mode.set("off")
        except Exception:
            pass
        self._save_floating_clinic_settings()
        self._close_floating_clinic()

    def _open_floating_clinic(self):
        if getattr(self, "_shutting_down", False):
            return  # 結束中不可再開窗(延後排程的回呼若在清理後觸發)
        if getattr(self, "floating_clinic_win", None) is not None:
            try:
                if self.floating_clinic_win.exists():
                    return
            except Exception:
                pass
        try:
            from cmuh_common import floating_clinic
            self.floating_clinic_win = floating_clinic.ClinicFloatingWindow(
                self.root,
                opacity=float(self.floating_clinic_opacity.get()),
                geometry=self._floating_clinic_settings.get("geometry", ""),
                on_close=self._on_floating_clinic_user_closed,
                on_geometry_change=self._on_floating_clinic_geometry,
                on_diagnoses=self._fill_diagnoses,
            )
            self._floating_clinic_tick()
            self.root.after(3000, self._prepare_diagnoses)          # 等視窗畫好、其他啟動工作先跑
        except Exception:
            logging.debug("[浮動門診] 開啟視窗失敗", exc_info=True)
            self.floating_clinic_win = None

    def _close_floating_clinic(self):
        if getattr(self, "floating_clinic_tick_id", None):
            try:
                self.root.after_cancel(self.floating_clinic_tick_id)
            except Exception:
                pass
            self.floating_clinic_tick_id = None
        if getattr(self, "floating_clinic_win", None):
            try:
                self.floating_clinic_win.destroy()
            except Exception:
                pass
            self.floating_clinic_win = None

    def _floating_clinic_tick(self):
        if getattr(self, "_shutting_down", False):
            return
        win = getattr(self, "floating_clinic_win", None)
        try:
            if not win or not win.exists():
                return
        except Exception:
            return
        try:
            # [2026-06-19] 直接顯示輪詢到的「正在看診中的時段」(含早診拖班,見
            # _collect_widget_room_status / _overrun_effective_tc);已關診的診間會被隱藏。
            win.update_rooms(self._collect_widget_room_status())
            win.lift_to_top()
        except Exception:
            logging.debug("[浮動門診] tick 更新失敗", exc_info=True)
        finally:
            # 永遠重新排程,讓暫時性錯誤不會殺掉整個迴圈
            try:
                if not getattr(self, "_shutting_down", False) and win and win.exists():
                    self.floating_clinic_tick_id = self.root.after(
                        15000, self._floating_clinic_tick)
            except Exception:
                pass

    def _request_floating_clinic_toggle(self):
        """Keyboard callback: enqueue only; never touch Tk from its worker thread."""
        if not getattr(self, '_shutting_down', False):
            put_ui_message(self.ui_queue, UiToggleFloatingClinicMessage())

    def _toggle_floating_clinic(self):
        """Toggle the same setting used by the checkbox and window close button."""
        if getattr(self, '_shutting_down', False):
            return
        mode = self._normalize_widget_mode(self.clinic_widget_mode.get())
        self.clinic_widget_mode.set("off" if mode == "floating" else "floating")
        self._apply_clinic_widget_mode()

    def _apply_clinic_widget_mode(self):
        """依目前選的顯示方式(off/floating)開關浮動視窗。"""
        if getattr(self, "_shutting_down", False):
            return  # 結束中:延後排程的此回呼若在 _cleanup_for_exit 後才觸發,不可再開窗
        mode = self._normalize_widget_mode(self.clinic_widget_mode.get())
        try:
            if mode == "floating":
                self._open_floating_clinic()
            else:  # off
                self._close_floating_clinic()
        except Exception:
            logging.debug("[門診小工具] 切換顯示方式失敗", exc_info=True)
        self._save_floating_clinic_settings()

    def _set_floating_clinic_opacity(self, *args):
        try:
            win = getattr(self, "floating_clinic_win", None)
            if win and win.exists():
                win.set_opacity(float(self.floating_clinic_opacity.get()))
            if self._opacity_save_id:            # 拉的時候每一格都會來，停下來才存一次
                self.root.after_cancel(self._opacity_save_id)
            self._opacity_save_id = self.root.after(_SAVE_OPACITY_MS, self._save_opacity)
        except Exception:
            logging.debug("[門診小工具] 調整透明度失敗", exc_info=True)

    def _save_opacity(self) -> None:
        self._opacity_save_id = ""
        self._save_floating_clinic_settings()

    def _collect_widget_room_status(self):
        """收集要餵給浮動視窗的各診間狀態:直接顯示輪詢到的「正在看診中的時段」
        (含早診拖班 → 持續顯示早診直到關診)。已關診的診間由 should_show_room 隱藏。"""
        from cmuh_common import floating_clinic
        rooms = []
        seen = set()      # (診間, 時段) —— 同一格診間設兩次時不要畫出兩張一樣的卡
        extras = dict(getattr(self, "_floating_extra_status_by_room", {}) or {})
        for i in range(CLINIC_ROOM_COUNT):
            try:
                code = self.clinic_room_vars[i].get().strip()
            except Exception:
                continue
            if not code:
                continue
            rs = self._floating_status_by_room.get(code)
            if rs is None:
                rs = floating_clinic.RoomStatus(room=code, light="")  # 還沒輪到 → pending
            key = (str(rs.room), str(rs.slot or ""))
            if key not in seen:
                seen.add(key)
                rooms.append(rs)
            # ★[2026-09-02 使用者] 拖班診間【目前這一節】緊接在它自己後面★
            #   (例:101 下午拖班 → 「101 下午」之後接一張「101 晚上」)。
            #   它不佔五格中的任何一格,所以 102/105 都不會被擠掉。
            ex = extras.get(code)
            if ex is not None:
                ex_key = (str(ex.room), str(ex.slot or ""))
                if ex_key not in seen:
                    seen.add(ex_key)
                    rooms.append(ex)
        return rooms

    def _floating_network_seems_up(self, exclude_room):
        """是否有【其他】診間本輪 reg64 可達(見 _update_clinic_lights_loop 預掃 _reg64_room_reachable:
        非 backoff stale fallback、非錯誤/逾時)→ 佐證 reg64/網路正常,那這一診持續連不上多半是它
        今天真的沒診。冷啟動 + 全網斷線時所有診間都不可達(連舊快取都沒得命中)→ 回 False → 不把
        連不上的診間誤藏。
        [關鍵] 判定用『可達』(會排除 backoff stale fallback)而非『畫面上還顯示著』:斷線時其他診間
        雖仍顯示舊快取,但它們本輪是 backoff stale → 不算可達(Codex 第 3 輪指出的盲點)。"""
        exclude = str(exclude_room)
        # [FC-03 audit 2026-07-12] 讀端快照:bg worker 會寫此 dict,主緒直接迭代可能 dict-changed-size。
        for code, reachable in list(self._reg64_room_reachable.items()):
            if code != exclude and reachable:
                return True
        return False

    def _capture_floating_status(self, index, result, tracker):
        # [2026-06-19] 無論浮動視窗開沒開都快取(成本極小:只是組一個 dataclass),
        # 這樣使用者一打開視窗就有最新資料,不會卡在前一輪 60-90 秒的 "?"。以診間號為 key。
        try:
            room = (self.clinic_room_vars[index].get().strip()
                    if index < len(self.clinic_room_vars) else "")
            if not room:
                return
            rs = self._build_floating_status(room, result, tracker,
                                             reset_error_streak=True)
            if rs is not None:
                self._floating_status_by_room[room] = rs
        except Exception:
            logging.debug("[浮動門診] 擷取狀態失敗", exc_info=True)

    def _build_floating_status(self, room, result, tracker,
                               *, reset_error_streak: bool = False):
        """把一次 reg64 結果組成浮動視窗要的 `RoomStatus`。組不出來回 None。

        ★[2026-09-02] 抽出來的理由★:拖班時要多輪一次「該診間目前這一節」,
        那一筆★沒有表格列、也沒有 tracker★(見 `_poll_overrun_current_sessions`),
        所以不能沿用「用 slot index 反查診間號」的舊入口。組裝邏輯只有一份。
        """
        try:
            room = str(room or "").strip()
            if not room:
                return None
            slot = reg64_slot_cn(result.get("reg64_time_code", "")) or ""
            doctor = result.get("doc_name") or tracker.get("doc_name", "")
            status_txt = result.get("status", "") or ""
            error = ("錯誤" in status_txt) or ("逾時" in status_txt)
            stopped = (bool(result.get("is_stopped"))
                       or ("尚未開診" in status_txt) or ("休診" in status_txt))
            closed = bool(result.get("is_closed")) or bool(tracker.get("actual_closing_dt"))
            try:
                waiting = int(result.get("waiting"))
            except (TypeError, ValueError):
                waiting = None
            light = str(result.get("light", "") or "")
            # 這一輪有成功/有快取(非 error)→ 連續錯誤計數歸零:有診的診間遇到暫時性瞬斷後
            # 恢復,就不會被先前累積的錯誤次數誤判成「沒診」而隱藏。
            # ★[外審第 1 輪 P2-2] 只有【主路徑】可以歸零★
            #   那個計數是【以診間為單位】的,而拖班時同一個診間有兩筆查詢
            #   (被釘住的那一節 + 此刻這一節)。額外那一筆若也歸零,就會變成:
            #   主路徑那一節每輪錯一次 → 計數加到 1 → 額外那一筆成功 → 歸零 →
            #   ★永遠到不了隱藏門檻★,一張過期/無效的卡就這樣一直留在畫面上。
            #   額外那一筆的連線健康不代表被釘住那一節的健康。
            if not error and reset_error_streak:
                self._floating_error_streak[room] = 0
            from cmuh_common import floating_clinic
            return floating_clinic.RoomStatus(
                room=room,
                slot=slot,
                doctor=doctor,
                light=light,
                waiting=waiting,
                closed=closed,
                stopped=stopped,
                error=error,
                fetched=True,  # 已從 reg64 查到資料 → 浮動視窗才會依「有無醫師」決定隱藏
                # ★[2026-08-09 #22] 這一筆是不是上次的快取★
                #   主表格早就用同一個旗標顯示「已載入上次快取，等待更新」
                #   (line 11752),浮窗卻把快取畫得跟即時的一模一樣。
                stale=bool(result.get("from_cache")),
                seen=_seen_at(result),
            )
        except Exception:
            logging.debug("[浮動門診] 組裝狀態失敗", exc_info=True)
            return None
