# -*- coding: utf-8 -*-
"""主程式的「打卡狀態」燈號：登入院內打卡網站，讀今天的上下班打卡紀錄。

只查詢、不打卡；自動打卡是另一支程式（`src/autoclock.py`）。分成兩半：
  * 查詢：共用一個隱藏的 Chrome，閒置 10 分鐘就關掉；查詢失敗就換新的，
    關不掉的會強制結束；
  * 燈號（`ClockStatusMixin`）：背景查詢、收結果、上色，暫時性失敗 3 分鐘後重試。

兩條不能放寬的規則：
  * 帳號密碼錯誤絕不自動重試，否則會把帳號鎖住；
  * 每次查詢都帶編號，主執行緒只收最新一次的結果，卡住的舊查詢不能蓋掉新的。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
[2026-12-22 使用者定案] 不再內建預設帳密：每台電腦點燈號自行設定，存在本機
`settings/credentials.json`；已經有這個檔的電腦照舊使用。
"""
from __future__ import annotations

import base64
import logging
import os
import threading
import time
import tkinter as tk
from datetime import date, time as dt_time
from tkinter import ttk
from typing import TYPE_CHECKING, Any

from cmuh_common.atomic_io import atomic_write_json as _atomic_write_json
from cmuh_common.bounded_executor import RejectedExecutionError
from cmuh_common.config_io import load_json_dict
from cmuh_common import ui_theme as theme
from cmuh_common.paths import get_conf_path
from cmuh_common.ui_messages import UiClockStatusMessage, put_ui_message

LOGIN_URL = "http://10.20.8.47/peoplesystem/electron_card/login.aspx"
LOCATORS = {
    "username": ("id", "TB_logid"),
    "password": ("id", "TB_pwd"),
    "login_button": ("id", "bt_login"),
    "system_time": ("id", "lb_systime"),
    "swipe_table": ("id", "Gv_attppre"),
    "execute_button": ("id", "bt_electron"),
    "login_error_message": ("id", 'lblErrorMessage'),
}


def _initialize_status_driver():
    """[2026-05-25 v15] 改用 cmuh_common.chrome_options.build_chrome_options
    共用版 — 跟 autoclock 用同一份 flag (含 mute-audio / renderer-process-limit /
    js-flags max-old-space-size 等省 RAM flag)。
    預期 headless Chrome RSS 從 ~250MB 降到 ~150MB。
    """
    logging.info("Initializing headless WebDriver for status check...")

    try:
        from selenium import webdriver
        from cmuh_common.chrome_options import build_chrome_options
    except ImportError:
        logging.error("Selenium modules not found during runtime import.")
        return None

    try:
        # [優化] Selenium 4.6+ 自動呼叫底層 Selenium Manager 載入驅動，秒開毫秒就緒
        driver = webdriver.Chrome(options=build_chrome_options(headless=True))
        # [2026-06-26] 設網頁載入逾時:院方系統半夜維護/網路閒置斷線時 driver.get 可能【無限期】
        # 卡住 → 打卡查詢執行緒永遠不結束 → _clock_status_worker_running 旗標卡死 → 之後 08:00/
        # 17:03/手動全部被「上一輪仍在查詢」擋掉(跨日後就再也不更新,得重開程式)。設逾時 → 卡住會
        # 丟 TimeoutException、查詢正常結束、旗標歸零。(比照 punch_status.query_accounts_today。)
        try:
            driver.set_page_load_timeout(_STATUS_DRIVER_PAGELOAD_TIMEOUT)
        except Exception:
            logging.debug("set_page_load_timeout 失敗", exc_info=True)
        logging.info("Headless WebDriver initialized successfully.")
        return driver
    except Exception as e:
        logging.error(f"Failed to initialize headless WebDriver: {e}")
        return None


# =============================================================================
# [O3] 常駐 Chrome 池：避免每次按打卡狀態都重新啟動 Chrome（省 ~3 秒）
# 30 分鐘 idle 後自動 quit；程式退出時 atexit 確保 quit
# =============================================================================
_status_driver_pool = {
    "driver": None,
    "last_used": 0.0,
    # 每次切離 driver 都遞增；讓仍在健康檢查／初始化的舊 caller 知道自己已失效。
    "epoch": 0,
    "lock": threading.Lock(),
    "init_lock": threading.Lock(),
}
# [2026-05-25 v15 RAM 優化] 30 分鐘 → 10 分鐘。打卡狀態查詢一天最多 3-4 次
# (08:00 / 17:03 daily + 手動觸發)，30 分鐘太久。10 分鐘 idle 釋放，
# 下次重新 spin up 約 1-2 秒對使用者觀感無差，省 ~150-250MB Chrome RAM。
_STATUS_DRIVER_IDLE_TIMEOUT = 10 * 60
# [2026-06-26] 常駐查詢 driver 的網頁載入逾時(秒)。防 driver.get 無限期卡住 → 查詢執行緒不死、
# _clock_status_worker_running 旗標不會卡死(跨日後打卡狀態查詢全停的根因)。
_STATUS_DRIVER_PAGELOAD_TIMEOUT = 30
# 打卡查詢「正在查詢」旗標的年齡上限(秒)。超過視為上一輪卡死、允許強制開新一輪(自癒雙保險)。
_CLOCK_WORKER_MAX_AGE_SEC = 180

