# -*- coding: utf-8 -*-
"""止掛提醒：哪些診次該提醒、有沒有寄過，以及未來四週的背景檢查。

  * 名單與開關：`ALERT_DOCTORS` 是唯一的醫師名單，所有提醒路徑都要經過
    `_enabled_doctor_threshold_maps`；人數門檻本身在 `threshold_policy`；
  * 去重：同一診次只寄一封，重開程式也算數。寄之前要先取得「寄送權」，
    結果不明時暫時不重寄，由 `_sweep_alert_pending` 決定升級或解除；
  * 背景檢查：每次更新門診資料後看未來 `STOP_SIGNUP_SCAN_DAYS` 天，只用已經
    抓回來的資料，不另外連線。

近期診次的彈窗與寄信仍在主程式更新行事曆的地方，用的是同一套名單與去重。
寄信本身在 `alert_mail`，紀錄檔的讀寫規則在 `alert_state`。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from cmuh_common.alert_mail import (
    _get_alert_ledger,
    _send_alert_email_via_smtp,
    _warn_alert_has_no_recipients,
)
from cmuh_common.alert_state import (
    PENDING_EXPIRE as _PENDING_EXPIRE,
    PENDING_FILENAME as _ALERT_PENDING_FILENAME,
    PENDING_MAX_AGE_SEC as _ALERT_PENDING_MAX_AGE_SEC,
    PENDING_PROMOTE as _PENDING_PROMOTE,
    PENDING_RELEASE as _PENDING_RELEASE,
    decide_pending as _decide_alert_pending,
    is_suppressing as _alert_pending_is_suppressing,
    new_pending_entry as _new_alert_pending_entry,
    pending_for_save as _alert_pending_for_save,
    records_for_save as _alert_records_for_save,
    same_pending_generation as _same_alert_pending_gen,
)
from cmuh_common.app_settings import unprovable_settings as _settings_unprovable
from cmuh_common.atomic_io import atomic_write_json as _atomic_write_json
from cmuh_common.paths import get_conf_path
from cmuh_common.reg52_fetch import transport_note
from cmuh_common.reg52_parse import parse_appt_item_for_alert as _parse_appt_item_for_alert

# ── 止掛提醒:不依賴 UI 的背景掃描前瞻天數(使用者定案 2026-07-17)────────────────
# 【為何存在】原本止掛提醒是寄生在主行事曆 refresh(_update_grid_data 且 is_future=False)
# 裡,而主行事曆錨在【本週一 + 2 週】→ 實際可提前偵測的天數會隨週內遞減(週一 13 天、
# 週五只剩 9 天、週日只剩 7 天);更遠的診次只出現在「未來週次」分頁,那裡傳 is_future=True
# 直接把寄信關掉、且資料只在該分頁被點開時才更新。結果:兩三週前就掛滿的熱門診次【永遠
# 不會提醒】(使用者實例 2026-07-17:7/30 晚上張廖年峰已 >129 人卻沒收到信)。
# 改為固定「今天起 N 天」,與日曆週脫鉤。
STOP_SIGNUP_SCAN_DAYS = 28

# 已寄出的止掛提醒信記錄(跨重啟去重用)。notify_key 內含日期。
# [MN-04] 止掛不限今天:對遠期診次寄信後,若在該診次到來前重啟,保留期以「寄出日」過濾
# ——保留期若短於前瞻視窗,遠期診次的記錄會在該診次到來【之前】就被剪掉 → 去重失效 →
# 同一診次重寄。故保留期【必須】大於 STOP_SIGNUP_SCAN_DAYS,且兩者綁在一起,免得日後有人
# 只調前瞻天數卻忘了同步保留期(28 天前瞻 + 21 天保留 = 第 21 天重寄一次)。
ALERT_EMAIL_SENT_FILENAME = "alert_email_sent.json"
ALERT_EMAIL_SENT_RETAIN_DAYS = STOP_SIGNUP_SCAN_DAYS + 14


# ── 止掛提醒醫師註冊表(單一真實來源)──────────────────────────────────────────
# 【為何存在:2026-08-06 外審 P1-01 的教訓】
# 舊做法把「哪些醫師要止掛提醒」用一條條 `if doc_name == "X" and self.alert_x_enabled`
# 散在【四條互不相干的路徑】:當週行事曆上色/通知、遠期背景掃描、優先刷新分級、設定頁。
# 2026-08-06 新增黃建仁/謝佳陵時接了門檻表、開關、存檔、UI、當週行事曆共九處,唯獨漏了
# 【遠期背景掃描】—— 於是使用者勾了開關,兩三週前就掛滿的診次永遠不寄提醒,而那正是遠期
# 掃描當初存在的唯一理由。最惡劣的是它【靜默】:UI 一切正常,信就是不來。
# 【修法】名字→開關屬性名 的註冊表當單一來源;所有通知路徑一律走
# `_enabled_doctor_threshold_maps()` / `_is_doctor_alert_enabled()`,不再各自 if。
# 【新增醫師只要改兩個地方】:這裡 + threshold_policy.DEFAULT_THRESHOLDS(與設定頁欄位)。
ALERT_DOCTORS = {
    "沈冠宇": "alert_shen_enabled",
    "陳駿升": "alert_chen_enabled",
    "黃建仁": "alert_huang_enabled",
    "謝佳陵": "alert_hsieh_enabled",
}

_EXT_BRANCH_DISPLAY_SUFFIX = {
    "east": "(東區分院)",
    "auh": "(亞大)",
    "huihe": "(惠和醫院)",
    "huisheng": "(惠盛醫院)",
    # [2026-09-01 使用者] 臺中市立老人復健綜合醫院 —— 張廖年峰醫師的門診
    #   已移到這裡,本院不再有他的門診;總覽表以「(老人醫院)」標示為外院。
    "tcmc": "(老人醫院)",
}


# ── 設定不可證明時的止掛政策(單一可見宣告,與金絲雀同一個模式)────────────
# ★[R2-P2-01 使用者定案 2026-08-31:B 案]★ 設定交易被中止【且】某個交易前
# 存在的檔備份也遺失時,那份 live 設定無法證明是舊值還是未提交的新值 ——
# 用它算出來的止掛提醒可能是錯的,而★錯的通知會被當成對的★,比暫時沒有
# 通知更危險。定案:該狀態下【停用止掛提醒】(查詢/畫面等其餘功能照常),
# 復原完成(或備份回來)自動恢復,毋須人工開關。
# ★未來若要改回照發:把這個常數改成 False,不要在別處偷接判斷。★
_SUSPEND_STOP_ALERTS_ON_UNPROVABLE_SETTINGS = True
_unprovable_alert_logged = False        # 只記一次 log(避免每輪掃描洗版)


def _stop_alerts_suspended_reason() -> "str | None":
    """止掛提醒現在該不該停;該停回人話原因,否則 None。★兩條止掛路徑都問它★。"""
    global _unprovable_alert_logged
    if not _SUSPEND_STOP_ALERTS_ON_UNPROVABLE_SETTINGS:
        return None
    try:
        bad = _settings_unprovable()
    except Exception:
        logging.debug("[設定] 止掛暫停判定失敗(當作不暫停)", exc_info=True)
        return None
    if not bad:
        _unprovable_alert_logged = False   # 狀態解除 → 下次再發生要重新記
        return None
    reason = ("止掛提醒暫停:設定檔 " + "、".join(bad)
              + " 的上次存檔交易未完成且備份遺失,目前內容無法證明是哪一版 ——"
              "用它發提醒可能發錯。請重新啟動主程式讓還原再試一次;"
              "還原完成後提醒自動恢復(其餘功能不受影響)。")
    if not _unprovable_alert_logged:
        logging.error("[ALERT] %s", reason)
        _unprovable_alert_logged = True
    return reason


class StopSignupAlertsMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主程式借用的東西。"""

    if TYPE_CHECKING:
        alert_email_recipients: list
        doctors_list: list
        all_doctors_data: dict[str, Any]
        _alert_state_lock: threading.Lock
        _doctor_data_lock: Any
        _reg64_cache_lock: Any
        _reg64_public_snapshot: dict
        _live_clinic_data_keys: set
        _alert_email_sent: dict
        _alert_email_pending: dict
        _alert_email_inflight: set
        _alert_sent_load_failed: bool
        _alert_pending_load_failed: bool
        _alert_pending_dirty: bool

        def _get_doctor_threshold_map(self, doctor_name) -> dict: ...

    # ── 止掛提醒信「跨重啟去重」──────────────────────────────────────────
    # 問題:寄信去重原本只靠記憶體 (self.alert_frequency / _alert_popup_active),
    # 重開程式就歸零 → 同一診次當天會再寄一次。改為持久化『已寄出』的 notify_key,
    # 寄信前先讀此記錄;已寄過就跳過,確保每個診次當天只寄一封。
    def _has_alert_email_been_sent(self, notify_key: str) -> bool:
        with self._alert_state_lock:
            return self._alert_dedup_hit_locked(notify_key)

    def _alert_dedup_hit_locked(self, notify_key: str) -> bool:
        """這一則現在算不算「已經寄過」。★呼叫端必須已持有 _alert_state_lock★

        兩個來源：
          * **永久記號**：確定寄出去了。
          * **暫時性抑制**（#71）：結果不明，還在等 Message-ID 回查的結果。
            逾期就不再抑制 —— 見 `alert_state.is_suppressing` 的說明
            （出口不可以依賴掃描有沒有跑）。
        """
        if notify_key in self._alert_email_sent:
            return True
        entry = self._alert_email_pending.get(notify_key)
        return bool(entry) and _alert_pending_is_suppressing(entry, time.time())

    def _claim_alert_email(self, notify_key: str) -> bool:
        """[codex 2026-07-17] 原子取得某止掛信的【寄送權】。

        為何需要:止掛信有兩條寄送路徑(行事曆 notify、遠期背景掃描),而持久化的「已寄」
        記號是【寄成功之後】才寫的 → 原本各自「先查已寄、再寄」的非原子序列會讓兩邊同時
        看到「還沒寄」→ 同一診次寄出兩封。這裡在同一把鎖內同時檢查【已寄過】與【正在寄】,
        兩條路徑都必須先取得寄送權才可以寄。

        回 True = 你可以寄(且已登記為寄送中,寄完【務必】呼叫 _release_alert_email_claim)。
        回 False = 已經寄過、或另一條路徑正在寄 → 不要寄。"""
        with self._alert_state_lock:
            # ★[#71] 這裡也要看暫時性抑制★ 只看永久記號的話，「結果不明」
            #   那一則會在下一輪被當成沒寄過而重寄 —— 正是這個機制要避免的事。
            if self._alert_dedup_hit_locked(notify_key):
                return False
            if notify_key in self._alert_email_inflight:
                return False
            self._alert_email_inflight.add(notify_key)
            return True

    def _release_alert_email_claim(self, notify_key: str) -> None:
        """釋放寄送權(寄成功與否都要釋放:成功已由 _mark_alert_email_sent 永久去重,
        失敗則讓下次觸發/掃描可以重試,不會因為卡住旗標而整個診次再也不寄)。"""
        with self._alert_state_lock:
            self._alert_email_inflight.discard(notify_key)

    def _mark_alert_email_pending(self, notify_key: str, result) -> None:
        """記下「這一則的寄送結果不明」。★這【不是】永久去重記號★（#71）

        以前 UNKNOWN 直接寫永久記號，於是回查把它收斂成「其實沒寄到」之後，
        兩個真相來源打架而錯的那個贏 —— 那一則永遠不會再寄。
        改記成暫時性抑制：不重寄，但也不宣稱已送達；由
        `_sweep_alert_pending()` 依帳本結果升級或解除。
        """
        entry = _new_alert_pending_entry(
            delivery_id=getattr(result, "delivery_id", "") or "",
            message_id=getattr(result, "message_id", "") or "",
            business_key=getattr(result, "business_key", "") or "",
            now=time.time())
        with self._alert_state_lock:
            self._alert_email_pending[notify_key] = entry
            self._save_alert_pending_locked()
        logging.error(
            "[ALERT] 「%s」寄送結果不明 → 【暫時】抑制重寄 %.0f 小時，"
            "期間會用 Message-ID 回查寄件備份；查無就會解除抑制並重寄，"
            "查不出來則逾期後解除並告警", notify_key,
            _ALERT_PENDING_MAX_AGE_SEC / 3600.0)

    def _save_alert_pending_locked(self) -> None:
        """把抑制紀錄落地。★呼叫端必須已持有 _alert_state_lock★

        ★[外審 2026-08-09 #2] 寫失敗不可以就這樣算了★
        抑制只活在記憶體的話，重啟後既沒有永久記號、也沒有 pending ——
        那一則結果不明的提醒會被重寄，即使帳本裡那筆仍是 UNKNOWN。
        失敗就留下 dirty 旗標，由下一次異動或每一輪掃描再試。
        （防毒掃到檔案、備份鎖住都是幾秒鐘的事，重試幾乎一定會成功。）
        """
        path = get_conf_path(_ALERT_PENDING_FILENAME)
        decision = _alert_pending_for_save(
            path, self._alert_email_pending,
            load_failed=self._alert_pending_load_failed)
        if not decision.should_write:
            logging.warning("[ALERT] %s", decision.describe())
            self._alert_pending_dirty = True
            return
        try:
            _atomic_write_json(path, decision.payload)
            self._alert_pending_dirty = False
            if self._alert_pending_load_failed:
                self._alert_email_pending = dict(decision.payload)
                self._alert_pending_load_failed = False
                logging.info("[ALERT] 已讀回先前的抑制紀錄並合併，解除覆蓋保護")
        except Exception:
            self._alert_pending_dirty = True
            logging.warning("[ALERT] 寫入止掛信抑制紀錄失敗(下一輪會再試)",
                            exc_info=True)

    def _retry_alert_pending_save(self) -> bool:
        """上次沒落地就再試一次。→ 這一輪有沒有需要重試。"""
        with self._alert_state_lock:
            if not getattr(self, "_alert_pending_dirty", False):
                return False
            logging.info("[ALERT] 抑制紀錄上次沒落地 → 再試一次")
            self._save_alert_pending_locked()
            return True

    def _sweep_alert_pending(self, now=None) -> dict:
        """把每一筆抑制拿去問帳本，該升級的升級、該解除的解除。→ 各發生幾次。

        ★這是抑制的【出口】★
        IMAP 長期不可用時回查永遠拿不到答案。沒有出口的話，這個機制會從
        「防重複」變成**永久靜默漏寄** —— 2026-08-05 事故那個形狀。
        所以逾期一律解除 + 告警：
        **寧可讓人收到一則重複，也不要讓一則該寄的永遠不寄而且沒人知道。**

        ★整段 fail-open★ 問不到帳本就維持原狀，下一輪再問（逾期那條路仍在）。
        """
        now = float(now if now is not None else time.time())
        # ★[外審 #2] 上次沒落地的先補寫★ 抑制只活在記憶體＝重啟就重寄。
        self._retry_alert_pending_save()
        led = _get_alert_ledger()
        with self._alert_state_lock:
            items = list(self._alert_email_pending.items())
        counts = {"promote": 0, "release": 0, "expire": 0, "keep": 0}
        for nk, entry in items:
            state = ""
            did = str((entry or {}).get("delivery_id") or "")
            if led is not None and did:
                try:
                    state = led.state_of(did)
                except Exception:
                    # ★問不到 ≠ 沒送到★ 留空字串 → decide 會回 KEEP 或 EXPIRE
                    logging.debug("[ALERT] 問不到 %s 的寄送狀態", did,
                                  exc_info=True)
                    state = ""
            action = _decide_alert_pending(entry, state, now)
            # ★把【當初看到的那一筆】帶下去★（外審 2026-08-09 #1）
            #   下面的 I/O 期間，同一個 notify_key 可能已經逾期、被重寄、
            #   又寫了一筆【新的】抑制。照 key 無條件刪的話刪到的是新的
            #   那一筆 → 抑制消失 → 下一輪再寄，而且會一直循環。
            if action == _PENDING_PROMOTE:
                self._promote_alert_pending(nk, entry)
            elif action == _PENDING_RELEASE:
                self._release_alert_pending(
                    nk, entry, "寄件備份查無 → 這封沒有寄出去，解除抑制讓它重寄")
            elif action == _PENDING_EXPIRE:
                self._release_alert_pending(
                    nk, entry,
                    "超過 %.0f 小時仍查不出結果 → ★解除抑制★，"
                    "下一輪會重寄；若醫師其實已經收到，會收到第二封 —— "
                    "那比永遠不寄好" % (_ALERT_PENDING_MAX_AGE_SEC / 3600.0))
            counts[action] = counts.get(action, 0) + 1
        return counts

    def _promote_alert_pending(self, notify_key: str, entry) -> None:
        """帳本確認送達 → 升級成永久記號，抑制紀錄功成身退。

        ★只有在【還是同一筆】時才動它★（外審 2026-08-09 第 1 輪 #1）

        ★★兩件事必須在同一個臨界區、而且順序不能反★★（第 2 輪 #1）
        上一版是「先刪 pending（一次上鎖）→ 再寫永久記號（另一次上鎖）」。
        那兩次上鎖之間，通知掃描緒若呼叫 `_claim_alert_email()`，
        **兩個去重來源都看不到這一則** → 它取得寄送權 → 重寄一封
        帳本已經確認送達的信。修正抑制漏寄，卻換來重複寄送。
        先立記號、再刪抑制：任何時刻至少有一個來源擋著。
        """
        with self._alert_state_lock:
            current = self._alert_email_pending.get(notify_key)
            if current is None or not _same_alert_pending_gen(current, entry):
                logging.info("[ALERT] 「%s」在掃描期間已被換成新的一筆 → 不動它",
                             notify_key)
                return
            # ★順序★ 先永久記號（新的擋路者就位），才拆掉舊的擋路者。
            self._mark_alert_email_sent_locked(notify_key)
            self._alert_email_pending.pop(notify_key, None)
            self._save_alert_pending_locked()
        logging.info("[ALERT] 「%s」已在寄件備份查到 → 轉為永久去重記號",
                     notify_key)

    def _release_alert_pending(self, notify_key: str, entry, why: str) -> None:
        """解除抑制：下一輪的掃描／通知就可以再寄一次。"""
        if not self._drop_alert_pending_if_same(notify_key, entry):
            logging.info("[ALERT] 「%s」在掃描期間已被換成新的一筆 → 不解除",
                         notify_key)
            return
        logging.error("[ALERT] 「%s」解除重寄抑制：%s", notify_key, why)

    def _drop_alert_pending_if_same(self, notify_key: str, entry) -> bool:
        """在鎖內刪掉那一筆 —— 但**只有它還是我看到的那一筆**時。

        ★分不出來就不刪★ 少刪一次只是下一輪再處理；錯刪會直接造成重複寄信。
        """
        with self._alert_state_lock:
            current = self._alert_email_pending.get(notify_key)
            if current is None:
                return False
            if not _same_alert_pending_gen(current, entry):
                return False
            self._alert_email_pending.pop(notify_key, None)
            self._save_alert_pending_locked()
            return True

    def _mark_alert_email_sent(self, notify_key: str) -> None:
        """記錄某止掛信已寄出並持久化(僅在『確實寄出成功』後呼叫)。

        寫檔在鎖內完成:把「快照建立」與「落地」序列化,避免兩個通知緒各自在鎖外
        以不同順序寫入 → 較舊的快照後到、覆蓋掉較新的(漏記 key → 重啟後重寄)。
        寄信頻率極低(一天數次),寫檔僅 atomic rename(~毫秒),持鎖成本可忽略。"""
        with self._alert_state_lock:
            self._mark_alert_email_sent_locked(notify_key)

    def _mark_alert_email_sent_locked(self, notify_key: str) -> None:
        """同上，但★呼叫端必須已持有 `_alert_state_lock`★。

        抽出來的理由見 `_promote_alert_pending`：升級那條路必須把
        「立永久記號」與「刪抑制紀錄」放進同一個臨界區，否則兩者之間
        會出現一個【兩個去重來源都看不到】的空窗 → 重複寄信。
        （`_alert_state_lock` 是 `threading.Lock`，不可重入，所以不能直接
        在鎖內呼叫上面那支。）
        """
        self._alert_email_sent[notify_key] = date.today().isoformat()
        path = get_conf_path(ALERT_EMAIL_SENT_FILENAME)
        # ★[P2-06 第五刀 2026-08-02] 開機時讀不到就不可以直接覆蓋★
        #   直接寫等於把磁碟上既有的「已寄過」紀錄整批抹掉 → 重複寄信。
        #   讀得回來就合併(自我修復)，仍讀不到就這次不寫。
        decision = _alert_records_for_save(
            path, self._alert_email_sent,
            load_failed=self._alert_sent_load_failed,
            retain_days=ALERT_EMAIL_SENT_RETAIN_DAYS)
        if not decision.should_write:
            logging.warning("[ALERT] %s", decision.describe())
            return
        try:
            _atomic_write_json(path, decision.payload)
            if self._alert_sent_load_failed:
                # 合併成功 → 記憶體那份已經含磁碟的舊紀錄，疑慮解除。
                self._alert_email_sent = dict(decision.payload)
                self._alert_sent_load_failed = False
                logging.info("[ALERT] 已讀回先前的止掛信紀錄並合併，解除覆蓋保護")
        except Exception:
            logging.warning("寫入止掛信寄出記錄失敗(不影響本次提醒)", exc_info=True)

    def _scan_future_stop_signup_alerts(self, today=None) -> None:
        """[2026-07-17] 止掛提醒的【不依賴 UI】背景掃描:今天起 STOP_SIGNUP_SCAN_DAYS 天。

        today 可注入(測試用);正式執行一律用今天。

        為何需要:見 STOP_SIGNUP_SCAN_DAYS 的說明——舊做法把提醒寄生在主行事曆 refresh,
        視窗錨在日曆週(週五只剩 9 天),遠期診次只在「未來週次」分頁而那裡寄信被關掉,
        導致兩三週前就掛滿的診次永遠不提醒。

        【不增加院方負載】:只讀 all_doctors_data —— reg52 早就把好幾週的資料抓進記憶體
        (未來週次分頁就是純讀它、不另外抓),所以本掃描不發任何新請求。
        【只寄 email、不跳彈窗】:幾週後的診次不該在看診中打斷醫師(彈窗仍由行事曆負責today
        附近的診次)。與行事曆共用同一組 notify_key 持久化去重 → 不會重複寄。"""
        try:
            # [2026-08-06 外審 P1-01] 走共用註冊表 —— 舊版在這裡手寫沈/陳兩條 if,
            # 新增黃建仁/謝佳陵時漏掉這裡,害「勾了開關卻收不到遠期提醒」。
            enabled = self._enabled_doctor_threshold_maps()
            if not enabled:
                return
            recipients = list(self.alert_email_recipients)
            if not recipients:
                # [外審] 這裡是【還沒檢查任何診次】就返回 —— 不可沿用「已達門檻」的措辭。
                _warn_alert_has_no_recipients("遠期止掛掃描", threshold_reached=False)
                return

            today = today or date.today()
            # [codex P3] 視窗 = 今天起未來 STOP_SIGNUP_SCAN_DAYS 天(含今天 → 共 +1 個日曆日;
            # 刻意 inclusive、寧可多涵蓋一天也不漏掉最遠的滿診)。
            horizon = today + timedelta(days=STOP_SIGNUP_SCAN_DAYS)
            with self._alert_state_lock:
                live_keys = set(self._live_clinic_data_keys)
            snapshot = {}
            with self._doctor_data_lock:
                for doc_info in self.doctors_list:
                    # [codex P2] 每位醫師獨立 try:某位的快取畸形(整塊非 dict、某日非 list…)
                    # 只跳過【該位】,不炸掉整輪掃描害其他醫師的提醒全部不寄。
                    try:
                        name = doc_info.get('name')
                        if name not in enabled:
                            continue
                        doc_no = str(doc_info.get('doc_no'))
                        # [codex] 只掃「本次執行已收到即時資料」的醫師 —— 開機時的磁碟舊快取
                        # 不可拿來寄提醒(會寄錯且永久去重,害真的爆掉時反而不提醒)。
                        if doc_no not in live_keys and name not in live_keys:
                            continue
                        d = (self.all_doctors_data.get(doc_no)
                             or self.all_doctors_data.get(name))
                        if not (isinstance(d, dict) and 'error' not in d):
                            continue
                        # [codex P2] 逐日取值,某日的值不是 list/tuple(None/int/壞物件)只跳過
                        # 該日,不讓 list(v) 拋例外炸整輪。
                        day_map = {k: list(v) for k, v in d.items()
                                   if isinstance(k, date) and today <= k <= horizon
                                   and isinstance(v, (list, tuple))}
                        if day_map:
                            snapshot[name] = day_map
                    except Exception:
                        logging.debug("[ALERT] 止掛掃描:醫師 %s 快取異常,跳過該位",
                                      doc_info.get('name'), exc_info=True)

            for doc_name, by_date in snapshot.items():
                try:
                    tmap = enabled[doc_name]
                    for cur, items in sorted(by_date.items()):
                        for appt_item in items:
                            try:
                                parsed = _parse_appt_item_for_alert(appt_item)
                                if not parsed:
                                    continue
                                session_name, count, is_stopped, ext_branch, room = parsed
                                if is_stopped:
                                    continue   # 已止掛 → 不會再增號,不必提醒
                                full_threshold = tmap.get((cur.weekday(), session_name))
                                if not isinstance(full_threshold, int):
                                    continue
                                if count < full_threshold:
                                    continue
                                nk = f"{cur}_{session_name}_{doc_name}_{ext_branch or 'main'}"
                                # [codex] 與行事曆 notify 共用原子 claim → 不會兩路徑各寄一封
                                if not self._claim_alert_email(nk):
                                    continue
                                self._dispatch_future_stop_alert(
                                    nk, doc_name, cur, session_name, count,
                                    full_threshold, ext_branch, room, recipients, today)
                            except Exception:
                                # [codex P2] 單筆診次異常只跳過該筆,不影響同醫師其他診次
                                logging.debug("[ALERT] 止掛掃描:單筆診次異常,跳過",
                                              exc_info=True)
                except Exception:
                    logging.debug("[ALERT] 止掛掃描:醫師 %s 處理異常,跳過該位",
                                  doc_name, exc_info=True)
        except Exception:
            logging.warning("[ALERT] 止掛背景掃描例外(不影響其他功能)", exc_info=True)

    def _dispatch_future_stop_alert(self, nk, doc_name, cur, session_name, count,
                                    full_threshold, ext_branch, room, recipients,
                                    today=None):
        """把一封遠期止掛提醒丟背景緒寄出(SMTP 逾時可達 60s,不可卡住 UI 緒)。
        寄成功才記錄已寄(與行事曆同一份持久化記錄)。

        [GPT-5.6 P1-01] 呼叫端已取得 nk 的寄送權;本函式【任何一步】失敗都必須釋放它 ——
        原本 try 只包住 Thread 啟動,組主旨/讀 snapshot 等前置若拋例外會被外層掃描的
        catch 吞掉,claim 永久卡在 in-flight → 該診次本次執行再也不寄、也沒有任何提示。
        故整段包起來:寄送權「移交給 worker」成功前,任何例外都在這裡釋放。"""
        # [R2-P2-01 B案] 設定無法證明版本 → 暫停止掛提醒。
        #   ★要釋放寄送權★:nk 的 claim 在呼叫端已取得,靜靜 return 會讓
        #   該診次卡在 in-flight,狀態解除後也寄不出來(沒有出口)。
        if _stop_alerts_suspended_reason():
            self._release_alert_email_claim(nk)
            return
        try:
            self._dispatch_future_stop_alert_inner(
                nk, doc_name, cur, session_name, count, full_threshold,
                ext_branch, room, recipients, today)
        except Exception:
            self._release_alert_email_claim(nk)
            logging.warning("[ALERT] 遠期止掛提醒組裝/啟動失敗(已釋放寄送權,下輪重試)",
                            exc_info=True)

    def _dispatch_future_stop_alert_inner(self, nk, doc_name, cur, session_name,
                                          count, full_threshold, ext_branch, room,
                                          recipients, today=None):
        _sess_label = {"上午": "早上"}.get(session_name, session_name)
        _wd = "一二三四五六日"[cur.weekday()]
        _date_str = f"{cur.year}/{cur.month}/{cur.day}(週{_wd})"
        _branch_suffix = (_EXT_BRANCH_DISPLAY_SUFFIX.get(ext_branch, "")
                          if ext_branch else "")
        _room = room
        if not _room:
            with self._reg64_cache_lock:
                _snap = self._reg64_public_snapshot.get((doc_name, session_name))
            if _snap and _snap.get("room"):
                _room = str(_snap["room"])
        _room_label = ((_room if "診" in _room else f"{_room}診")
                       if _room else "(診間未提供)")
        _where = f"{doc_name}醫師 {_room_label}{_branch_suffix}"
        days_left = (cur - (today or date.today())).days
        # 主旨與行事曆版本同格式(【止掛提醒】開頭)→ 既有信箱規則/篩選continue 有效
        # [使用者定案 2026-07-20] 拿掉「提前提醒/距此診次還有 N 天」與結尾附註 —— 只要達到
        # 人數就該止掛,不需框成「提前」;days_left 仍保留供 log。
        subject = f"【止掛提醒】{_date_str} {_sess_label} {_where} 目前 {count} 人"
        msg = (f"{_date_str} {_sess_label}\n"
               f"{_where}\n"
               f"目前掛號 {count} 人(已達/超過止掛門檻 {full_threshold} 人)")
        # ★[2026-08-02 外審第 2 輪 P2] 明文 HTTP 來源的數字要說清楚它不可驗證★
        #   東區/惠盛走 http://61.66.117.10，回應在院內網路上可被無聲改寫；
        #   `_bounded_count` 只擋得住畸形值，擋不住一個「看起來合理」的假數字
        #   （把某診改成 130 人就能寄出一封與真的完全一樣的止掛提醒）。
        #   ★標註而不是抑制★ 抑制等於讓分院的止掛提醒安靜消失(fail-closed)；
        #   照樣寄，但不要讓它看起來和已驗證的來源一樣可信。
        # [外審 R3-P2-02] 明文 HTTP 與「未驗證憑證的 HTTPS」都要標,
        #   兩者的實際保證不同,句子也不同(見 transport_note)。
        _note = transport_note(ext_branch)
        if _note:
            msg += "\n\n" + _note

        def _worker():
            # 寄送權已由呼叫端 _claim_alert_email 取得 → 這裡直接寄,寄成功才永久記號。
            try:
                _res = _send_alert_email_via_smtp(
                    subject, msg, list(recipients),
                    business_key=f"alert:{nk}",
                    durable_body=True)
                # ★[#71] 見行事曆那條路徑的說明:UNKNOWN → 暫時性抑制★
                #   用 getattr:呼叫端被 stub 成回布林時要退回舊行為,
                #   而不是拋 AttributeError 被外層 except 吞掉(那會靜默
                #   漏記【已寄】→ 每一輪重寄)。回傳型別另有測試釘住。
                if _res and getattr(_res, "unknown", False):
                    self._mark_alert_email_pending(nk, _res)
                elif _res:
                    self._mark_alert_email_sent(nk)
                    logging.info("[ALERT] 已寄遠期止掛提醒 %s(還有 %d 天,%d 人)",
                                 nk, days_left, count)
            except Exception:
                logging.warning("[ALERT] 遠期止掛提醒寄信例外", exc_info=True)
            finally:
                self._release_alert_email_claim(nk)

        try:
            threading.Thread(target=_worker, name="FutureStopAlert",
                             daemon=True).start()
        except Exception:
            self._release_alert_email_claim(nk)
            logging.exception("[ALERT] 遠期止掛提醒緒啟動失敗")

    def _sync_alert_enabled_snapshot(self) -> None:
        """把各醫師止掛提醒開關讀成【純 bool 快照】,供背景執行緒安全讀取。

        ★必須在 UI 執行緒呼叫★(這裡才會碰 tk BooleanVar)。呼叫時機:建構、開關被
        勾選/取消、還原預設 —— 與舊的 val_alert_* 賦值點完全相同。

        [2026-08-06 外審] 舊的 self.val_alert_shen/chen/huang/hsieh 是【只寫不讀】的
        死碼(12 個賦值、0 個讀取),卻被源碼字串測試保護著。改成這份真的會被
        `_is_doctor_alert_enabled()` 讀取的快照 —— 同 val_out_of_hospital 的既有理由:
        排程執行緒的 dynamic_cl_checker 不可以直接 .get() tk 變數。"""
        snapshot = {}
        for doctor_name, attr in ALERT_DOCTORS.items():
            flag = getattr(self, attr, None)
            try:
                snapshot[doctor_name] = bool(flag is not None and flag.get())
            except Exception:
                logging.debug("[ALERT] 讀取 %s 開關失敗,視為關閉", attr, exc_info=True)
                snapshot[doctor_name] = False
        self._alert_enabled = snapshot

    def _is_doctor_alert_enabled(self, doctor_name) -> bool:
        """該醫師的止掛提醒開關是否開著。不在 ALERT_DOCTORS 註冊表 → False。

        [2026-08-06 外審 P1-01] 所有通知路徑共用此判斷,不再各自寫
        `doc_name == "X" and self.alert_x_enabled.get()`(那正是漏接的根源)。
        優先讀 `_sync_alert_enabled_snapshot()` 建立的純 bool 快照(背景執行緒安全);
        快照尚未建立時(建構中途)才退回直接讀開關。狀態不明一律當關閉(fail-closed):
        寧可不寄,也不要在狀態不明時寄錯信。"""
        attr = ALERT_DOCTORS.get(doctor_name)
        if not attr:
            return False
        snapshot = getattr(self, "_alert_enabled", None)
        if isinstance(snapshot, dict) and doctor_name in snapshot:
            return bool(snapshot[doctor_name])
        flag = getattr(self, attr, None)
        if flag is None:
            return False
        try:
            return bool(flag.get())
        except Exception:
            logging.debug("[ALERT] 讀取 %s 開關失敗,視為關閉", attr, exc_info=True)
            return False

    def _enabled_doctor_threshold_maps(self) -> dict:
        """{醫師: 門檻表} —— 只含【開關已開且有門檻】者。通知路徑的單一入口。

        當週行事曆、遠期背景掃描、優先刷新分級都用這個,確保「新增一位醫師」不可能
        只有部分路徑生效(2026-08-06 P1-01)。"""
        result = {}
        for doctor_name in ALERT_DOCTORS:
            if not self._is_doctor_alert_enabled(doctor_name):
                continue
            threshold_map = self._get_doctor_threshold_map(doctor_name)
            if threshold_map:
                result[doctor_name] = threshold_map
        return result
