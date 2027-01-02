# -*- coding: utf-8 -*-
"""路徑與重啟工具。同時支援 .pyw（Python 直跑）與 .exe（PyInstaller 打包）兩種模式。

- get_app_dir()：使用者看得到的程式目錄（settings/、assets/、log 的父層）。
  sys.argv[0] 落在含有 cmuh_common 的目錄內（`pythonw src/main.py`）時自動往上一層，
  settings/ 才不會分裂成兩份。
- restart_self()：雙軌重啟邏輯。
"""
import os
import sys
from typing import Optional


#: [批次L L1] 由六支 `.pyw` 啟動器釘住的固定值（見 `get_app_dir` / `restart_self`）
#:   啟動器是固定路徑、切版本救不回來的檔;它們知道真正的 app 根目錄與自己的路徑。
APP_DIR_ENV = "CMUH_APP_DIR"
LAUNCHER_ENV = "CMUH_LAUNCHER"


def pinned_app_dir() -> str:
    """啟動器釘住的固定 app 根目錄;沒釘住／釘到不存在的目錄 → 回空字串。

    單一讀取點 `get_app_dir()`、watchdog 兩支都走這裡 —— 驗證邏輯只寫一次,
    不會有「某一處忘了驗存在」那種漂移。
    """
    import os as _os
    v = _os.environ.get(APP_DIR_ENV, "").strip()
    if not v:
        return ""
    v = _os.path.abspath(v)
    return v if _os.path.isdir(v) else ""


def is_frozen() -> bool:
    """是否在 PyInstaller 打包後的 .exe 模式下執行。"""
    return getattr(sys, 'frozen', False)


def _looks_like_src_dir(d: str) -> bool:
    """判斷目錄 d 是否為 src/（即包含 cmuh_common/ 子套件的目錄）。"""
    try:
        return os.path.isdir(os.path.join(d, 'cmuh_common')) and \
               os.path.isfile(os.path.join(d, 'cmuh_common', 'version.py'))
    except OSError:
        return False


def get_app_dir() -> str:
    """回傳程式所在目錄（settings/、assets/、log 的父層）。

    - .exe 模式：sys.executable 所在目錄
    - .pyw 模式：
        * 若 sys.argv[0] 在 src/ 內（直接跑 src/main.py 等）→ 回 src/ 的父層
        * 否則（雙擊 root launcher）→ 回 launcher 所在目錄
    """
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))

    # 固定的 app 根目錄由【啟動器】釘住：`runpy.run_path` 會把 `sys.argv[0]` 換成 `<app>/versions/<V>/src/main.py`，
    # 照「src 的父層」推出來，settings、log、assets 會跑到版本目錄底下，切一次版就等於所有設定都不見了。
    # 六支 `.pyw` 是固定路徑，由它們釘進環境變數，子行程繼承得到。
    # 只信真的存在的目錄，讀不到就往下走既有的推導。
    pinned = pinned_app_dir()
    if pinned:
        return pinned
    main_script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else __file__
    script_dir = os.path.dirname(main_script)

    # 智能偵測：若 script_dir 看起來是 src/，回上一層 repo root
    if _looks_like_src_dir(script_dir):
        parent = os.path.dirname(script_dir)
        if parent and parent != script_dir:
            return parent
    return script_dir


def get_settings_dir() -> str:
    """設定/快取目錄（自動建立）。對應原主程式 SETTINGS_DIR。"""
    d = os.path.join(get_app_dir(), 'settings')
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return d


def get_conf_path(filename: str) -> str:
    """回傳設定檔完整路徑。"""
    return os.path.join(get_settings_dir(), filename)


def get_assets_dir() -> str:
    """靜態資源目錄。.exe 模式優先回 _MEIPASS/assets，否則回 app_dir/assets。"""
    if is_frozen() and hasattr(sys, '_MEIPASS'):
        bundled = os.path.join(sys._MEIPASS, 'assets')  # type: ignore[attr-defined]
        if os.path.isdir(bundled):
            return bundled
    return os.path.join(get_app_dir(), 'assets')




LOG_DIRNAME = "logs"


def get_logs_dir(app_dir: Optional[str] = None) -> str:
    """log 集中放的資料夾 <app>/logs(主資料夾只留要點的程式);建不起來就退回 <app>。"""
    base = app_dir or get_app_dir()
    d = os.path.join(base, LOG_DIRNAME)
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        return base
    return d


def get_log_path(filename: str = 'app.log') -> str:
    """log 檔路徑:<app>/logs/<檔名>。"""
    return os.path.join(get_logs_dir(), filename)


# spawn 後確認新行程沒有「起來就馬上死」的輪詢窗 = POLLS × INTERVAL ≈ 0.6 秒。
# 提成常數是因為呼叫端(main._restart_app)把【釋放 mutex】延後到 on_confirmed:
# 新行程的 ensure_single_instance 對 ALREADY_EXISTS 只重試 retry_sec(預設 1.5 秒),
# 本輪詢窗必須明顯小於它,新行程才一定還在重試窗內就等到 mutex。有測試釘住這個關係。
_SPAWN_ALIVE_POLLS = 6
_SPAWN_ALIVE_INTERVAL_SEC = 0.1


# restart_self 的回傳值(成功時本行程直接退出,故只有失敗路徑會回傳)。
# 呼叫端據此決定要不要對使用者示警 —— 「照設計自行結束」不該被說成「無法啟動」。
SPAWN_FAILED = "spawn_failed"                    # Popen 本身失敗
SPAWN_CHILD_CRASHED = "child_crashed"            # 子行程早夭且非正常結束
SPAWN_CHILD_EXITED_ORDERLY = "child_exited_orderly"   # exit=0 且無 stderr
_NO_STDERR_MARKERS = ("(子行程沒有留下任何 stderr)", "(未能建立 stderr 暫存檔)",
                      "(讀不到 stderr 暫存檔)", "")
# 崩潰的痕跡。不可用「stderr 是空的」當判準:autoclock 的 _setup_clock_logging()
# 會把 StreamHandler 接到 stderr,而「=== autoclock vX 啟動 ===」在設定閘門【之前】
# 就寫出去了 —— 於是 tail 永遠不是空的,orderly 永遠不成立,整個判定形同虛設。
# (這正是本判定第一版的錯誤;外審抓到。)改為看有沒有 Python 例外的痕跡。
_CRASH_MARKERS = ("Traceback (most recent call last)", "SyntaxError",
                  "ImportError", "ModuleNotFoundError", "Fatal Python error")