# ── 打卡查詢錯誤分類（2026-07-16）──────────────────────────────────────────────
# [GPT-5.6 架構審查 P1] 登入/帳密錯原本與逾時同走「灰燈 + 自動重試」→ 錯密碼會被
# 每波重試 5 次(一天 3 波)反覆送出,有【鎖帳號】風險。改成結構化 error_kind:只有
# transient(逾時/driver crash/網路)才自動重試;auth(帳密錯)與 disabled(刻意停用)絕不重試。
CLOCK_ERR_AUTH = "auth"            # 帳號/密碼錯、登入被拒 → 絕不自動重試(防鎖帳號)
CLOCK_ERR_DISABLED = "disabled"   # 刻意停用(院外模式)→ 不重試
CLOCK_ERR_UNSET = "unset"         # 這台電腦還沒設定帳密 → 不查詢、不重試，請使用者設定
CLOCK_ERR_TRANSIENT = "transient"  # 逾時 / driver crash / 網路 / 未分類 → 可自動重試
# [2026-07-16] 原 CLOCK_ERR_PORTAL_CHANGED(以表格元素缺當改版信號)已撤回:空表本來就不
# 渲染表格 → 會把「今天未打卡」誤判成改版。打卡表層級無可靠改版信號,故不設此類。


def _clock_error(text, kind: str = CLOCK_ERR_TRANSIENT) -> dict:
    """打卡查詢錯誤結果。error=UI 顯示字串(維持既有短字串);error_kind 供重試閘門判斷。"""
    return {"error": str(text)[:40], "error_kind": kind}


def load_clock_account() -> tuple[str, str] | None:
    """本機設定的（帳號, 密碼）；沒設定或內容損壞回 None。只讀，不會改寫檔案。"""
    path = get_conf_path('credentials.json')
    if not os.path.exists(path):
        return None
    cred = load_json_dict(path, {}, merge_defaults=False)
    try:
        username = base64.b64decode(cred.get('u', '')).decode('utf-8')
        password = base64.b64decode(cred.get('p', '')).decode('utf-8')
    except (ValueError, TypeError):     # 不是 base64／不是 UTF-8／型別不對
        logging.warning("credentials.json 內容損壞，請重新設定打卡帳號", exc_info=True)
        return None
    return (username, password) if username and password else None


def save_clock_account(username: str, password: str) -> None:
    """存成本機設定（base64 只是格式，不是加密；檔案不進版控）。"""
    _atomic_write_json(get_conf_path('credentials.json'), {
        'u': base64.b64encode(username.encode('utf-8')).decode('ascii'),
        'p': base64.b64encode(password.encode('utf-8')).decode('ascii'),
    })


def _get_or_create_status_driver():
    """取得常駐 status driver。若不存在或已 idle 超時就重建。

    [2026-05-22 v45 P0-2 修補] driver.quit() 移到鎖外。原本持鎖 quit
    若 chromedriver hang 會卡 30s+，期間所有等 lock 的 caller (掛號狀態
    refresh、UI thread) 全部排隊。task #69 標 completed 但實際上沒改完。
    """
    import time as _t
    pool = _status_driver_pool
    with pool["lock"]:
        caller_epoch = pool["epoch"]
    while True:
        old_driver_to_quit = None
        with pool["lock"]:
            if pool["epoch"] != caller_epoch:
                return None
            driver = pool["driver"]
            now = _t.time()
            if (driver is not None
                    and (now - pool["last_used"]) > _STATUS_DRIVER_IDLE_TIMEOUT):
                old_driver_to_quit = driver
                pool["driver"] = None
                pool["last_used"] = 0.0
                pool["epoch"] += 1
                caller_epoch = pool["epoch"]
                driver = None
            init_lock = pool["init_lock"]

        if old_driver_to_quit is not None:
            _discard_status_driver(old_driver_to_quit)

        if driver is not None:
            # WebDriver RPC 可能永久卡住，絕不可持 pool lock 呼叫。否則 180 秒
            # 接管想 detach 舊 driver 時會連 UI thread 一起卡在這把鎖上。
            try:
                _ = driver.window_handles
            except Exception:
                logging.info("既有 status driver 已死，重建")
                with pool["lock"]:
                    # 晚到的失敗不能讓失效 caller 重試後借走接管者的新 session。
                    if pool["epoch"] != caller_epoch or pool["driver"] is not driver:
                        return None
                    pool["driver"] = None
                    pool["last_used"] = 0.0
                    pool["epoch"] += 1
                    caller_epoch = pool["epoch"]
                _discard_status_driver(driver)
                continue
            with pool["lock"]:
                # 健康檢查期間可能已被超齡接管切離；舊 driver 不可再交給 caller。
                if pool["epoch"] == caller_epoch and pool["driver"] is driver:
                    pool["last_used"] = _t.time()
                    return driver
            return None

        # 同世代共用 init_lock；接管會換鎖，不讓卡死的舊 initializer 阻塞新世代。
        with init_lock:
            with pool["lock"]:
                if pool["epoch"] != caller_epoch:
                    return None
                if pool["driver"] is not None:
                    continue
                init_epoch = pool["epoch"]
            candidate = _initialize_status_driver()
            with pool["lock"]:
                if pool["driver"] is None and pool["epoch"] == init_epoch:
                    pool["driver"] = candidate
                    pool["last_used"] = _t.time()
                    return candidate
            # 初始化期間已被超齡接管切離；這個舊 caller 不可重試後拿到新 session。
            if candidate is not None:
                _discard_status_driver(candidate)
            return None


def _take_status_driver():
    """把查詢用的 Chrome 從共用的位置拿走（只在這裡動欄位，很快）；下一次查詢會自己開新的。沒有就回 None。"""
    pool = _status_driver_pool
    with pool["lock"]:
        driver = pool["driver"]
        if driver is not None:
            pool["driver"] = None
            pool["last_used"] = 0.0
            pool["epoch"] += 1
    return driver


