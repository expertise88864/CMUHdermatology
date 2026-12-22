# -*- coding: utf-8 -*-
"""主程式寄出的通知信：寄送、寄送帳本，以及事後回查「到底有沒有寄到」。

止掛提醒和給開發者的維護通知都從 `_send_alert_email_via_smtp` 寄出。三條規則：
  * 寄之前先在帳本登記，寄完寫回結果；帳本壞掉時照寄，不能因此漏掉臨床通知；
  * 結果有三種：寄出、失敗、**不明**（伺服器可能已收下）。不明時不立刻重寄，
    等回查寄件備份再決定；
  * 回查在背景執行，不能拖慢門診資料更新。

什麼時候該提醒、寄過沒有，在 `stop_signup_alerts`；連線與信件格式在 `smtp_mail`。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime


_ALERT_NO_RECIPIENT_WARNED_DAY = [""]


def _warn_alert_has_no_recipients(where: str, *,
                                  threshold_reached: bool = True) -> None:
    """收件人清單是空的 → 告警不會寄出。節流成一天一次(掃描是分鐘級迴圈,不節流會洗版)。

    threshold_reached:呼叫點是否【已經確認有診次達到門檻】。
    [外審] 措辭必須跟呼叫點確知的事實一致 —— 遠期掃描是在【還沒檢查任何診次之前】
    就因為沒有收件人而返回,那時說「已達門檻」是程式不知道的事。
    """
    today_s = datetime.now().strftime("%Y-%m-%d")
    if _ALERT_NO_RECIPIENT_WARNED_DAY[0] == today_s:
        return
    _ALERT_NO_RECIPIENT_WARNED_DAY[0] = today_s
    what = ("已達止掛門檻但【收件人清單是空的】→ 這封提醒不會寄出"
            if threshold_reached else
            "【收件人清單是空的】→ 本輪不執行(就算有診次達門檻也不會通知)")
    logging.warning(
        "[ALERT] %s:%s。請到設定頁的「止掛提醒收件人」加入 email(本日只提示一次)",
        where, what)


_alert_ledger_lock = threading.Lock()
_alert_ledger_obj = None


def _get_alert_ledger():
    """止掛/系統信共用的寄送帳本（第一次用才建；失敗回 None → 呼叫端略過）。

    ★[2026-08-07 外審 AT/AW]★ 帳本是【觀測】用的,絕不可因為它壞掉就寄不出信,
    所以所有接點都 fail-open。與 consult_query 用的是同一個檔案、同一套 contract。
    """
    global _alert_ledger_obj
    with _alert_ledger_lock:
        if _alert_ledger_obj is None:
            try:
                from cmuh_common.delivery_ledger import DeliveryLedger
                _alert_ledger_obj = DeliveryLedger()
            except Exception:
                logging.warning("[delivery] 帳本初始化失敗(寄信不受影響)",
                                exc_info=True)
                return None
        return _alert_ledger_obj


class SendResult:
    """止掛信的寄送結果。★是布林、但不只是布林★（#71 批次 Z 下半）

    四個既有呼叫端都寫 `bool(_send_alert_email_via_smtp(...))`，兩個止掛呼叫端
    寫 `if _send_alert_email_via_smtp(...)` —— 所以這個物件必須在 `if` 底下
    表現得跟舊的 `True`/`False` 一模一樣，否則就是偷偷改掉六個地方的行為。

    ★但「結果不明」不可以繼續假裝成「已送達」★
    回 True 讓呼叫端寫下【永久】去重記號；而批次 U 之後回查會把它收斂成
    「其實沒寄到」—— 兩個真相來源打架，且錯的那個(永久記號)贏，
    那一則止掛提醒就永遠不會再寄。`unknown` 讓呼叫端改寫**暫時性**抑制。
    """

    __slots__ = ("sent", "unknown", "delivery_id", "message_id", "business_key")

    def __init__(self, sent: bool, *, unknown: bool = False,
                 delivery_id: str = "", message_id: str = "",
                 business_key: str = ""):
        self.sent = bool(sent)
        self.unknown = bool(unknown)
        self.delivery_id = delivery_id
        self.message_id = message_id
        self.business_key = business_key

    def __bool__(self) -> bool:
        """★不重寄★ —— 送達與「結果不明」都回 True（與舊行為相同）。"""
        return self.sent

    def __repr__(self) -> str:                       # pragma: no cover
        return "SendResult(sent=%r, unknown=%r)" % (self.sent, self.unknown)


def _send_alert_email_via_smtp(subject: str, body: str,
                                recipients: list, timeout: float = 60.0,
                                category: "str | None" = None,
                                business_key: str = "",
                                durable_body: bool = False) -> "SendResult":
    """達到門檻時透過 SMTP (Gmail) 寄信。回傳是否成功（失敗只 log，不影響主程式）。

    為何用 SMTP 不用 Outlook：admin 行程的 Outlook COM 會起一個 admin Outlook
    實例，用 administrator 的 MAPI profile（通常沒設定郵件帳號），mail.Send()
    成功但信永遠卡在隱形 Outbox 寄不出。SMTP 跳過整個 UAC 跟 Outlook profile
    地獄，admin/user 任何權限都能寄。設定見 settings/smtp_credentials.json。"""
    if not recipients:
        _warn_alert_has_no_recipients("SMTP 寄信")
        return SendResult(False)
    try:
        from cmuh_common.smtp_mail import (
            CATEGORY_CLINICAL, DeliveryOutcomeUnknown, SmtpNotConfiguredError,
            send_mail,
        )
    except Exception:
        logging.warning("smtp_mail 模組載入失敗，止掛信跳過", exc_info=True)
        return SendResult(False)
    # ★[2026-08-07 外審 AT/AW] 每一則通知都進寄送帳本★
    #   begin 在送出【之前】：送出當下斷電時，重啟後看到的是一筆待查的
    #   SUBMITTING，而不是「什麼都沒發生」。business_key 預設用主旨
    #   （止掛的主旨已含日期/診次/醫師，足以識別同一則事件）。
    # ★[2026-08-08 外審第 10 輪 P2-07] Message-ID 要在寄之前就決定★
    #   舊寫法完全不傳:`_build_message` 每次自己 `make_msgid()`,而帳本記的
    #   `message_id` 是空字串。於是「結果不明」那一筆根本沒有東西可以拿去
    #   Gmail 寄件備份回查 —— 而「回查收斂」正是我們對 UNKNOWN 的整套說法。
    #   宣稱要對得上實作:先產生、同時交給帳本與信本身。
    try:
        from email.utils import make_msgid as _make_msgid
        _msgid = _make_msgid()
    except Exception:
        _msgid = ""
    _led = _get_alert_ledger()
    _did = ""
    if _led is not None:
        # ★business_key 要是【事件】的識別,不是主旨★
        #   主旨含「目前人數」,人數一變就成了另一件事;而呼叫端本來就有一把
        #   跨重啟去重用的 `notify_key`(含日期/診次/醫師)。兩邊用同一把鑰匙,
        #   帳本才有機會跟去重機制對得起來。
        try:
            # ★同一個事件只有一個 sender 可以開始★(外審 2026-08-18 P1-01)
            #   自動更新交棒【刻意】先放開單例互斥、才收背景工作:舊
            #   generation 的 SMTP 還在飛(帳上是 SUBMITTING、去重檔還沒
            #   寫),新 generation 掃到同一則止掛事件就會再寄一封。
            #   同一筆交易仲裁「同 key 還活著的初次紀錄 + 它底下結果未定的
            #   補寄」;拿不到就這一輪不寄(那位 sender 的結果會自己入帳,
            #   失敗的話下一輪就 claim 得到)。
            _did = _led.claim_initial_delivery(
                business_key=business_key or f"alert:{subject}",
                category=category or "clinical",
                recipients=list(recipients), subject=subject,
                message_id=_msgid,
                # ★落地與否由呼叫端【明確】決定★(外審 AD-3 第 1
                #   輪 P1-3):這是共用 helper,別的呼叫端(讀回
                #   稽核不符等)的內文含病歷號 —— 預設不落地,
                #   只有止掛那兩條臨床路徑 opt-in(它們的補寄
                #   價值明確,且帳本另有獨立的 body 保留期)。
                body_text=(body or "") if durable_body else "",
                # ★只有【呼叫端明講】的 key 才拿來當寄送機會識別★
                #   (批次AE-8):止掛信傳進來的 `notify_key` 本來就是
                #   「哪一天、哪一診次、哪位醫師」= 一次機會。而退化用的
                #   `alert:{主旨}` 不是 —— 開發者告警的主旨天天一樣,
                #   拿它當機會識別會讓第一封成功之後【再也不會有第二封】。
                occurrence_keys=((business_key,) if business_key else ()))
            if not _did:
                logging.warning("[delivery] ★同一則通知已有其他寄送者負責 →"
                                " 本輪不寄★(business_key=%s)",
                                business_key or subject)
                # ★回 False:呼叫端不會記去重★ —— 那位 sender 若失敗,
                #   下一輪掃描會重新嘗試(不會因此漏掉這則提醒)。
                return SendResult(False)
        except Exception:
            # 帳本這一刻不可用 → ★依既有定案照寄★(availability-first,
            #   2026-08-05 事故後的產品政策:帳本壞掉不停臨床通知)。
            logging.warning("[delivery] 取得事件所有權失敗 → 照既有政策仍寄出"
                            "(這一封沒有帳)", exc_info=True)
            _did = ""
        if _did:
            try:
                _led.mark_submitting(_did)
            except Exception:
                # 紀錄已經落地了 —— 不可以把 _did 丟掉,否則沒人會結案它,
                # 磁碟上會留一筆永遠 PREPARED、其實已寄出的孤兒。
                logging.warning("[delivery] 標記止掛 SUBMITTING 失敗(仍會結案)",
                                exc_info=True)

    def _settle(**kw_settle):
        if not (_led is not None and _did):
            return
        try:
            _led.settle(_did, **kw_settle)
        except Exception:
            logging.debug("[delivery] 寫回止掛寄送結果失敗(略過)", exc_info=True)

    try:
        # [2026-07-30 外審 P2-02] category 決定吃哪一份寄信配額。不傳＝臨床
        # （止掛提醒是這個 helper 的主要用途）；系統／除錯類的呼叫端自己標明。
        # ★具名參數,不用 `**kw`★:那個 dict 是 `dict[str, str]`,展開時
        #   pyright 會拿 str 去比對【每一個】關鍵字參數的型別(含新加的
        #   bool/int 參數)—— 每加一個參數就多一筆假的型別債。
        def _rcpt_landed(accepted, refused) -> bool:
            """★逐位 RCPT 結果在 DATA 之前落地★(外審 2026-08-17 P1-01)。

            止掛信也走同一條路:「A 收 B 拒」若等 send 回來才寫帳,中間
            crash 就只剩「信在寄件備份裡」—— 整封 Message-ID 回查會把 B
            也判成已送達。落不了地不中止(臨床通知 availability-first),
            只是那一封退回舊的風險等級。

            ★帳本寫不進去時,在 DATA 之前改存跨 process 寄存處★
            (外審第五輪 P1-02):`LedgerUnavailable` 是這套設計明確要處理
            的故障,而寄存處是純檔案 —— 帳本掛了照樣寫得進去。舊寫法要等
            SMTP 回來、呼叫端跑到 `_persist_known_refusals()` 才會存;
            中間斷電就什麼證據都沒有,回查把被拒的那位判成已送達。
            """
            if not (_led is not None and _did and refused):
                return True
            try:
                _led.record_refusals(_did, refused)
                return True
            except Exception:
                logging.debug("[delivery] 止掛信逐位拒收落地失敗",
                              exc_info=True)
            try:
                from cmuh_common.delivery_reconcile import (  # noqa: PLC0415
                    stash_refusal,
                )
                if stash_refusal(_did, refused):
                    logging.warning("[delivery] 止掛信逐位拒收改存寄存處"
                                    "(帳本此刻不可用)")
                    return True
            except Exception:
                logging.debug("[delivery] 止掛信拒收寄存也失敗", exc_info=True)
            logging.error("[delivery] ★這一封止掛信沒有 durable 的逐位證據★"
                          " —— 帳本與寄存處都寫不進去;若中途斷電,"
                          "被拒的收件人可能被回查誤判成已送達")
            return False

        refused = send_mail(recipients=recipients, subject=subject, body=body,
                            attachment_path=None, timeout=timeout,
                            # 不傳＝臨床(止掛提醒是這個 helper 的主要用途);
                            # 系統／除錯類的呼叫端自己標明(外審 P2-02)。
                            category=(category or CATEGORY_CLINICAL),
                            message_id=(_msgid or None),
                            # ★只留一層重試★(外審第五輪 P1-01):內層重試
                            #   會讓 RCPT 證據跨嘗試累積(第一次被拒、第二次
                            #   收下 → 帳上還留著 TRANSIENT → 補寄再寄一封
                            #   給已經收到的人)。失敗不記去重,下一輪掃描
                            #   本來就會再寄,所以不會因此漏掉這則提醒。
                            max_retries=0,
                            on_rcpt_result=_rcpt_landed) or {}
        _settle(refused=refused)
        if refused:
            # [2026-07-26 外審] send_mail 的回傳值【不可】丟掉:部分收件人被拒時
            # smtplib 是正常返回的,舊版一律回 True → 呼叫端把這則告警記成「已寄出」
            # 並永久去重 → 那些人這輩子都收不到這則止掛/稽核/改版告警,而且無跡可循。
            #
            # 為什麼仍回 True(而不是 False):至少有一個人收到了,這則事件確實已發出。
            # 回 False 會讓呼叫端不記錄去重 → 每個掃描週期都重寄 → 已收到的人被重複
            # 轟炸,而被拒的位址(打錯字/不存在)不會因為重寄就變好。真正的修法是把
            # 錯的收件人改掉,所以這裡把「誰沒收到」用 error 級別講清楚給人看。
            logging.error(
                "[ALERT] 「%s」有收件人沒收到信:%s —— 請檢查收件人設定(位址打錯/"
                "信箱已滿);其餘收件人已送達,本則不會重寄以免重複轟炸",
                subject, ", ".join(sorted(str(r) for r in refused)))
        return SendResult(True)
    except SmtpNotConfiguredError as e:
        _settle(failed=True)
        logging.warning("止掛提醒寄信跳過（SMTP 尚未設定）：%s", e)
        return SendResult(False)
    except DeliveryOutcomeUnknown as e:
        _settle(unknown=True)
        # ★[2026-08-07 外審] 「結果不明」不可以當成失敗★
        #   舊版讓它掉進下面的 `except Exception` → 回 False → 呼叫端釋放 claim
        #   → 下一輪掃描再寄一次。但 UNKNOWN 的定義正是「伺服器可能已經收下」,
        #   於是醫師收到兩封(甚至每輪一封)同樣的止掛提醒。
        #
        #   ★為什麼回 True(視為已寄)★
        #   ★[2026-08-08 外審第 10 輪 P1-03] 這裡原本寫著「UNKNOWN 只在
        #    【DATA 已提交】時才成立」—— 那句話當時【是假的】★:smtp_mail 的
        #    `_submit` 包住的是整個 `send_message()`,連 MAIL FROM / RCPT TO
        #    階段的逾時都被蓋上「已提交」的章,然後在這裡被當成已寄、永久去重。
        #    現在 `_submit` 改用低階流程,ambiguous 的邊界真的落在 `data()` 上,
        #    這句話才第一次成立。留著這段歷史,是因為「註解宣稱的性質，實作
        #    未必真的有」正是這個專案反覆踩到的那個坑。
        #   那個時點 Gmail 幾乎必然已經收下。相較之下:
        #     回 False → 幾乎一定重複寄(而且會每輪重複);
        #     回 True  → 只有在「真的沒送到」的少數情況才會漏一則。
        #   兩害相權取其輕,並且用 error 級別把它講清楚,讓人可以事後查證。
        #   (真正的解法是持久化 delivery ledger + Message-ID 回查 Gmail Sent,
        #    屬於還沒做的架構項;在那之前這是最不傷人的選擇。)
        logging.error(
            "[ALERT] 「%s」寄送結果不明(伺服器可能已收下,逾時沒看到最終回應)"
            " → 本則【視為已寄、不重寄】以免醫師收到重複提醒;"
            "請到 Gmail 寄件備份確認是否送達:%s", subject, e)
        return SendResult(True, unknown=True, delivery_id=_did,
                          message_id=_msgid,
                          business_key=business_key)
    except Exception as e:
        _settle(failed=True)
        logging.warning("止掛提醒 SMTP 寄信失敗：%s", e)
        return SendResult(False)


def _flush_delivery_ledger_before_exit() -> None:
    """關閉前把【寄送帳本】還沒落地的變更補寫一次。

    ★[2026-08-08 外審第 10 輪第 3 回 P2-2]★ 這裡原本只排空【動作稽核】帳本
    (`_flush_ledger_before_exit`),寄送帳本完全沒被收尾 —— 而主程式是走
    `os._exit(0)` 結束的,`atexit` 不會跑。寫回失敗用完有界重試之後,
    那筆終局狀態就只留在記憶體,磁碟上還是 SUBMITTING。
    """
    try:
        led = _alert_ledger_obj
    except Exception:
        return
    if led is None:
        return
    try:
        led.flush()
    except Exception:
        logging.debug("[delivery] 關閉前補寫寄送帳本失敗(忽略)", exc_info=True)


_alert_reconciler = None
_alert_reconciler_lock = threading.Lock()
_alert_reconcile_inflight = False


def _kick_off_alert_reconcile(after=None) -> bool:
    """在背景跑一輪止掛信回查。→ 有沒有真的開起來（single-flight）。

    ★[外審第 2 輪 #3] 絕不可以串在刷新的關鍵路徑上★
    第一版直接在刷新 worker 裡同步呼叫。一輪最多回查 5 筆，每一筆
    `find_message_in_sent()` 各自開一條 IMAP 連線、socket timeout 12 秒 ——
    IMAP 主機不可達時，**掛號資料在送出第一個查詢之前就先卡 60 秒以上**，
    而且每 10 分鐘重來一次。止掛提醒本身就會跟著延遲。
    為了觀測寄信結果而延後臨床資料，方向完全反了。

    ★single-flight★ 上一輪還沒跑完就不要再開一條：IMAP 慢的時候，
    每次刷新各開一條執行緒會累積成一堆卡住的連線（而它們正是慢的原因）。
    """
    global _alert_reconcile_inflight
    with _alert_reconciler_lock:
        if _alert_reconcile_inflight:
            logging.debug("[delivery] 上一輪回查還沒結束 → 這次不另開")
            return False
        _alert_reconcile_inflight = True

    def _worker():
        global _alert_reconcile_inflight
        try:
            try:
                _reconcile_alert_deliveries()
            except Exception:
                logging.debug("[delivery] 背景回查失敗(不影響任何事)",
                              exc_info=True)
            # ★[#71] 掃描【一定要在回查之後】★ 它要用的是收斂【之後】的
            #   帳本狀態；排在前面的話，每一輪看到的都是上一輪的結果。
            # ★而且回查失敗時照樣要跑★ 逾期解除抑制那條路不可以依賴
            #   回查成功 —— 那正是「出口依賴一個會壞的東西」。
            #   所以它在【外層】try 裡、自己再包一層，不是接在 except 後面。
            if after is not None:
                try:
                    after()
                except Exception:
                    logging.debug("[ALERT] 抑制紀錄掃描失敗", exc_info=True)
        finally:
            with _alert_reconciler_lock:
                _alert_reconcile_inflight = False

    try:
        threading.Thread(target=_worker, name="AlertReconcile",
                         daemon=True).start()
        return True
    except Exception:
        # 開不出執行緒(資源耗盡)→ 放掉旗標，下一輪再試。★不可以留著卡住★
        with _alert_reconciler_lock:
            _alert_reconcile_inflight = False
        logging.debug("[delivery] 開不出回查執行緒", exc_info=True)
        return False


def _reconcile_alert_deliveries(now=None, finder=None) -> int:
    """把【止掛信】帳上的 UNKNOWN／卡住的 SUBMITTING 拿去寄件備份回查。

    ★[2026-08-09 外審 P1-04] 主程式也必須自己收斂★
    回查原本只寫在 `consult_query.py` 裡,但寫進這本帳的有兩支程式 ——
    止掛提醒信是【主程式】寄的。只跑主程式、沒裝會診查詢的診間電腦,
    那些 UNKNOWN 與卡住的 SUBMITTING **永遠不會有人去收斂**;
    一旦把帳本接成寄送閘門,它們會永久擋住同一個 business key 的重寄。

    實作與會診端共用 `cmuh_common.delivery_reconcile`,節流是跨 process 的
    (同一台機器上兩支程式不會同時回查同一批)。fail-open:壞掉不影響刷新。
    """
    global _alert_reconciler
    try:
        with _alert_reconciler_lock:
            if _alert_reconciler is None:
                from cmuh_common.delivery_reconcile import Reconciler
                # lambda = 延遲查找（見 consult_query 同一處的說明）
                _alert_reconciler = Reconciler(lambda: _get_alert_ledger(),
                                               tag="delivery/alert")
            rec = _alert_reconciler
        return rec.run_once(now=now, finder=finder)
    except Exception:
        logging.debug("[delivery] 止掛信回查失敗(不影響刷新)", exc_info=True)
        return 0