# restart 兩階段 READY 交握
# 子行程要拿到 mutex 才算就緒，mutex 卻在父行程手上；只看「還活著」就放手的話，子行程之後死在初始化，
# 就沒有任何可用的 instance。
# PRE-READY（import/設定都過、即將搶 mutex）→ 父行程拔熱鍵、放 mutex；
# READY（拿到 mutex + 核心初始化完成）→ 父行程做慢的拆解並退出；
# 兩者之間死掉 → 父行程重取 mutex、重掛熱鍵。
# 降版也要能重啟：舊版永遠不寫交握檔，所以 PRE-READY 的觸發是 min(檔案出現, 0.6s 還活著)，
# 從未看到檔案且活著就用短寬限。
# 傳輸：env CMUH_RESTART_HANDSHAKE=<tmp 檔>，子行程原子寫入階段字串，父行程每 0.1s 讀；冷啟動沒有 env → no-op。
RESTART_HANDSHAKE_ENV = "CMUH_RESTART_HANDSHAKE"
# [外審 r10-4 P3-high] READY 的傳輸要與「就緒的權威」分開。舊版 READY 只走檔案,於是
# 「子行程健康但檔案寫不進去(ACL/防毒/暫時 I/O)」與「子行程拿了單例之後卡死」在父行程眼中
# 長得一模一樣(都是 OWNER_OTHER + 沒有 READY)—— protocol information insufficiency。
# 改用 Windows 具名事件當主通道:核心物件,不碰檔案系統,沒有 rename/ACL/防毒掃描那些
# 失敗模式;檔案保留為備援(兩條同時失效才會誤判)。有了可靠通道,「持有單例卻始終不 READY」
# 才真的是卡死的證據,父行程才有立場收回單例 —— 見 `wait_for_handover` 的 wedge 處置。
RESTART_READY_EVENT_ENV = "CMUH_RESTART_READY_EVENT"
_EVENT_MODIFY_STATE = 0x0002
_WAIT_OBJECT_0 = 0
_WAIT_TIMEOUT = 0x102
_READY_EVENT_NAME: list = [None]     # 子行程端 latch(與交握檔同樣不外洩給孫行程)
#: [外審 r11] 子行程端在宣告 ev 能力之前就開好的 event handle。
#: None=還沒試過;0=試過但開不起來(於是不宣告);int=已持有,READY 時直接 SetEvent。
_READY_EVENT_HANDLE: list = [None]
#: [外審 r11] 父行程的事件探針要三態。舊版把「沒設」與「證不出來」(WAIT_FAILED、
#: 例外、handle 無效)壓成同一個 False,而那個 False 會被當成「子行程卡死」的正面證據
#: 去終止一個 process —— 這跟本 repo 對資料早就成立的 UNKNOWN 原則自相矛盾。
READY_EVENT_SET = "ready_event_set"
READY_EVENT_NOT_SET = "ready_event_not_set"
READY_EVENT_UNKNOWN = "ready_event_unknown"
HANDSHAKE_WAITING_MUTEX = "waiting_mutex"
HANDSHAKE_READY = "ready"
# 啟動前的長時間修復要先講一聲：依賴檢查（`ensure_dependencies`）在 import 期間跑 pip，可能好幾分鐘，
# 遠早於 PRE-READY；照「沉默就終止」的規則，正在裝依賴的健康子行程會被殺掉，診間也沒有熱鍵。
# 父行程收到這個階段就完全不動（不放 mutex、不拔熱鍵），窗口放大到涵蓋 installer 的預算，超時才終止。
HANDSHAKE_BOOTSTRAPPING = "bootstrapping"
HANDSHAKE_REPAIR_ONLY = "repair_only"
SPAWN_CHILD_REPAIRING = "child_repairing"
#: [外審 r11 P1(第二回)] 這是新增的協定階段,而已經部署在診間的父行程不認得它:
#: 對它們來說交握檔的內容無效 → 0.6 秒照樣放 mutex/拔熱鍵、窗口一到就終止子行程。
#: 所以不可以「新版子行程一律送」—— 要由父行程自己宣告懂不懂(env),子行程據此決定。
#: 舊父行程不會設這個變數 → 新子行程不送 → 行為與升級前完全一致,升級這一版零風險;
#: 等所有機器的父行程都是新版之後,這條路徑自動生效,不必有人記得「下一版打開開關」。
#: (同一個原則在 r10-5 用過,只是方向相反:那次是子行程宣告 `ev`。)
RESTART_PARENT_CAPS_ENV = "CMUH_RESTART_PARENT_CAPS"
PARENT_CAP_BOOTSTRAPPING = "boot"
PARENT_CAP_REPAIR_ONLY = "repair-only"
_PARENT_CAPS: list = [None]       # 子行程端 latch(同樣不外洩給孫行程)
#: 停滯多久才判定修復卡住(不是總時間):installer 是逐套件跑的,單一套件就可能吃掉
#: 240+3+240=483 秒,要裝好幾個時任何固定的總預算都會誤殺一個正在進行的修復。改成看
#: 「有沒有進展」——子行程每處理一個套件就重送一次交握訊號,父行程看檔案 mtime 有沒有動。
#: 總時間不設限是安全的:installer 的套件清單有限,跑完(或失敗)就會結束行程,
#: 那時父行程從 `proc.poll()` 就看得到。
HANDSHAKE_BOOTSTRAP_STALL_SEC = 600.0
HANDSHAKE_LEGACY_GRACE_SEC = 3.0      # 從未看到交握檔 → 視為舊版子行程的寬限
HANDSHAKE_READY_TIMEOUT_SEC = 30.0    # 第一個決策點:到這裡還沒 READY 就去問所有權
HANDSHAKE_TERMINATE_WAIT_SEC = 5.0    # terminate → kill 之間的有界等待
HANDSHAKE_MUTEX_RETRY_SEC = 10.0      # 交握存在時子行程搶 mutex 的重試窗(父行程是反應式放 mutex)
HANDOVER_CONFIRMED = "handover_confirmed"
SPAWN_CHILD_DIED_AFTER_HANDOVER = "child_died_after_handover"   # 放了 mutex 之後才死;已復原
SPAWN_RECOVERY_FAILED = "recovery_failed"    # 交棒後早夭且復原失敗(拿不回 mutex);呼叫端已安全退場
SPAWN_CHILD_NEVER_READY = "child_never_ready"   # 子行程活著卻沒接手(單例仍是我的);已復原

# 退出的判準是「所有權已經轉移」，不是「子行程還活著」；沒有 READY 也不能就認定失敗（舊版不懂交握、訊號寫失敗）。
# 問單例 mutex 就知道：
# OWNER_OTHER  → 有別人持有 → 確認交棒、安靜退出；
# OWNER_SELF   → 我又拿回來了 → 子行程沒接手 → 復原、繼續服務；
# OWNER_UNKNOWN→ mutex API 壞了 → 安全退場。
# 「持有單例卻不 READY」能不能推論成卡死，看通道可不可靠：只有檔案通道時不可以（可能是寫不進去）；
# 具名事件在場時可以（核心物件，沒有檔案系統的失敗模式），這時父行程收回單例，
# 否則使用者手動重開都會被「已在執行中」擋掉。
OWNER_SELF = "owner_self"
OWNER_OTHER = "owner_other"
OWNER_UNKNOWN = "owner_unknown"

# [外審 r1 P1-1] 交握路徑只屬於直接子行程:latch 進模組變數後立刻從 os.environ 拿掉,
# 免得子行程再起的孫行程(例如主程式的 inner watchdog 拉起打卡)繼承同一個路徑、冒充 READY。
# 訊號也綁 PID(`<state> <pid>`),父行程只認直接子行程的 PID —— 兩層防護,前者減少洩漏,
# 後者是硬保證。
_HANDSHAKE_PATH: list = [None]      # [path or ""]:None = 還沒 latch


def _latch_handshake_path() -> str:
    import os as _os
    if _HANDSHAKE_PATH[0] is None:
        _HANDSHAKE_PATH[0] = _os.environ.pop(RESTART_HANDSHAKE_ENV, "").strip()
    return _HANDSHAKE_PATH[0]