def close_idle_status_driver() -> bool:
    """十分鐘沒用就把隱形 Chrome 收掉（獨佔約 100 MB 以上）；主程式每 5 分鐘呼叫。回傳有沒有收。

    平常一查完就收了（見 `run_check`），這裡是保險。

    以前只有「下一次查詢」時才檢查，一整天沒查就一直開著（使用者 2026-12-28「速度」）。
    一次查詢最久 `_CLOCK_WORKER_MAX_AGE_SEC` 秒，遠比閒置時間短，不會收到正在用的。"""
    import time as _t
    pool = _status_driver_pool
    with pool["lock"]:
        driver = pool["driver"]
        if driver is None or _t.time() - pool["last_used"] <= _STATUS_DRIVER_IDLE_TIMEOUT:
            return False
        pool["driver"] = None
        pool["last_used"] = 0.0
        pool["epoch"] += 1
    logging.info("[O3] 打卡查詢用的 Chrome 閒置 %d 分鐘，先收掉", _STATUS_DRIVER_IDLE_TIMEOUT // 60)
    _discard_status_driver(driver)
    return True


# 丟棄 driver 時 graceful quit 的寬限秒數;逾時依該 driver 的 chromedriver PID 砍行程樹
# (正常 quit <2s;卡死才會走到砍樹)。
_STATUS_DISCARD_QUIT_GRACE_SEC = 8


def _kill_driver_tree(proc) -> None:
    """結束 chromedriver 與它的子行程;子行程列不出來或砍不掉,主行程仍一定要砍。

    [2026-12-22] 原本列舉與砍主行程在同一個 try:列舉一出例外就整段跳過,卡死的
    chromedriver 與 Chrome 全部留著。主行程砍不掉的例外交給呼叫端處理。"""
    try:
        children = proc.children(recursive=True)   # 要先列:主行程死後就查不到子行程
    except Exception:
        logging.warning("列舉 chromedriver PID %s 子行程失敗，只結束主行程",
                        proc.pid, exc_info=True)
        children = []
    for child in children:
        try:
            child.kill()
        except Exception:
            logging.debug("結束 chromedriver 子行程失敗（略過）", exc_info=True)
    proc.kill()


def _discard_status_driver(failed_driver=None) -> None:
    """丟棄失敗的常駐 driver（下一次查詢會重建全新 Chrome，spin up 約 1-2 秒）。

    [2026-07-15 跨夜] 打卡查詢失敗時呼叫：pool 健康檢查（window_handles）只驗 browser
    行程活著，renderer 已死（"tab crashed"/"disconnected"，程式放跨夜最常見）時仍會把
    壞 driver 交回 → 若不丟棄，之後每一輪（含失敗自動重試）都拿到同一個壞 driver 永久
    失敗；且重試會一直刷新 last_used，連 10 分鐘 idle 淘汰都永遠不觸發。

    [codex] 帶 failed_driver 做身分比對：180s worker-age 保險允許新舊查詢重疊，舊查詢
    「晚到的失敗」若無條件清池，會把新查詢正在用的【新 driver】quit 掉、害新查詢跟著
    失敗。只在池中仍是那個失敗的 driver 時才清池；已被汰換 → 只善後失敗的那份自己
    （新一輪汰換時多半已 quit 過，重複 quit 由 except 容忍）。None＝無條件清（相容）。
    比照 _get_or_create_status_driver：鎖內只 nullify、鎖外 quit（chromedriver hang 時
    不可佔住 pool lock 拖累掛號 refresh/UI）。"""
    pool = _status_driver_pool
    with pool["lock"]:
        cur = pool["driver"]
        if failed_driver is None or cur is failed_driver:
            pool["driver"] = None
            pool["last_used"] = 0.0
            pool["epoch"] += 1
            pool["init_lock"] = threading.Lock()
            to_quit = cur if cur is not None else failed_driver
        else:
            to_quit = failed_driver   # 池中已是新 driver → 不動池,只收失敗的那份
    if to_quit is not None:
        # [codex P1] quit 丟 daemon 緒非同步執行:chromedriver 卡死時 quit 可能永不返回
        # (repo 前例:_release_status_driver 因此改走 taskkill)。若在失敗路徑同步 quit,
        # 查詢的 error 回不去、worker 旗標清不掉、3 分鐘重試也排不了——修跨夜反被 quit
        # 卡死。
        # [codex P2] daemon 緒內做「有界清理」:graceful quit 給寬限秒數,逾時就依【該
        # driver 專屬的 chromedriver PID】精準砍行程樹——否則卡死的 quit 會讓整棵
        # Chrome 樹殘留,每次重試再開新 driver,一波最多累積 5 棵(程式跨夜長跑不會經過
        # atexit 清理)。砍樹後卡住的 quit 連線會斷開自行出錯返回,緒也跟著收掉;
        # 依 PID 鎖定該份 driver,不掃全域、不影響池中的新 driver(身分比對見上)。
        try:
            _svc_pid = to_quit.service.process.pid
        except Exception:
            _svc_pid = None

        def _quit_async(d=to_quit, svc_pid=_svc_pid):
            done = threading.Event()

            def _graceful():
                try:
                    d.quit()
                except Exception:
                    logging.debug("discard status driver quit 失敗", exc_info=True)
                finally:
                    done.set()

            try:
                threading.Thread(target=_graceful, name="StatusDriverQuit",
                                 daemon=True).start()
            except Exception:
                logging.debug("discard graceful quit 緒啟動失敗", exc_info=True)
                done.set()
            if done.wait(_STATUS_DISCARD_QUIT_GRACE_SEC):
                return
            if not svc_pid:
                logging.warning("打卡 driver quit 卡住且無 chromedriver PID 可砍（放生）")
                return
            try:
                import psutil as _ps
                _kill_driver_tree(_ps.Process(svc_pid))
                logging.warning("打卡 driver quit 卡住(>%ds)，已強制結束 chromedriver "
                                "PID %s 行程樹", _STATUS_DISCARD_QUIT_GRACE_SEC, svc_pid)
            except Exception:
                # 砍不掉就會殘留 → 要看得見(原本 debug,正式環境與 CI 都查不到原因)
                logging.warning("打卡 driver quit 卡住，強制結束 chromedriver PID %s 失敗",
                                svc_pid, exc_info=True)
        try:
            threading.Thread(target=_quit_async, name="StatusDriverDiscard",
                             daemon=True).start()
        except Exception:
            logging.debug("discard quit thread 啟動失敗（略過）", exc_info=True)


def _release_status_driver():
    """程式結束時 quit 常駐 driver。

    [2026-05-22 v45 P1-5 修補] 改 taskkill 不走 driver.quit()。
    atexit 路徑可能跟卡死的 thread 互相等鎖；taskkill chromedriver
    直接砍進程，不等 graceful shutdown，永遠不會 hang。
    """
    pool = _status_driver_pool
    # 鎖內只 nullify (不 quit)
    with pool["lock"]:
        pool["driver"] = None
    # 鎖外 taskkill chromedriver 子進程
    try:
        import psutil as _psutil
        my_pid = os.getpid()
        for p in _psutil.process_iter(["pid", "name"]):        # 父程式只問 chromedriver 的：每個都問要好幾秒
            try:
                n = (p.info.get("name") or "").lower()
                if "chromedriver" not in n:
                    continue
                if p.ppid() != my_pid:
                    continue
                _kill_driver_tree(p)
            except (_psutil.NoSuchProcess, _psutil.AccessDenied, Exception):
                continue
    except Exception:
        logging.debug("status driver release taskkill 例外", exc_info=True)


import atexit as _atexit
_atexit.register(_release_status_driver)


def _dismiss_status_driver_alert(driver) -> bool:
    """清掉常駐 Chrome 頁面上殘留的 JS alert，回傳是否清掉了至少一個。

    [2026-07-14 實機] 打卡網站閒置一段時間會彈「閒置時間過長，將被導向登入畫面！」的
    JS alert。常駐 status driver 上一輪查完停在打卡頁,放著跨過閒置逾時後那個【未處理的
    alert】會讓下一次查詢的 driver.get()／任何頁面指令直接拋 UnexpectedAlertPresentException
    → 整個打卡狀態查詢失敗、UI 顯示不出打卡狀態(reg64 掛號查詢不受影響,故只有打卡壞)。
    查詢開頭先把它 accept 掉即可恢復(本函式每次查詢都會重新 driver.get 登入頁+重登)。
    迴圈上限 3 次:accept 後極少數情況頁面會再冒一個,給幾次;正常一次就清完。"""
    cleared = False
    for _ in range(3):
        try:
            alert = driver.switch_to.alert
            txt = (alert.text or "").strip()
            alert.accept()
            cleared = True
            logging.info("[打卡] 清除殘留 alert：%s", txt[:40])
        except Exception:
            break
    return cleared


# --- [修正] 打卡狀態抓取 (修正密碼錯誤Alert處理 + TAB優化) ---
# [O3] 改用常駐 Chrome（_get_or_create_status_driver），首次後再按只要 1-2 秒
def _get_swipe_status_from_web(username, password):
    # 定義檢查區間
    AM_START = dt_time(7, 30); AM_END = dt_time(8, 0)
    PM_START = dt_time(17, 0); PM_END = dt_time(17, 30)

    driver = _get_or_create_status_driver()
    if not driver: return _clock_error("Driver失敗", CLOCK_ERR_TRANSIENT)

    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    # [新增] 引入 UnexpectedAlertPresentException
    from selenium.common.exceptions import TimeoutException, StaleElementReferenceException, UnexpectedAlertPresentException
    from selenium.webdriver.common.keys import Keys
    import time

    wait = WebDriverWait(driver, 15)
    result: dict[str, bool | None] = {'上班': None, '下班': None}

    try:
        # [2026-07-14] 常駐 Chrome 重用時,先清掉上一輪 session 閒置逾時殘留的 alert
        # (「閒置時間過長，將被導向登入畫面」)。否則接下來的 driver.get 會撞
        # UnexpectedAlertPresentException 而整個查詢失敗 → 放著跨過閒置逾時後打卡狀態就
        # 查不到。清完再照常重新 get 登入頁 + 重登。get 若仍撞殘留 alert(清除與 get 之間
        # races),再清一次重試一次。
        _dismiss_status_driver_alert(driver)
        try:
            driver.get(LOGIN_URL)
        except UnexpectedAlertPresentException:
            _dismiss_status_driver_alert(driver)
            driver.get(LOGIN_URL)

        # 1. 輸入帳號並觸發 PostBack
        try:
            user_elem = wait.until(EC.element_to_be_clickable((By.ID, "TB_logid")))
            user_elem.clear()
            user_elem.send_keys(username)
            user_elem.send_keys(Keys.TAB) # 模擬 TAB 觸發刷新
        except Exception as e:
            logging.error(f"輸入帳號時發生錯誤: {e}")

        time.sleep(0.5) # 等待PostBack刷新

        # 2. 輸入密碼
        try:
            pwd_elem = wait.until(EC.visibility_of_element_located((By.ID, "TB_pwd")))
            pwd_elem.clear()
            pwd_elem.send_keys(password)
        except StaleElementReferenceException:
            time.sleep(1)
            pwd_elem = driver.find_element(By.ID, "TB_pwd")
            pwd_elem.clear()
            pwd_elem.send_keys(password)

        # 3. 點擊登入
        login_success = False
        for attempt in range(2):
            try:
                logging.info(f"嘗試點擊登入 (第 {attempt+1} 次)...")
                login_btn = wait.until(EC.element_to_be_clickable((By.ID, "bt_login")))
                driver.execute_script("arguments[0].click();", login_btn)

                # [2026-07-06] 登入成功錨點改用 lb_systime,不再等 Gv_attppre。空的 ASP.NET
                # GridView(當日尚無刷卡紀錄)不渲染任何 <table> → 等 Gv_attppre 會逾時 → 誤判
                # 「登入逾時/失敗」(打卡查詢整天壞掉的根因)。lb_systime 在登入後一定存在(空表
                # 也在);下方 JS querySelectorAll 對不存在的表安全回 []=今日無紀錄。
                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "lb_systime")))
                login_success = True
                break

            # [關鍵新增] 捕捉「密碼錯誤」或其他 Alert 彈窗
            except UnexpectedAlertPresentException as e:
                alert_text = e.alert_text
                logging.error(f"登入時遇到 Alert: {alert_text}")
                # [P1] 登入被 portal 以 alert 拒絕＝帳密/帳號問題 → AUTH,絕不自動重試(防鎖帳號)
                return _clock_error(alert_text, CLOCK_ERR_AUTH)

            except TimeoutException:
                logging.warning("點擊後未偵測到頁面跳轉，可能點擊無效，準備重試...")
                # 如果有 Alert 擋住，這裡也嘗試切換去接受它
                try:
                    driver.switch_to.alert.accept()
                    return _clock_error("密碼/帳號錯誤", CLOCK_ERR_AUTH)   # [P1] AUTH 不重試
                except Exception:
                    pass

                try:
                    driver.find_element(By.ID, "bt_login")
                except Exception:
                    break

        if not login_success:
            # 登入沒成功但也【沒】撞到帳密 alert(上面 AUTH 已先攔)→ 多為 portal 慢/頁面
            # 未跳轉的暫時性問題 → TRANSIENT,允許有界自動重試。
            return _clock_error("登入逾時/失敗", CLOCK_ERR_TRANSIENT)

        # 4. 解析資料
        sys_date = date.today()
        try:
            txt_elem = driver.find_element(By.ID, "lb_systime")
            txt = txt_elem.text
            if "年" in txt:
                y_str = txt.split('年')[0]
                m_str = txt.split('年')[1].split('月')[0]
                d_str = txt.split('月')[1].split('日')[0]
                sys_date = date(int(y_str)+1911, int(m_str), int(d_str))
                logging.info(f"網站系統日期: {sys_date}")
        except Exception:
            logging.warning(f"解析網站日期失敗，使用本機日期: {sys_date}")

        # [2026-07-16 撤回打卡改版偵測] 原本想用「#Gv_attppre 表格元素是否存在」當 portal
        # 改版信號,但【空的 ASP.NET GridView(當日尚無刷卡紀錄)本來就不渲染任何 <table>】
        # (見上方 lb_systime 錨點註解、punch_status.py) → 表格不存在＝【今天還沒打卡】,
        # 不是改版。把它當改版會在「早上未打卡」(最該顯示未打卡的時刻)灰燈+不重試,反而
        # 隱藏最重要訊號(GPT-5.6/實測)。故還原:表格不在＝0 列＝未打卡,正常顯示。
        # (登入成功已由 lb_systime 錨點保護;若 portal 把 lb_systime 改名 → 等不到 → 走
        #  登入逾時。表格層級無可靠改版信號,不做勝過做錯——同 reg64 的保守判斷。)
        rows_data = driver.execute_script("""
            var rows = document.querySelectorAll("#Gv_attppre tbody tr");
            var data = [];
            for (var i = 1; i < rows.length; i++) {
                var cols = rows[i].querySelectorAll("td");
                if (cols.length >= 3) {
                    data.push([
                        cols[0].innerText.trim(),
                        cols[1].innerText.trim(),
                        cols[2].innerText.trim()
                    ]);
                }
            }
            return data;
        """) or []

        swipes = []
        if rows_data:
            for row in rows_data:
                d_str, t_str, type_str = row
                try:
                    if len(d_str) == 7:
                        r_year = int(d_str[:3])
                        r_month = int(d_str[3:5])
                        r_day = int(d_str[5:7])
                        row_date = date(r_year + 1911, r_month, r_day)
                        if row_date == sys_date:
                            t_str = t_str.zfill(4)
                            swipes.append((t_str, type_str))
                            logging.info(f"找到今日打卡: {type_str} at {t_str}")
                except Exception:
                    continue

        def check_swipes(target_type, start_time, end_time):
            for t_str, typ in swipes:
                if typ == target_type:
                    try:
                        swipe_time = dt_time(int(t_str[:2]), int(t_str[2:]))
                        if start_time <= swipe_time <= end_time:
                            return True
                    except Exception:
                        continue
            return False

        if check_swipes("上班", AM_START, AM_END): result['上班'] = True
        else: result['上班'] = False if any(typ == "上班" for _, typ in swipes) else None

        if check_swipes("下班", PM_START, PM_END): result['下班'] = True
        else: result['下班'] = False if any(typ == "下班" for _, typ in swipes) else None

        return result

    except Exception as e:
        logging.error(f"打卡檢查發生錯誤: {e}")
        # [2026-07-15 跨夜] 走到這裡多半代表 driver/頁面已壞（tab crashed、載入逾時、
        # session 斷線）→ 丟棄【本輪失敗的】driver，下一輪（排程或失敗自動重試）重建全新
        # Chrome，不讓壞 driver 卡住之後所有查詢（健康檢查驗不出 renderer 死亡）。帶身分
        # 比對：重疊查詢時晚到的失敗不可清掉新查詢正在用的新 driver（見 discard 說明）。
        _discard_status_driver(driver)
        return _clock_error(str(e), CLOCK_ERR_TRANSIENT)
    # [O3] 注意：正常路徑不 driver.quit()！常駐 Chrome 由 _get_or_create_status_driver
    # 控管，10 分鐘 idle 自動 quit；程式結束時 atexit 也會清理。


class ClockStatusMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主程式借用的東西。"""

    if TYPE_CHECKING:
        root: tk.Tk
        ui_queue: Any
        bg_executor: Any
        clock_canvas: tk.Canvas
        light_in: int
        light_out: int
        text_in: int
        text_out: int
        val_out_of_hospital: bool
        _clock_status_worker_running: bool
        _clock_status_worker_started_at: float
        _clock_status_generation: int
        _clock_status_retry_count: int
        _clock_status_retry_after_id: str | None
        _clock_error_kind: str

    def update_clock_status_from_web(self, from_retry=False):
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, lambda: self.update_clock_status_from_web(from_retry))
            return
        if getattr(self, '_shutting_down', False):
            return
        # [2026-07-15 跨夜] 新一波查詢（排程/跨日/啟動/手動）重置重試預算——每波最多
        # 連續自動重試 _CLOCK_RETRY_MAX 次；重試自身(from_retry=True)不重置，否則上限失效。
        if not from_retry:
            self._clock_status_retry_count = 0
        if hasattr(self, 'val_out_of_hospital') and self.val_out_of_hospital:
            logging.info("院外模式開啟中，跳過打卡狀態查詢 (需內網)")
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=_clock_error("院外模式停用", CLOCK_ERR_DISABLED)))
            return
        if self._clock_status_worker_running:
            # [2026-06-26] 年齡保險:正常一輪查詢頂多幾十秒。若「正在查詢」已超過上限(疑似上一輪
            # 卡死、旗標沒歸零)→ 不再無限略過,視為上一輪已死、強制開新的一輪(自癒)。搭配 Part1
            # 的 page-load 逾時,理論上不會卡住;此為雙保險,避免任何意外讓打卡狀態跨日後永遠不更新。
            started = getattr(self, '_clock_status_worker_started_at', 0.0)
            if (time.time() - started) < _CLOCK_WORKER_MAX_AGE_SEC:
                logging.info("打卡狀態上一輪仍在查詢，略過重複請求")
                return
            logging.warning(
                "打卡狀態上一輪查詢疑似卡住(>%d秒)，強制開新一輪", _CLOCK_WORKER_MAX_AGE_SEC)
            # 先把舊 session 從 pool 原子切離，再提交新 worker。否則新 worker 會拿到
            # 與卡死舊 worker 同一個 Selenium driver，所謂「接管」只會一起卡住。
            _discard_status_driver()

        # [GPT-5.6 P1 pass1] 世代序號在【發布 querying 之前】就遞增,並讓後續 worker 結果
        # 一律帶 gen 由主緒消費端閘控 → 晚到的舊世代結果一定排在新 querying 之後也會被拒。
        self._clock_status_generation += 1
        gen = self._clock_status_generation
        put_ui_message(self.ui_queue,
                       UiClockStatusMessage(status_data='querying'))

        try:
            account = load_clock_account()
        except Exception as e:
            logging.error(f"讀取打卡帳號失敗: {e}")
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=_clock_error("帳號讀取失敗", CLOCK_ERR_TRANSIENT)))
            return
        if account is None:
            logging.info("這台電腦還沒設定打卡帳號，略過打卡狀態查詢")
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=_clock_error("尚未設定打卡帳號", CLOCK_ERR_UNSET)))
            return
        username, password = account

        logging.info("Starting background clock status check...")

        # [GPT-5.6 P1 pass1] worker 不再自行比對 gen / 清旗標(check-then-act 跨緒非原子)。
        # 改為:worker 只【一律發布】帶自己 gen 的結果訊息;主緒消費端(_on_clock_status_message,
        # 唯一改 generation 者)比對 gen → 過時世代直接拒收、gen 相符才套用結果並清 running
        # 旗標。比對與清旗標同在主緒 = 原子,徹底消除「舊 worker 晚到覆寫新結果/誤清新旗標」。
        def run_check(gen=gen):
            if gen != self._clock_status_generation:
                logging.info("打卡狀態查詢還在排隊時換了帳號，不查了")
                return
            try:
                status_result = _get_swipe_status_from_web(username, password)
            except Exception:
                logging.exception("打卡狀態背景查詢失敗")
                status_result = _clock_error("查詢失敗", CLOCK_ERR_TRANSIENT)
            # 查完就收掉隱形 Chrome：下一次多半在幾小時後。先拿走再公布結果，使用者馬上再按時才不會撞在一起。
            spare = _take_status_driver() if gen == self._clock_status_generation else None
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=status_result, generation=gen))
            if spare is not None:
                _discard_status_driver(spare)

        self._clock_status_worker_running = True
        self._clock_status_worker_started_at = time.time()   # [2026-06-26] 給年齡保險判斷用
        clock_future = self.bg_executor.submit(run_check)

        def _handle_clock_submit_rejected(fut, gen=gen):
            try:
                rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
            except Exception:
                rejected = False
            if rejected:
                logging.warning("打卡狀態背景查詢未啟動：背景佇列已滿")
                # 帶 gen:主緒消費端會據此清旗標(gen 相符時)+套用錯誤,不在此跨緒直接清旗標
                put_ui_message(self.ui_queue, UiClockStatusMessage(
                    status_data=_clock_error("背景忙碌", CLOCK_ERR_TRANSIENT),
                    generation=gen))

        clock_future.add_done_callback(_handle_clock_submit_rejected)

    # ── [2026-07-15 跨夜] 打卡查詢失敗自動重試 ──────────────────────────────
    _CLOCK_RETRY_DELAY_MS = 3 * 60 * 1000   # 失敗後 3 分鐘重試
    _CLOCK_RETRY_MAX = 5                    # 連續失敗上限（成功歸零；之後等下個排程/跨日）

    def _maybe_retry_clock_status(self, err, kind=CLOCK_ERR_TRANSIENT) -> None:
        """打卡查詢失敗的自癒重試。排程一天只有 07:40/08:00/17:03（+跨日/啟動），
        任何一次暫時性失敗（portal 慢、閒置 alert race、Chrome renderer 死）原本會
        灰燈掛到下個排程——程式放跨夜時＝整個上午看不到打卡狀態。改為失敗後 3 分鐘
        自動重試、連續上限 5 次（配 _discard_status_driver 每輪都是全新 Chrome）。
        只由 UI queue 消費端（主緒）呼叫 → root.after 安全；重排前取消前一顆不堆疊。

        [GPT-5.6 P1] 只重試 transient(逾時/driver/網路);auth(帳密錯)與 disabled(院外模式)
        絕不重試——否則錯密碼會被每波 5 次反覆送出而【鎖帳號】。未帶 kind → 視為 transient
        (相容;所有 auth 路徑已在 _get_swipe_status_from_web 明確標記)。"""
        if kind != CLOCK_ERR_TRANSIENT:
            # [GPT-5.6 P1 pass1] auth/disabled 不只是「不再排新重試」——還要【取消先前
            # transient 失敗已排下的重試】,否則那顆 3 分鐘 callback 仍會帶已知錯的帳密重登
            # → 破壞「auth 絕不重試」保證、多送一次鎖帳號嘗試。
            logging.info("打卡狀態錯誤類型=%s（非暫時性）→ 不自動重試,並取消既有重試（%s）",
                         kind, err)
            self._cancel_clock_status_retry()
            return
        if self._clock_status_retry_count >= self._CLOCK_RETRY_MAX:
            logging.warning("打卡狀態連續失敗 %d 次，暫停自動重試（等下個排程/跨日再查）",
                            self._clock_status_retry_count)
            return
        self._clock_status_retry_count += 1
        self._cancel_clock_status_retry()
        self._clock_status_retry_after_id = self.root.after(
            self._CLOCK_RETRY_DELAY_MS, self._run_clock_status_retry)
        logging.info("打卡狀態查詢失敗（%s），3 分鐘後自動重試（第 %d/%d 次）",
                     err, self._clock_status_retry_count, self._CLOCK_RETRY_MAX)

    def _cancel_clock_status_retry(self) -> None:
        prev = self._clock_status_retry_after_id
        self._clock_status_retry_after_id = None
        if prev is not None:
            try:
                self.root.after_cancel(prev)
            except Exception:
                logging.debug("取消打卡重試排程失敗", exc_info=True)

    def _run_clock_status_retry(self) -> None:
        self._clock_status_retry_after_id = None
        if getattr(self, '_shutting_down', False):
            return
        self.update_clock_status_from_web(from_retry=True)

    def _on_clock_status_message(self, status_data, generation) -> None:
        """[GPT-5.6 P1 pass1] 打卡查詢訊息在主緒(唯一改 generation 者)的世代閘門。

        generation is None → 非 worker 結果(querying/停用/設定錯)→ 直接套用、不動旗標。
        generation 有值 → worker 結果:與目前世代不符即拒收(卡死舊 worker 晚到,不覆寫新
        一輪)；相符才清 running 旗標並套用。比對與清旗標同在主緒 = 原子,無跨緒 check-then-act
        競態(worker 只讀 generation、不寫)。"""
        if generation is not None:
            if generation != self._clock_status_generation:
                logging.info("打卡狀態舊世代(gen=%s)結果已過時,丟棄(現 gen=%s)",
                             generation, self._clock_status_generation)
                return
            # 這一輪(最新世代)的 worker 已回報 → 清單飛旗標(主緒,安全)
            self._clock_status_worker_running = False
        self._update_clock_status_ui(status_data)

    # --- [修正] 更新打卡狀態 UI (加入型別檢查) ---
    def _update_clock_status_ui(self, status_data):
        """
        status_data:
          - 'querying': 正在查詢中 (str)
          - 字典 {'上班': True/False/None, ...}: 查詢結果 (dict)
          - 字典 {'error': ...}: 發生錯誤或停用 (dict)
        """
        def set_light(tag_id, color):
            self.clock_canvas.itemconfig(tag_id, fill=color, outline=color)

        # 需要使用者處理的兩種情況直接寫在燈號旁邊，其餘照常顯示「上班／下班」
        kind = str(status_data.get("error_kind")) if isinstance(status_data, dict) else ""
        self._clock_error_kind = kind
        text_in, text_out = {CLOCK_ERR_UNSET: ("點此", "設定"),
                             CLOCK_ERR_AUTH: ("帳密", "錯誤")}.get(kind, ("上班", "下班"))
        self.clock_canvas.itemconfig(self.text_in, text=text_in)
        self.clock_canvas.itemconfig(self.text_out, text=text_out)

        # 1. 處理「查詢中」狀態 (這是字串)
        if status_data == 'querying':
            # 將燈號設為黃色，表示正在運作
            set_light(self.light_in, "yellow")
            set_light(self.light_out, "yellow")
            return

        # 2. 處理錯誤或停用 (這是字典)
        if isinstance(status_data, dict) and "error" in status_data:
            # 灰色表示停用或錯誤
            set_light(self.light_in, "gray")
            set_light(self.light_out, "gray")
            # [2026-07-15 跨夜／GPT-5.6 P1] 只有 transient 才 3 分鐘後自動重試;
            # auth(帳密錯,防鎖帳號)與 disabled(院外模式)不重試。未帶 kind 視為 transient。
            self._maybe_retry_clock_status(
                status_data["error"],
                status_data.get("error_kind", CLOCK_ERR_TRANSIENT))
            return

        # [關鍵修正] 確保 status_data 是字典才繼續，避免 AttributeError
        if not isinstance(status_data, dict):
            logging.error(f"Invalid status_data type received: {type(status_data)}")
            return

        # [2026-07-15 跨夜] 查詢成功 → 歸零連續失敗計數、取消 pending 重試
        self._clock_status_retry_count = 0
        self._cancel_clock_status_retry()

        # 3. 處理正常結果
        # 上班燈
        in_status = status_data.get('上班')
        if in_status is True: color_in = "#00C853"   # 綠燈 (正常)
        elif in_status is False: color_in = "#D50000" # 紅燈 (異常)
        else: color_in = "gray"                       # 灰燈 (未打卡)
        set_light(self.light_in, color_in)

        # 下班燈
        out_status = status_data.get('下班')
        if out_status is True: color_out = "#00C853"
        elif out_status is False: color_out = "#D50000"
        else: color_out = "gray"
        set_light(self.light_out, color_out)

    # ── 帳號設定（點燈號開啟）──────────────────────────────────────────────
    def _apply_clock_account(self, username: str, password: str) -> str:
        """存檔並立刻用新帳密查一次；回傳要顯示的錯誤訊息，成功回空字串。"""
        username = username.strip()
        if not username or not password:
            return "帳號和密碼都要填。"
        try:
            save_clock_account(username, password)
        except Exception:
            logging.exception("打卡帳號存檔失敗")
            return "存檔失敗，請再試一次。"
        self._cancel_clock_status_retry()
        if self._clock_status_worker_running:
            # 進行中的查詢用的是舊帳密：切斷它，晚到的結果會因編號不符被丟掉
            _discard_status_driver()
            self._clock_status_worker_running = False
        self.update_clock_status_from_web()
        return ""

    def open_clock_account_dialog(self, _event=None) -> tk.Toplevel:
        """點燈號：先問要不要重新設定帳號密碼；還沒設定過、或網站說密碼不對時，直接輸入。"""
        existing = getattr(self, "_clock_account_dialog", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return existing
        dlg = self._clock_account_dialog = tk.Toplevel(self.root, background=theme.SURFACE)
        dlg.withdraw()
        dlg.title("上下班查詢")
        dlg.transient(self.root)
        dlg.resizable(False, False)
        try:
            account = load_clock_account()
        except Exception:
            logging.warning("讀取打卡帳號失敗", exc_info=True)
            account = None
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        if account and getattr(self, "_clock_error_kind", "") != CLOCK_ERR_AUTH:
            self._ask_about_clock_account(dlg, account[0])
        else:
            self._edit_clock_account(dlg, account[0] if account else "")
        self._place_by_the_lights(dlg)
        dlg.deiconify()
        return dlg

    def _place_by_the_lights(self, dlg: tk.Toplevel) -> None:
        """放在燈號旁邊，整個留在螢幕內。"""
        dlg.update_idletasks()
        lights = self.clock_canvas
        if not hasattr(lights, "winfo_rootx"):
            return
        x, y = lights.winfo_rootx() + lights.winfo_width() + 12, lights.winfo_rooty() + lights.winfo_height() - dlg.winfo_reqheight()
        dlg.geometry(f"+{x}+{max(self.root.winfo_rooty(), y)}")

    @staticmethod
    def _clock_page(dlg: tk.Toplevel, title: str, note: str) -> tuple[ttk.Frame, ttk.Frame]:
        """換掉視窗內容；回傳中間放欄位的地方和下面放按鈕的地方。"""
        for old in dlg.winfo_children():
            old.destroy()
        page = ttk.Frame(dlg, padding=(22, 18))
        page.pack(fill="both", expand=True)
        ttk.Label(page, text=title, style="Heading.TLabel", padding=0).pack(anchor="w")
        ttk.Label(page, text=note, style="Note.TLabel", padding=0, justify="left").pack(anchor="w", pady=(6, 0))
        fields, buttons = ttk.Frame(page), ttk.Frame(page)
        fields.pack(fill="x")
        buttons.pack(anchor="e", pady=(18, 0))
        return fields, buttons

    def _ask_about_clock_account(self, dlg: tk.Toplevel, username: str) -> None:
        _fields, buttons = self._clock_page(dlg, "要重新設定登入帳號和密碼嗎？", f"目前用「{username}」查詢今天的上下班打卡紀錄。")

        def again() -> None:
            dlg.destroy()
            self.update_clock_status_from_web()

        change = ttk.Button(buttons, text="重新設定", style="Primary.TButton", command=lambda: self._edit_clock_account(dlg, username))
        for button in (change, ttk.Button(buttons, text="只重新查詢", command=again), ttk.Button(buttons, text="取消", command=dlg.destroy)):
            button.pack(side="left", padx=(0 if button is change else 8, 0))
            button.bind("<Return>", lambda _e, button=button: button.invoke())
        change.focus_set()

    def _edit_clock_account(self, dlg: tk.Toplevel, username: str) -> None:
        wrong = getattr(self, "_clock_error_kind", "") == CLOCK_ERR_AUTH
        fields, buttons = self._clock_page(
            dlg, "登入帳號和密碼", ("打卡網站說帳號或密碼不對，請重新輸入。\n" if wrong else "") + "只用來查詢打卡紀錄，不會幫您打卡。只存在這台電腦。")
        user_var, password_var, message = tk.StringVar(dlg, value=username), tk.StringVar(dlg), tk.StringVar(dlg)
        fields.columnconfigure(1, weight=1)
        entries = []
        for row, (label, var, show) in enumerate((("帳號", user_var, ""), ("密碼", password_var, "●"))):
            ttk.Label(fields, text=label, padding=0).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=(12 if row == 0 else 8, 0))
            entry = ttk.Entry(fields, textvariable=var, show=show, width=26)
            entry.grid(row=row, column=1, sticky="ew", pady=(12 if row == 0 else 8, 0))
            entries.append(entry)
        ttk.Label(fields, textvariable=message, foreground=theme.STOPPED.ink, padding=0).grid(row=2, column=1, sticky="w", pady=(6, 0))

        def save(_event=None):
            error = self._apply_clock_account(user_var.get(), password_var.get())
            if error:
                message.set(error)
            else:
                dlg.destroy()

        ttk.Button(buttons, text="儲存並查詢", style="Primary.TButton", command=save).pack(side="left")
        ttk.Button(buttons, text="取消", command=dlg.destroy).pack(side="left", padx=(8, 0))
        dlg.bind("<Return>", save)
        entries[1 if username else 0].focus_set()