def _latch_ready_event_name() -> str:
    """子行程端:latch READY 事件名並從環境移除(理由同交握檔 —— 孫行程不可以繼承)。"""
    import os as _os
    if _READY_EVENT_NAME[0] is None:
        _READY_EVENT_NAME[0] = _os.environ.pop(RESTART_READY_EVENT_ENV, "").strip()
    return _READY_EVENT_NAME[0]


def create_ready_event(name: str):
    """父行程端:建立 manual-reset 具名事件。回 handle(int);建不出來回 None
    (非 Windows / API 失敗)—— 呼叫端據此知道這次沒有可靠通道。"""
    if os.name != "nt":
        return None
    try:
        import ctypes as _ct
        from ctypes import wintypes as _wt
        k32 = _ct.WinDLL("kernel32", use_last_error=True)
        k32.CreateEventW.argtypes = [_wt.LPVOID, _wt.BOOL, _wt.BOOL, _wt.LPCWSTR]
        k32.CreateEventW.restype = _wt.HANDLE
        h = k32.CreateEventW(None, True, False, name)     # manual-reset, 初始未設定
        return int(h) if h else None
    except Exception:
        import logging as _logging
        _logging.debug("[restart_handshake] 建立 READY 事件失敗", exc_info=True)
        return None


def open_ready_event():
    """子行程端:在宣告能力之前就把 READY 事件開起來,並把 handle 留到行程結束。
    回 handle(int)或 None;只嘗試一次(結果 latch 住)。

    [外審 r11] 這是「宣告 ev」的證明。舊版只看環境變數裡有沒有事件名就宣告
    capable,而真正的 OpenEventW 要等 READY 那一刻才第一次做 —— 於是「拿到名字但
    其實開不起來」的子行程會宣告 capable,健康卻在 READY 時兩條通道都失敗,被父行程
    當成卡死而終止。先開先證明,capability 才有意義。
    """
    if _READY_EVENT_HANDLE[0] is None:
        _READY_EVENT_HANDLE[0] = 0            # 先記「已嘗試」,失敗就停在 0
        name = _latch_ready_event_name()
        if name and os.name == "nt":
            try:
                import ctypes as _ct
                from ctypes import wintypes as _wt
                k32 = _ct.WinDLL("kernel32", use_last_error=True)
                k32.OpenEventW.argtypes = [_wt.DWORD, _wt.BOOL, _wt.LPCWSTR]
                k32.OpenEventW.restype = _wt.HANDLE
                h = k32.OpenEventW(_EVENT_MODIFY_STATE, False, name)
                _READY_EVENT_HANDLE[0] = int(h) if h else 0
            except Exception:
                import logging as _logging
                _logging.debug("[restart_handshake] 開啟 READY 事件失敗", exc_info=True)
    return _READY_EVENT_HANDLE[0] or None


def signal_ready_event() -> bool:
    """子行程端:把 READY 事件設起來(用 PRE-READY 時就開好、留住的 handle)。
    沒開成 → False(呼叫端退回檔案通道,而且這種子行程一開始就沒宣告 ev)。"""
    h = open_ready_event()
    if not h:
        return False
    try:
        import ctypes as _ct
        from ctypes import wintypes as _wt
        k32 = _ct.WinDLL("kernel32", use_last_error=True)
        return bool(k32.SetEvent(_wt.HANDLE(h)))
    except Exception:
        import logging as _logging
        _logging.debug("[restart_handshake] 設定 READY 事件失敗", exc_info=True)
        return False


def ready_event_state(handle) -> str:
    """父行程端三態探針:READY_EVENT_SET / NOT_SET / UNKNOWN(不阻塞)。

    只有 NOT_SET 才是「子行程真的還沒就緒」的證據;WAIT_FAILED、例外、handle 無效
    一律 UNKNOWN —— 證不出來的事不可以拿去當終止一個 process 的理由。
    """
    if not handle or os.name != "nt":
        return READY_EVENT_UNKNOWN
    try:
        import ctypes as _ct
        from ctypes import wintypes as _wt
        k32 = _ct.WinDLL("kernel32", use_last_error=True)
        k32.WaitForSingleObject.argtypes = [_wt.HANDLE, _wt.DWORD]
        k32.WaitForSingleObject.restype = _wt.DWORD
        rc = k32.WaitForSingleObject(_wt.HANDLE(handle), 0)
    except Exception:
        import logging as _logging
        _logging.debug("[restart_handshake] 查詢 READY 事件失敗", exc_info=True)
        return READY_EVENT_UNKNOWN
    return classify_wait_result(rc)


def classify_wait_result(rc) -> str:
    """`WaitForSingleObject` 的回傳碼 → 三態(純函式,好測)。
    只有 WAIT_TIMEOUT 才是「確定還沒設」;WAIT_FAILED(0xFFFFFFFF)、WAIT_ABANDONED
    與任何不認得的碼都是 UNKNOWN —— 把它們算成 NOT_SET 等於拿 API 失敗當卡死的證據。"""
    if rc == _WAIT_OBJECT_0:
        return READY_EVENT_SET
    if rc == _WAIT_TIMEOUT:
        return READY_EVENT_NOT_SET
    return READY_EVENT_UNKNOWN


def close_handle(handle) -> None:
    if not handle or os.name != "nt":
        return
    try:
        import ctypes as _ct
        from ctypes import wintypes as _wt
        _ct.WinDLL("kernel32", use_last_error=True).CloseHandle(_wt.HANDLE(handle))
    except Exception:
        pass


def parent_understands_bootstrapping() -> bool:
    """父行程有沒有宣告它認得 `bootstrapping` 階段(latch 後從環境移除)。

    沒宣告 = 已經部署在診間的舊版父行程 —— 對它送這個階段只會被當成無效內容,
    毫無好處(它照樣 0.6 秒放 mutex、窗口一到就終止),所以子行程要安靜地不送。
    """
    import os as _os
    if _PARENT_CAPS[0] is None:
        _PARENT_CAPS[0] = _os.environ.pop(RESTART_PARENT_CAPS_ENV, "").strip()
    return PARENT_CAP_BOOTSTRAPPING in _PARENT_CAPS[0].split()


def restart_handshake_active() -> bool:
    """本行程是不是由 `restart_self` 帶交握起來的子行程(啟動時 env 有交握檔路徑)。"""
    return bool(_latch_handshake_path())


def parent_supports_repair_only() -> bool:
    """A slow bootstrap child may repair, then exit without acquiring the app mutex."""
    parent_understands_bootstrapping()  # latch and remove capabilities from env
    return PARENT_CAP_REPAIR_ONLY in _PARENT_CAPS[0].split()


def mutex_retry_sec() -> float:
    """子行程搶單例 mutex 的重試窗:交握存在時放大(父行程看到 PRE-READY 才放 mutex,
    不再靠常數對齊);冷啟動維持 1.5s(雙開情境最多多等 1.5s 才提示)。"""
    return HANDSHAKE_MUTEX_RETRY_SEC if restart_handshake_active() else 1.5


#: [外審 r10-2 第二回] 訊號寫入的重試次數/間隔。這條訊息漏掉的代價很高:READY 沒送到,
#: 父行程分不出「卡死」與「只是訊號寫失敗」,90 秒後會終止一個其實健康的接手者。防毒掃到
#: 暫存檔、短暫的 sharing violation 都是暫時性的 —— 重試幾次幾乎都能成功
#: (同一條路徑上的 WAITING_MUTEX 幾秒前才剛寫成功過)。
HANDSHAKE_SIGNAL_RETRIES = 3
HANDSHAKE_SIGNAL_RETRY_SEC = 0.3


def restart_handshake_signal(state: str) -> bool:
    """子行程向父行程回報階段(HANDSHAKE_WAITING_MUTEX / HANDSHAKE_READY)。
    沒有交握(冷啟動)→ no-op 回 False。原子寫入(tmp + replace),父行程不會讀到半截。
    內容是 `<state> <pid>`:父行程只認直接子行程的 PID(孫行程冒充不了)。
    暫時性寫入失敗會重試;全部失敗回 False 並記 WARNING —— 呼叫端要據此讓失敗看得見。"""
    import logging as _logging
    import os as _os
    import time as _time
    path = _latch_handshake_path()
    if not path:
        return False
    # [外審 r10-4] READY 先走具名事件(核心物件,不碰檔案系統);檔案照樣寫,兩條都試,
    # 任一條成功就算送到 —— 「健康但訊號遺失」要兩條同時失效才會發生。
    event_ok = signal_ready_event() if state == HANDSHAKE_READY else False
    last_err = None
    for attempt in range(HANDSHAKE_SIGNAL_RETRIES):
        try:
            tmp = f"{path}.{_os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(f"{state} {_os.getpid()}{_caps_suffix()}")
            _os.replace(tmp, path)
            return True
        except OSError as e:
            last_err = e
            if attempt + 1 < HANDSHAKE_SIGNAL_RETRIES:
                _time.sleep(HANDSHAKE_SIGNAL_RETRY_SEC)
    if event_ok:
        _logging.warning("[restart_handshake] %s 的檔案通道連 %d 次寫失敗(%s),"
                         "但★具名事件已送達★ → 父行程仍收得到",
                         state, HANDSHAKE_SIGNAL_RETRIES, last_err)
        return True
    _logging.warning("[restart_handshake] 寫入 %s 連 %d 次失敗(%s):父行程收不到這個階段",
                     state, HANDSHAKE_SIGNAL_RETRIES, last_err)
    return False


def read_handshake(path: str, expect_pid=None):
    """父行程讀交握檔;不存在/讀不到/內容不認得/PID 不是直接子行程 → None。"""
    state, _present, _caps = read_handshake_ex(path, expect_pid)
    return state


#: [外審 r10-5] 子行程在交握 payload 裡正面宣告自己會設 READY 具名事件。
#: 父行程建得出事件證明不了子行程會設它——中間版本(懂檔案交握、不懂事件,例如
#: v2026.09.04.3)降版回來時,父行程若把「事件沒被設」當成卡死,就會終止一個健康的子行程,
#: 而且正好在「READY 檔寫失敗」那條路上重現原本的訊號遺失問題。能力必須由子行程自己說。
HANDSHAKE_CAP_EVENT = "ev"


def _caps_suffix() -> str:
    """本行程能提供的交握能力(附在 payload 後面;舊版讀不到也不會壞:多餘欄位會被忽略)。"""
    return f" {HANDSHAKE_CAP_EVENT}" if open_ready_event() else ""


def read_handshake_ex(path: str, expect_pid=None):
    """回 (state, file_present, caps)。`caps` 是子行程宣告的能力集合(舊 payload → 空集合)。

    [外審 r10] 「檔案存在但內容無效」不等於「沒有交握」:錯 PID(孫行程冒充)或壞掉的
    內容,舊版會讓 `saw_file` 維持 False → 靜默降級成「大概是舊版子行程」的短寬限。
    交握檔存在本身就代表這條機制在場,所以另外回報 file_present,由呼叫端據實處理
    (記 WARNING、改用較長的窗口),不可以當成舊版。
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            s = f.read().strip()
    except OSError:
        return None, False, frozenset()
    parts = s.split()
    if not parts or parts[0] not in (HANDSHAKE_WAITING_MUTEX, HANDSHAKE_READY,
                                    HANDSHAKE_BOOTSTRAPPING, HANDSHAKE_REPAIR_ONLY):
        return None, True, frozenset()
    if expect_pid is not None:
        if len(parts) < 2 or not parts[1].isdigit() or int(parts[1]) != int(expect_pid):
            return None, True, frozenset()
    return parts[0], True, frozenset(parts[2:])


def wait_for_handover(proc, handshake_path: str, *, on_preready=None, on_confirmed=None,
                      on_recover=None, stderr_tail=lambda: "", now=None, sleep=None,
                      ready_event=None, ready_event_probe=None,
                      poll_interval: float = _SPAWN_ALIVE_INTERVAL_SEC) -> str:
    """父行程的交棒判定（純函式，可測）。回：
    HANDOVER_CONFIRMED              → 所有權已轉移，呼叫端退出本行程
    SPAWN_CHILD_CRASHED / SPAWN_CHILD_EXITED_ORDERLY → 早夭（PRE-READY 之前），本行程原封不動
    SPAWN_CHILD_DIED_AFTER_HANDOVER → 交棒後才死，單例已拿回來，本行程繼續
    SPAWN_CHILD_NEVER_READY         → 子行程活著卻沒接手（單例仍是我的），本行程繼續、本次不重啟
    SPAWN_RECOVERY_FAILED           → 查不出誰持有單例 → 呼叫端安全退場
    `on_recover` 是所有權探針：回 OWNER_SELF / OWNER_OTHER / OWNER_UNKNOWN
    （相容舊的 bool：True→OWNER_SELF、False→OWNER_UNKNOWN）。
    只傳 on_confirmed（舊呼叫端）→ 在 PRE-READY 時刻呼叫一次並立即確認，之後不再呼叫。
    """
    import logging as _logging
    import time as _time
    now = now or _time.monotonic
    sleep = sleep or _time.sleep
    legacy_caller = on_preready is None
    t0 = now()
    alive_grace = _SPAWN_ALIVE_POLLS * _SPAWN_ALIVE_INTERVAL_SEC      # 0.6s(今天的存活確認)
    preready_done = False
    saw_file = False          # 交握檔存在過(內容有效與否都算)
    bootstrapping = False     # 子行程說它正在做啟動前的長時間修復(裝依賴)
    boot_mtime = None         # 交握檔上次的 mtime;有變 = 修復還在往前走
    boot_progress_at = None   # 上次看到進展的時刻(停滯判定的基準)
    preready_at = None        # PRE-READY 發生的時刻(READY 窗口從這裡起算,不是從 spawn)
    warned_invalid = False
    warned_event_unknown = False
    expect_pid = getattr(proc, "pid", None)          # 只認直接子行程的 PID
    # [外審 r10-4] 有沒有可靠的 READY 通道決定「沒有 READY」能不能當成證據:
    # 具名事件在 → 缺席就是卡死的證據,父行程有立場收回單例;事件建不出來(非 Windows /
    # API 失敗)→ 退回舊行為(缺席不算證據,OWNER_OTHER 一律當交棒成立)。
    _event_probe = ready_event_probe or ready_event_state
    child_declared_event = False     # 由子行程自己宣告,不是父行程推測

    def _event_state() -> str:
        """READY 事件的三態。沒有事件(非 Windows / 建不出來)也是 UNKNOWN ——
        「證不出來」永遠不可以被當成「子行程沒就緒」的證據。"""
        nonlocal warned_event_unknown
        if ready_event is None:
            return READY_EVENT_UNKNOWN
        state = _event_probe(ready_event)
        if state == READY_EVENT_UNKNOWN and not warned_event_unknown:
            warned_event_unknown = True
            _logging.warning(
                "[restart_self] READY 事件探針無法判定(handle=%s); "
                "本輪不會把缺少 READY 當成終止子行程的證據",
                ready_event,
            )
        return state

    def _handshake_mtime():
        """交握檔的 mtime;讀不到 → None。只用來比對「有沒有變」,不拿來算年齡,
        所以時鐘被調不影響(那個教訓在 R9-§6 記過)。"""
        try:
            return os.path.getmtime(handshake_path)
        except OSError:
            return None

    def _terminate_child(why: str) -> None:
        """[外審 r10-2] 終止直接子行程:走到這裡它已經不可能是合法接手者了。
        留著它會變成 detached orphan,而且它稍後撞到單例閘門還會跳一個要人工關掉的
        對話框(主程式/排班),重啟又重排 → 對話框與孤兒行程一起累積。
        terminate → 有界等待 → 還在就 kill。"""
        _logging.warning("[restart_self] 終止未能接手的新行程 pid=%s(%s)",
                         getattr(proc, "pid", "?"), why)
        for step in ("terminate", "kill"):
            try:
                getattr(proc, step)()
            except Exception:
                _logging.debug("[restart_self] %s 子行程失敗", step, exc_info=True)
            try:
                proc.wait(timeout=HANDSHAKE_TERMINATE_WAIT_SEC)
                return
            except Exception:
                continue
        _logging.error("[restart_self] 子行程 pid=%s 終止不掉", getattr(proc, "pid", "?"))

    def _probe_owner(why: str):
        """問「此刻誰持有單例」。回 OWNER_*;沒有 probe 可用時回 OWNER_UNKNOWN。"""
        if on_recover is None:
            return OWNER_UNKNOWN
        try:
            verdict = on_recover()
        except Exception:
            _logging.exception("[restart_self] 查詢單例所有權失敗(%s)", why)
            return OWNER_UNKNOWN
        if verdict in (OWNER_SELF, OWNER_OTHER, OWNER_UNKNOWN):
            return verdict
        # 舊契約(bool):True=拿回來了、False=拿不回但分不出是誰
        return OWNER_SELF if verdict else OWNER_UNKNOWN

    while True:
        sleep(poll_interval)
        rc = proc.poll()
        state, present, caps = read_handshake_ex(handshake_path, expect_pid)
        if state != HANDSHAKE_READY and _event_state() == READY_EVENT_SET:
            state = HANDSHAKE_READY          # 具名事件是 READY 的主通道(不碰檔案系統)
        if state is not None:
            if HANDSHAKE_CAP_EVENT in caps:
                child_declared_event = True    # 它明說了「我會設 READY 事件」
        if present:
            saw_file = True                # 檔案在就算:無效內容不可以被當成「舊版子行程」
            if state is None and not warned_invalid:
                warned_invalid = True
                _logging.warning(
                    "[restart_self] 交握檔存在但內容無效(壞掉,或不是直接子行程 pid=%s 寫的)"
                    " → ★不當成舊版子行程★,改用完整的 READY 窗口並以單例所有權判定",
                    expect_pid)
        elapsed = now() - t0
        if rc is not None:
            if not preready_done:
                return classify_child_exit(rc, stderr_tail())
            _logging.error(
                "[restart_self] 新行程在交棒後才結束 (exit=%s) → 本行程嘗試復原(重取 mutex、"
                "重掛熱鍵)\n--- 新行程 stderr ---\n%s\n--- stderr 結束 ---",
                rc, stderr_tail())
            # [外審 r1 P1-2 / r10] 復原是否成立要明講,而且要分得出「拿不回」的兩種:
            #   OWNER_SELF  → 拿回來了,本行程繼續服務;
            #   OWNER_OTHER → 別人持有(第三方 instance)→ 這裡不是沒人服務,安靜交出去;
            #   OWNER_UNKNOWN → 誰在服務答不出來 → 不可以繼續當沒守衛的 instance,安全退場。
            owner = _probe_owner("child died after handover")
            if owner == OWNER_SELF:
                return SPAWN_CHILD_DIED_AFTER_HANDOVER
            if owner == OWNER_OTHER:
                _logging.warning("[restart_self] 新行程交棒後早夭,但單例已由★別人★持有 → "
                                 "本行程安靜退出,不搶回")
                if on_confirmed is not None:
                    try:
                        on_confirmed()
                    except Exception:
                        _logging.exception("[restart_self] on_confirmed 收尾失敗（仍照常退出）")
                return HANDOVER_CONFIRMED
            return SPAWN_RECOVERY_FAILED
        if state == HANDSHAKE_REPAIR_ONLY:
            # This child promises to exit after bootstrap, never taking the app
            # mutex. Return to Tk immediately; callers clear restart-committing
            # and resume roster sync. A later update retry uses the warm cache.
            if preready_done and _probe_owner("repair-only child") != OWNER_SELF:
                return SPAWN_RECOVERY_FAILED
            _logging.info("[restart_self] 依賴在背景修復，本行程繼續服務；稍後再重試交棒")
            return SPAWN_CHILD_REPAIRING
        if state == HANDSHAKE_BOOTSTRAPPING and not bootstrapping:
            bootstrapping = True
            if not preready_done:
                _logging.warning(
                    "[restart_self] 新行程回報「啟動前修復中」(裝依賴)→ 本行程★完全不動★"
                    "(不放 mutex、不拔熱鍵);只要它持續有進展就一直等,停滯超過 %.0f 秒"
                    "才判定卡住", HANDSHAKE_BOOTSTRAP_STALL_SEC)
            else:
                # 訊號晚到：依賴檢查可能慢過 0.6 秒的 fallback，mutex 與熱鍵已經放掉了，而子行程還要好幾分鐘。
                # 收回所有權之後不可以繼續在這裡等：本函式跑在主執行緒，恢復熱鍵走 `root.after(0, ...)`，
                # 迴圈不 return 熱鍵就回不來。所以收回所有權、終止子行程、立刻 return，更新下次再試。
                _terminate_child("交棒開始後才回報啟動前修復")
                owner = _probe_owner("child terminated after late bootstrapping")
                if owner == OWNER_SELF:
                    _logging.error(
                        "[restart_self] 新行程在交棒開始後才回報「啟動前修復中」→ 已收回"
                        "單例並終止它;本行程恢復服務(熱鍵在回到事件迴圈後接回),"
                        "本次不重啟")
                    return SPAWN_CHILD_NEVER_READY
                _logging.critical(
                    "[restart_self] 新行程回報「啟動前修復中」,但單例已不在本行程"
                    "(owner=%s)→ 交由呼叫端安全退場", owner)
                return SPAWN_RECOVERY_FAILED
        if not preready_done and bootstrapping and state not in (HANDSHAKE_WAITING_MUTEX, HANDSHAKE_READY):
            # 修復期間父行程一步都不讓:診間的熱鍵/單例照常在本行程手上,直到子行程
            # 真的說「我要搶 mutex 了」。它做太久就終止它 —— 本行程從沒拆解過任何東西,
            # 所以那是「這次更新沒裝成」而不是「服務中斷」。
            # 看進展,不看總時間:installer 逐套件跑,單一套件就可能吃掉 483 秒,
            # 任何固定的總預算都會誤殺一個正在進行的多套件修復。子行程每處理一個套件
            # 就重送一次訊號 → 交握檔 mtime 前進;只有停滯才算卡死。
            _m = _handshake_mtime()
            if _m != boot_mtime:
                boot_mtime = _m
                boot_progress_at = now()
            if now() - (boot_progress_at if boot_progress_at is not None
                        else t0) >= HANDSHAKE_BOOTSTRAP_STALL_SEC:
                _logging.error(
                    "[restart_self] 新行程的啟動前修復停滯超過 %.0f 秒(沒有任何進展)→ "
                    "終止它;本行程未曾拆解,服務照常,本次不重啟",
                    HANDSHAKE_BOOTSTRAP_STALL_SEC)
                _terminate_child("啟動前修復停滯")
                return SPAWN_CHILD_NEVER_READY
            continue
        if not preready_done and (state is not None or elapsed >= alive_grace):
            preready_done = True
            preready_at = now()
            cb = on_confirmed if legacy_caller else on_preready
            if cb is not None:
                try:
                    cb()
                except Exception:
                    _logging.exception("[restart_self] on_preready 收尾失敗（仍照常繼續）")
            if legacy_caller:
                return HANDOVER_CONFIRMED          # 舊呼叫端:與今天相同,確認即退出
        if preready_done:
            if state == HANDSHAKE_READY:
                # 唯一的快路徑:子行程明說自己就緒了。
                if on_confirmed is not None:
                    try:
                        on_confirmed()
                    except Exception:
                        _logging.exception("[restart_self] on_confirmed 收尾失敗（仍照常退出）")
                return HANDOVER_CONFIRMED
            # 沒有 READY 就不可以只憑「還活著」退出，窗口到了問此刻誰持有單例：沒看過有效訊號 → 短寬限；
            # 看過交握檔（含無效內容）→ 完整的 READY 窗口。
            # 探針有副作用（會嘗試取得單例），只在決策點問：窗口到期一次、判定卡死後到放棄期限再一次，其間仍在看 READY。
            # 窗口從 PRE-READY 起算，不是從 spawn：啟動前修復會把 PRE-READY 推到好幾分鐘之後。
            since_preready = now() - (preready_at if preready_at is not None else t0)
            deadline = (HANDSHAKE_READY_TIMEOUT_SEC if saw_file
                        else HANDSHAKE_LEGACY_GRACE_SEC)
            if since_preready < deadline:
                continue
            owner = _probe_owner("child alive but never READY")
            if owner == OWNER_UNKNOWN:
                _logging.critical(
                    "[restart_self] 新行程 %.0fs 未回報 READY,而且★查不出誰持有單例★ → "
                    "不假裝接手成功,交由呼叫端安全退場", elapsed)
                return SPAWN_RECOVERY_FAILED
            if (owner == OWNER_OTHER and child_declared_event
                    and _event_state() == READY_EVENT_NOT_SET):
                # 有可靠通道時，缺席的 READY 就是證據：子行程送過交握（capable），拿了單例卻始終沒 SetEvent，就是卡在單例之後。
                # 必須是 NOT_SET，不能是 UNKNOWN：探針自己壞掉時終止它，就是拿「查不到」當證據。
                # 這時不可以退出：卡死的子行程持有單例，使用者手動重開都會被擋掉。
                _logging.error(
                    "[restart_self] 新行程持有單例,且在可靠通道上 %.0fs 未回報 READY → "
                    "判定卡在初始化;終止它並收回單例(本次不重啟)", elapsed)
                _terminate_child("持有單例但在可靠通道上始終未回報 READY")
                owner = _probe_owner("after terminating a wedged child")
                if owner == OWNER_SELF:
                    return SPAWN_CHILD_NEVER_READY
                _logging.critical("[restart_self] 終止卡死的新行程後仍拿不回單例(owner=%s)"
                                  " → 交由呼叫端安全退場", owner)
                return SPAWN_RECOVERY_FAILED
            if owner == OWNER_OTHER:
                # 所有權確實轉移 = 交棒成立（沒有可靠通道，或子行程從未送過交握）。
                # 不可以因為「沒有 READY」就終止它：也可能是 READY 寫不進去，被殺掉的是健康的新版本，而且每次更新都會重演。
                # 卡死是看得見的：打卡有 watchdog 監看，主程式與排班有 GUI。要終止持有單例的行程，得有正面的失效證據。
                _logging.warning(
                    "[restart_self] 新行程 %.0fs 未回報 READY,但單例已由它持有 → "
                    "所有權確實轉移,確認接手(它若卡死:打卡由 watchdog 重啟;"
                    "主程式/排班是 GUI,使用者看得到)", elapsed)
                if on_confirmed is not None:
                    try:
                        on_confirmed()
                    except Exception:
                        _logging.exception("[restart_self] on_confirmed 收尾失敗（仍照常退出）")
                return HANDOVER_CONFIRMED
            # OWNER_SELF:子行程活著,卻連單例都還沒拿到(卡在初始化)。這就是舊版兩個
            # escape hatch 放走的那一格。單例已回到本行程 → 恢復服務;而子行程已經不可能
            # 是合法接手者,一併終止(否則變成孤兒,稍後撞單例還會跳要人工關掉的對話框)。
            _logging.error(
                "[restart_self] 新行程 %.0fs 未回報 READY,而單例又回到本行程手上 → "
                "它沒有接手成功;本行程恢復服務,本次不重啟", elapsed)
            _terminate_child("未取得單例即失去接手資格")
            return SPAWN_CHILD_NEVER_READY


def classify_child_exit(rc, stderr_tail: str) -> str:
    """把「子行程早夭」分類成 orderly / crashed。純函式,好測。

    orderly = 結束碼 0 且看不到 Python 例外的痕跡 → 新行程是【自己決定】結束的
    (例如本機沒有該程式的設定檔、單例已被別人持有)。那不是「新版本無法啟動」。
    """
    try:
        code = int(rc)
    except (TypeError, ValueError):
        return SPAWN_CHILD_CRASHED
    text = stderr_tail or ""
    if any(marker in text for marker in _CRASH_MARKERS):
        return SPAWN_CHILD_CRASHED
    return SPAWN_CHILD_EXITED_ORDERLY if code == 0 else SPAWN_CHILD_CRASHED

RESTART_ERR_GLOB = "cmuh_restart_*.err"
RESTART_HANDSHAKE_GLOB = "cmuh_restart_*.hs"
RESTART_ERR_KEEP_SEC = 86400        # 保留一天,足夠事後查一次早夭原因


def sweep_old_restart_err_files(tmpdir: str,
                                keep_sec: int = RESTART_ERR_KEEP_SEC,
                                now: float | None = None) -> int:
    """清掉上次重啟留下的 stderr／交握暫存檔。回傳刪除數。絕不拋。

     為什麼清理只能在「下次 spawn」做
    成功重啟時,子行程會【持有那個 handle 直到它自己結束】,父行程刪不掉
    (Windows 不允許刪除他人開啟中的檔)。不在下次 spawn 清掃的話,每一次成功
    重啟都會在 %TEMP% 永久留下一個檔 —— 更新/閒置重啟每天都會發生。

    只掃自己的命名樣式、只刪超過 keep_sec 的,刪不掉(還被開著/沒權限)就略過,
    絕不因為清理失敗而影響重啟本身。
    """
    import glob
    import time as _t
    removed = 0
    cutoff = (now if now is not None else _t.time()) - keep_sec
    try:
        candidates = []
        for pattern in (RESTART_ERR_GLOB, RESTART_HANDSHAKE_GLOB):
            candidates.extend(glob.glob(os.path.join(tmpdir, pattern)))
    except Exception:
        return 0
    for old in candidates:
        try:
            if os.path.getmtime(old) < cutoff:
                os.remove(old)
                removed += 1
        except OSError:
            continue
    return removed


#: 五支 launcher 的封閉集合
#   `CMUH_LAUNCHER` 是【會被子行程繼承】的環境變數。只驗「檔案存在 + 在 app
#   根目錄第一層」的話,app 根目錄裡【任何一個檔】都能通過 —— 包含更新器
#   剛下載的檔、被放進來的 `.pyw`、甚至 `manifest.json`。而 `self_entry_path()`
#   的結果會被 `build_restart_command()` 拿去執行,UAC 那條路還會把它提權。
#   位置對不代表身分對:再加一層名字的白名單。
LAUNCHER_NAMES = (
    "中國醫皮膚科主程式.pyw",
    "中國醫皮膚科守護程式.pyw",
    "中國醫皮膚科打卡程式.pyw",
    "中國醫皮膚科排班程式.pyw",
    "中國醫皮膚科會診查詢程式.pyw",
)


def pinned_launcher() -> str:
    """啟動器釘住的固定 `.pyw`;沒釘住／檔案不在／不在白名單 → 空字串。

    不可以只驗『檔案存在』
    環境變數是會被繼承的。只驗存在的話,一個指向別處的值就能讓我們去重啟
    另一支程式。所以要求它【就在釘住的 app 根目錄底下、而且是第一層】——
    那正是五支 launcher 真正的位置 —— 而且【檔名要在封閉集合裡】。
    """
    import os as _os
    v = _os.environ.get(LAUNCHER_ENV, "").strip()
    if not v:
        return ""
    try:
        v = _os.path.realpath(v)
        if not _os.path.isfile(v):
            return ""
        # `if root and ...` 會讓守衛 no-op
        #   沒有(或無效的)`CMUH_APP_DIR` 時,整個 containment 檢查被跳過,
        #   於是【任何存在的檔】都被接受 —— 繼承來的陳舊值就能讓我們
        #   去重啟別的程式,而 UAC 那條路還會把它提權。
        #   兩個值是【一組】的:沒有可信的根,就沒有可信的 launcher。
        root = pinned_app_dir()
        if not root:
            return ""
        if _os.path.dirname(v) != _os.path.realpath(root):
            return ""
        # 位置對 ≠ 身分對
        #   app 根目錄裡不是只有那五支;更新器會在那裡放檔案。
        if _os.path.basename(v) not in LAUNCHER_NAMES:
            return ""
    except OSError:
        return ""
    return v


def self_entry_path() -> str:
    """「要再開一次自己」時應該執行哪一支檔。單一真相來源

    `runpy.run_path` 會把 `sys.argv[0]` 換成被執行的那支源碼;版本化之後
    那是 `versions/<V1>/src/xxx.py`。任何拿它去重新啟動的地方(restart、
    UAC 提權、托盤另開設定)都會【鎖在舊版本、而且不再讀 current.txt】。
    所以自我重啟一律走固定的 `.pyw`;沒釘住(過渡期、直接跑 src)才照舊。
    """
    launcher = pinned_launcher()
    return launcher or os.path.abspath(sys.argv[0])


def build_restart_command(extra_args=None) -> list:
    """組出「重新啟動自己」的命令列。抽成純函式是為了測得到（`restart_self()` 結尾會 `os._exit()`）。

    重啟要走【固定的啟動器】，不是目前這支源碼：`sys.argv[0]` 是 `versions/<V1>/src/xxx.py`，拿它重啟仍然跑 V1，
    完全不會再讀 `current.txt`，更新後永遠停在舊版。走 `.pyw` 才會重新解析指標，也才會重跑開機復原。
    只信真的存在的檔，沒釘住（直接跑 src）就照舊行為。
    """
    args = list(extra_args) if extra_args else []
    if is_frozen():
        return [sys.executable] + args
    return [sys.executable, self_entry_path()] + args


def _retain_repair_child(proc, stderr_path: str, handshake_path: str, on_complete=None) -> None:
    """Reap a repair-only child asynchronously; retain its diagnostic file."""
    import logging
    import threading

    def reap():
        try:
            code = proc.wait()
            if code:
                logging.error("[restart_self] 背景修復失敗 exit=%s，診斷檔: %s", code, stderr_path)
            else:
                logging.info("[restart_self] 背景依賴檢查完成，診斷檔: %s", stderr_path)
                if on_complete is not None:
                    on_complete()
        except Exception:
            logging.exception("[restart_self] 等待背景修復行程失敗，診斷檔: %s", stderr_path)
        finally:
            try:
                os.remove(handshake_path)
            except OSError:
                pass

    threading.Thread(target=reap, name="RepairChildReaper", daemon=True).start()


def restart_self(extra_args=None, hard_exit_code=None,
                 on_confirmed=None, on_preready=None, on_recover=None,
                 on_repair_complete=None, allow_repair_only: bool = False) -> str | None:
    """雙軌重啟：.pyw 模式 Popen(pythonw, sys.argv[0], ...)，.exe 模式 Popen(sys.executable, ...)，之後 sys.exit。

    repair-only is opt-in: the caller must stay alive and retry, either through
    on_repair_complete (called on the reaper thread) or its existing retry loop.

    兩階段交握（見 wait_for_handover）：
    on_preready  — PRE-READY 或 0.6s 仍活著時：快而關鍵的拆解（拔熱鍵、放 mutex）。
    on_confirmed — READY（或舊版子行程寬限到期）時：慢的拆解，之後退出。新行程早夭時不呼叫，舊行程才不會已被拆光。
    on_recover   — PRE-READY 之後、READY 之前死掉時：重取 mutex、重掛熱鍵，繼續服務
                   （回 SPAWN_CHILD_DIED_AFTER_HANDOVER）。
    只傳 on_confirmed 的舊呼叫端：0.6s 存活 → on_confirmed → 退出；釋放 mutex 要排在 callback 最前面
    （新行程只重試 1.5s），慢動作排後面。callback 內例外只記 log，不影響退出。

    hard_exit_code：None → sys.exit(0)（main thread 用）。給整數 → os._exit(code)，供非 main thread 使用：
    sys.exit 在子 thread 只結束該 thread，會變成新舊兩個 instance。

    不用 os.execv：Windows 上是 spawn-and-exit，pythonw / 提權 / 中文路徑下偶發新 process 起不來，
    而且無法確認接手。傳了 on_confirmed 時，Popen 失敗也【不會】退回 execv（成功時永不返回，會跳過拆解）。
    DETACHED_PROCESS + CREATE_NEW_PROCESS_GROUP：舊 process 退出時不會帶走新的。
    """
    import subprocess
    import logging

    cmd = build_restart_command(extra_args)

    # Windows: DETACHED_PROCESS=0x08, CREATE_NEW_PROCESS_GROUP=0x200
    # 讓新進程完全脫離父 console / process group，舊 process 退出不影響。
    creationflags = 0
    if sys.platform == "win32":
        creationflags = 0x00000008 | 0x00000200

    # 接住子行程的 stderr。pythonw + DETACHED_PROCESS 沒有 console,
    # 子行程若因 ImportError/壞更新而秒退,traceback 會【完全消失】——實機只看得到
    # 「新版本無法啟動」這句話,沒有任何線索可查(使用者 2026-08-02 回報)。
    # 存活確認通過就不再需要它(正常運作時 stderr 是空的);早夭時把尾巴記進 log。
    import tempfile
    import uuid as _uuid
    attempt_id = _uuid.uuid4().hex

    _tmpdir = tempfile.gettempdir()
    try:
        sweep_old_restart_err_files(_tmpdir)
    except Exception:
        logging.debug("[restart_self] 清理舊 stderr 暫存檔失敗(忽略)", exc_info=True)
    _err_path = os.path.join(
        _tmpdir,
        f"cmuh_restart_{os.path.basename(str(sys.argv[0])) or 'app'}_{os.getpid()}_{attempt_id}.err")
    _errf = None
    try:
        _errf = open(_err_path, "wb")
    except OSError:
        _err_path = ""

    # [第九輪 §4] 交握檔:子行程用它回報 PRE-READY / READY;父行程每 0.1s 讀。
    _hs_path = os.path.join(
        _tmpdir,
        f"cmuh_restart_{os.path.basename(str(sys.argv[0])) or 'app'}_{os.getpid()}_{attempt_id}.hs")
    try:
        os.remove(_hs_path)                 # 上一次殘留(同 pid 重啟過)
    except OSError:
        pass
    _child_env = dict(os.environ)
    _child_env[RESTART_HANDSHAKE_ENV] = _hs_path
    # [外審 r10-4] READY 的主通道:具名事件(核心物件)。建不出來就只剩檔案通道,
    # `wait_for_handover` 會據此退回保守行為(缺席的 READY 不當證據)。
    _ready_event_name = f"Local\\CMUH_RESTART_READY_{os.getpid()}_{_uuid.uuid4().hex}"
    _ready_event = create_ready_event(_ready_event_name)
    _child_env[RESTART_PARENT_CAPS_ENV] = PARENT_CAP_BOOTSTRAPPING
    if allow_repair_only or on_repair_complete is not None:
        _child_env[RESTART_PARENT_CAPS_ENV] += f" {PARENT_CAP_REPAIR_ONLY}"
    if _ready_event:
        _child_env[RESTART_READY_EVENT_ENV] = _ready_event_name
    else:
        logging.warning("[restart_self] 建不出 READY 具名事件 → 只用檔案通道,"
                        "「持有單例卻不 READY」將維持保守處置(不收回單例)")

    def _child_stderr_tail() -> str:
        """讀子行程留下的 stderr 尾巴(讀不到就誠實說讀不到,不假裝沒事)。"""
        if not _err_path:
            return "(未能建立 stderr 暫存檔)"
        try:
            if _errf is not None:
                _errf.flush()
            with open(_err_path, "rb") as f:
                data = f.read()[-2000:]
            text = data.decode("utf-8", "replace").strip()
            return text or "(子行程沒有留下任何 stderr)"
        except OSError:
            return "(讀不到 stderr 暫存檔)"

    try:
        proc = subprocess.Popen(cmd, creationflags=creationflags, close_fds=True,
                                cwd=get_app_dir(), env=_child_env,
                                stdout=_errf, stderr=subprocess.STDOUT)
        logging.info("[restart_self] spawned new process pid=%s: %s", proc.pid, cmd)
        # 確認新行程沒有「起來就馬上死」再退出舊行程：主程式沒有外層 watchdog 接手，退出後就要人工重開。
        # 判定邏輯全在 wait_for_handover（純函式，可測）。早夭要分辨「崩潰」與「照設計自行結束」
        # （exit=0 且無 stderr，例如本機沒有該程式的設定檔），兩者都保留舊行程。
        outcome = wait_for_handover(
            proc, _hs_path, on_preready=on_preready, on_confirmed=on_confirmed,
            on_recover=on_recover, stderr_tail=_child_stderr_tail,
            ready_event=_ready_event)
        if outcome != HANDOVER_CONFIRMED:
            if outcome == SPAWN_CHILD_REPAIRING:
                if _errf is not None:
                    _errf.close()
                close_handle(_ready_event)
                _retain_repair_child(proc, _err_path, _hs_path, on_repair_complete)
                return outcome
            if outcome == SPAWN_CHILD_EXITED_ORDERLY:
                logging.info(
                    "[restart_self] 新行程自行正常結束 (exit=0、無 stderr)"
                    " → 多半是本機未設定該程式或單例已在執行;保留舊行程不退出")
            elif outcome == SPAWN_CHILD_CRASHED:
                logging.error(
                    "[restart_self] 新行程啟動後立即結束，保留舊行程不退出。"
                    "\n--- 新行程 stderr ---\n%s\n--- stderr 結束 ---", _child_stderr_tail())
            # 子行程已結束 → 沒人持有這兩個檔,直接清掉。
            try:
                if _errf is not None:
                    _errf.close()
                if _err_path:
                    os.remove(_err_path)
            except OSError:
                pass
            try:
                os.remove(_hs_path)
            except OSError:
                pass
            close_handle(_ready_event)
            return outcome
        try:
            if _errf is not None:
                _errf.close()       # 父行程放掉自己的 handle;子行程仍持有
        except OSError:
            pass
        # 註:stderr 暫存檔【不能】在這裡刪 —— 子行程還開著它。改由下次 spawn 時的
        #     _sweep_old_restart_err_files 清掉(超過一天且已無人開啟者)。交握檔子行程
        #     已寫完、不再開著 → 可以刪。
        try:
            os.remove(_hs_path)
        except OSError:
            pass
        close_handle(_ready_event)
    except Exception as e:
        # Popen 失敗 → 子行程根本沒起來,沒人持有這兩個檔 → 這裡就能直接刪掉。
        try:
            if _errf is not None:
                _errf.close()
            if _err_path:
                os.remove(_err_path)
        except OSError:
            pass
        try:
            os.remove(_hs_path)
        except OSError:
            pass
        close_handle(_ready_event)
        # os.execv 是「取代本行程」——【無法確認新行程真的活著】,
        # 而且成功時永不返回 → on_confirmed 一定不會被呼叫。呼叫端傳 on_confirmed 就是
        # 明確要求「確認接手後才拆解」;此時走這條 fallback 會讓稽核排空/mutex 釋放/
        # Chrome 收尾全部跳過(稽核憑空消失、chromedriver 變孤兒)。
        # 故有 on_confirmed 時【不走 fallback】,保留完好的舊行程不動 —— 這次不重啟
        # (自動更新下次還會再試),遠好過賭一把換到一個拆了一半的狀態。
        if on_confirmed is not None:
            logging.error(
                "[restart_self] subprocess.Popen 失敗: %s — 呼叫端要求確認接手後才拆解,"
                "不走無法確認的 os.execv fallback,保留舊行程繼續運作(本次不重啟)", e)
            return SPAWN_FAILED
        logging.error("[restart_self] subprocess.Popen 失敗: %s — fallback os.execv", e)
        try:
            os.execv(cmd[0], cmd)
        except Exception:
            logging.error("[restart_self] os.execv fallback 也失敗", exc_info=True)
            return SPAWN_FAILED
    # spawn 成功且新行程存活 → 退出本 process
    if hard_exit_code is not None:
        os._exit(hard_exit_code)
    sys.exit(0)
