# -*- coding: utf-8 -*-
"""主資料夾整理(使用者 2026-12-10:主資料夾只留要點的程式,其餘搬進子資料夾或刪掉)。

診間電腦是線上更新的:新版把維護工具放進「維護工具」子資料夾、log 寫到 logs/,
但更新程式不會刪掉根目錄的舊檔。這裡在背景清理時(cache_cleanup,持有更新寫入鎖)做三件事:

1. 根目錄的舊工具檔:只有「維護工具」裡已經有新的那一份,而且根目錄這份的內容
   (換行統一成 LF 後)跟我們發過的某一版完全相同,才刪掉。被改過的檔案一律不動。
2. 不再提供的程式(GONE):啟動檔跟我們發過的某一版完全相同才刪,連同安裝時放在桌面、指向它的捷徑。
3. 根目錄的舊 log:搬進 logs/(目標已經有同名檔時改名成 <名>.root-old;
   正在被別的程式寫、搬不動的,下次再試)。
全部 best-effort:任何一步失敗都不影響其他功能。
"""
from __future__ import annotations

import ctypes
import hashlib
import logging
import os

TOOLS_DIRNAME = "維護工具"
LOGS_DIRNAME = "logs"

#: 搬走的根目錄檔 → 發行過的每一版內容的 sha256(CRLF 統一成 LF 後計算;由 git 歷史產生)
RETIRED: dict = {
    "清理重複打卡程式.cmd": frozenset({
        "95ab9766b2bd01c911e666a0114f40839cfbd2065c314cae9836ca5ee5d112ab",
    }),
    "清理重複打卡程式.ps1": frozenset({
        "d287270ef1c113e09ce073b18655aa7b8d1242ba244ac713b649841597c4e8ff",
    }),
    "清除所有皮膚科排程.cmd": frozenset({
        "50816968d5a1da3b2a7456b68ba7073c1fe1702e689f896e9856331850bbb33e",
    }),
    "清除所有皮膚科排程.ps1": frozenset({
        "7a32602a8a93a090d37d246f6de57a9451e48a52009a9c1d0d1b47904ee06ef0",
    }),
    "診斷打卡重複執行.cmd": frozenset({
        "8604232e9d269bf89469240bff045c7556bd9a1d19be5eeb1bf8be092694fb64",
    }),
    "診斷打卡重複執行.ps1": frozenset({
        "4c2d9e23f6235b854b6bdb478ec6df8b0d7837ac65aae744130b173e35b1f7d4",
    }),
    "安裝開機自動啟動.ps1": frozenset({
        "40a92992fe4de926cab01409b9af44dbcfa018cc68a8dc0ea79e3449866b1984",
        "418fc25cabd184a6c3ac97d5b74d46feaa1b2c295fe4139e193b03107f4fc0a1",
        "4ef39bacfbf52401f7a9f268362d7bef6089ccd2fc43d95a9854027c4216c2bf",
        "61c8ba98e20be02e5252086d71446cbd40843c7e5402ecea15e865f5ab917771",
        "6394e5cae9440845fce8a7651b335f7be4ef07956bfa3f0bbe30dd39169e65ea",
        "6b8a4b8b376fc1fa9588f5684716d69c42305bf423a51c09193190190cd8ea5d",
        "8d65238735c3409a9c0932f606980e401ce31f968c32bee8de01d6440efa3a29",
        "a50ce6d3fc339bc5c96e01e8762ea705e1d93cde96754b11e12560c4b351c47f",
        "ae35c1a16802eeb46762bdb66701add04c67d681702639a65c23f82ecac0d204",
        "dc75a0103717f1a7a5cb4ff5504c21d0ea8ffc6f24149732d780188f26aaed4b",
        "f0e31eb1c463d6aa292a2bc6e16442a9d879979806e0402f914eefb0a08305f1",
    }),
    "移除開機自動啟動.ps1": frozenset({
        "0768b049d837fd5ef2cf6e353c8af861f62024f73c7570be20b8c17f7224f973",
        "bba87799fd09f5cb5313884f1363ff1a4ccc0ff7d31ba3fdda95bab307c41493",
        "e190e3981222328dcd61142495e733691e1ae3191de60d5ebf34aed2545550c7",
    }),
    "HIS熱鍵ID修正工具.py": frozenset({
        "05a897324391d0832eb86adb0de590254340b6b0afae6b91f7a8cbef1da1d776",
        "59cbd9dd0770acc9df9823ad046b89f0f9fe514f952691fb6c61a282c183b9d9",
        "7e138660c2aa534ca7aabdc9b97d58a1b5486473cbfa0f72358f12629e72bb58",
        "a76480fac913c6ee287d9b9cad995b5eb5cbdfd24da73d8f4401f4985df86b69",
        "eabdf4263d7eed8370ddaee247a719cc1268303fae2c7669781979ffa956a05e",
    }),
    "HIS熱鍵ID修正工具_使用說明.txt": frozenset({
        "42538708b00d8495656df33d2fdb7192af66e96f7bc76c3503694a312b0ae78d",
        "8704860e8d936d9c8fa63b175c52eca8baf398ead1b0ac040d3bab26a730177a",
        "e6ab319709917908abd38c762f60274645f2e06d46ce4d3134a9e5a0f7204794",
    }),
    "pull_update.bat": frozenset({
        "49f3ee1f84d321de94f019dffa27f138601d1cf2b89089ccb7d53498f9cfb5d8",
        "bc21791a0bbc4a1ac3758f9a5e2b7f9922dab54ae9124b9a70f10aa648c573c8",
    }),
}

#: 不再提供的程式 → 發行過的每一版內容的 sha256(算法同上)。點座標偵測:使用者 2026-12-23「用不到了,整個刪掉」
GONE: dict = {
    "中國醫皮膚科點座標偵測程式.pyw": frozenset({
        "02d2b9baae68a400f45a44b75afbf7446afdc936772c741d166b241fd7599f2a",
        "07599ea16bf23974a63fa137079ad1561f488ac1628cd92bd3931b2a5fcae3a3",
        "188cf8f13a9d9831445c1dddccc12098afd26aca70c0e430c6501040df1b438b",
        "32c4c3e0f5e86b2f80205eda69f2db8d41161857da147b973bc109f1b7224637",
        "5114fa143e909d40da5145468ae15a2afefe43f488f3de941dabcd3aa6643a2d",
        "5208a1353e5f46e725077ce1ac83f0da1b0c21b7978eba7919e6a4e41e60e11d",
        "6196891854178020c1b84052ffb373f736a07c3828046ee8a0f88db13fe1e0fa",
        "6d046e5dbdbb0246581bee1abaafcfa2892ddab9417d6617dcf7f80fcacac55b",
        "d2264f34e853e9c001a47d4207992ad2d2e595ff3b969d729714fda26fbb32f1",
        "d506600804a86500425e149b94d988ea2e2f02b2d7a7c04b868113f9f0c2ae30",
        "f7765331b2fc2d7b709bfab3e27df9646544f81e41172870fd47e86cf66a7f7b",
    }),
}

#: 以前寫在根目錄的 log(含輪替的 .1–.3)
ROOT_LOGS = ("automation_ui.log", "coord_detector.log", "app.log", "version_pointer.log",
             "update_recovery.log", "startup_crash.log")
#: 啟動檔直接附加、沒有輪替的;超過上限就只留最後一半
ENDLESS_LOGS = ("version_pointer.log", "update_recovery.log", "startup_crash.log")
LOG_LIMIT = 1_000_000


def _digest(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def remove_retired_files(app_dir: str) -> list:
    """刪掉根目錄已經搬走、而且沒被改過的舊檔。回傳刪掉的檔名。"""
    removed = []
    for name, known in RETIRED.items():
        old = os.path.join(app_dir, name)
        new = os.path.join(app_dir, TOOLS_DIRNAME, name)
        try:
            if not (os.path.isfile(old) and os.path.isfile(new)):
                continue
            if _digest(old) not in known:
                logging.info("[整理] 根目錄的 %s 跟發行版不同(可能被改過),保留", name)
                continue
            os.remove(old)
            removed.append(name)
        except OSError:
            logging.debug("[整理] 處理 %s 失敗,下次再試", name, exc_info=True)
    if removed:
        logging.info("[整理] 已移除根目錄搬到「%s」的舊檔:%s", TOOLS_DIRNAME, "、".join(removed))
    return removed


def _desktop() -> str:
    """這個使用者的桌面;查不到回空字串。"""
    folder = ctypes.create_unicode_buffer(260)
    try:
        return folder.value if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, folder) == 0 else ""
    except (AttributeError, OSError):
        return ""


def _points_to(shortcut: str, target: str) -> bool:
    """捷徑檔裡有沒有寫這個路徑(路徑在裡面是 UTF-16,起點可能是單數或雙數位置)。"""
    with open(shortcut, "rb") as f:
        data = f.read()
    return any(target.lower() in data[start:].decode("utf-16-le", "ignore").lower() for start in (0, 1))


def remove_gone_programs(app_dir: str, desktop: str | None = None) -> list:
    """刪掉不再提供的程式:啟動檔和它的桌面捷徑。回傳刪掉的檔名。"""
    removed = []
    for name, known in GONE.items():
        old = os.path.join(app_dir, name)
        try:
            if not os.path.isfile(old):
                continue
            if _digest(old) not in known:
                logging.info("[整理] %s 跟發行版不同(可能被改過),保留", name)
                continue
            shortcut = os.path.join(_desktop() if desktop is None else desktop, os.path.splitext(name)[0] + ".lnk")
            if os.path.isabs(shortcut) and os.path.isfile(shortcut) and _points_to(shortcut, old):
                os.remove(shortcut)                     # 先刪捷徑:失敗的話啟動檔還在,下次會再試
            os.remove(old)
            removed.append(name)
        except OSError:
            logging.debug("[整理] 處理 %s 失敗,下次再試", name, exc_info=True)
    if removed:
        logging.info("[整理] 已移除不再提供的程式:%s", "、".join(removed))
    return removed


def move_root_logs(app_dir: str) -> list:
    """把根目錄的舊 log 搬進 logs/。回傳搬好的檔名。"""
    logs = os.path.join(app_dir, LOGS_DIRNAME)
    moved = []
    names = [n + s for n in ROOT_LOGS for s in ("", ".1", ".2", ".3", ".bak")]
    for name in names:
        src = os.path.join(app_dir, name)
        if not os.path.isfile(src):
            continue
        try:
            os.makedirs(logs, exist_ok=True)
            dst = os.path.join(logs, name)
            if os.path.exists(dst):
                dst = os.path.join(logs, name + ".root-old")
                if os.path.exists(dst):
                    continue
            os.replace(src, dst)
            moved.append(name)
        except OSError:
            logging.debug("[整理] %s 搬不動(可能正被寫入),下次再試", name, exc_info=True)
    if moved:
        logging.info("[整理] 已把根目錄的 log 搬進 %s:%s", LOGS_DIRNAME, "、".join(moved))
    return moved


def cap_logs(app_dir: str) -> list:
    """啟動檔寫的三個 log 不會自己輪替：超過 1 MB 只留最後的部分，從完整的一行開始。回傳縮小的檔名。"""
    done = []
    for name in ENDLESS_LOGS:
        path = os.path.join(app_dir, LOGS_DIRNAME, name)
        try:
            if os.path.getsize(path) <= LOG_LIMIT:
                continue
            with open(path, "rb") as f:
                f.seek(-LOG_LIMIT // 2, os.SEEK_END)
                kept = f.read().partition(b"\n")[2]
            with open(path + ".new", "wb") as f:
                f.write(kept)
            os.replace(path + ".new", path)
            done.append(name)
        except FileNotFoundError:
            continue
        except OSError:
            logging.debug("[整理] %s 縮不了(可能正被寫入),下次再試", name, exc_info=True)
    return done


def tidy(app_dir: str) -> dict:
    """主資料夾整理一次。回傳 {"removed": [...], "moved_logs": [...]}。"""
    out = {"removed": [], "moved_logs": []}
    try:
        out["removed"] = remove_retired_files(app_dir)
    except Exception:  # noqa: BLE001
        logging.debug("[整理] 舊檔清理失敗", exc_info=True)
    try:
        out["removed"] += remove_gone_programs(app_dir)
    except Exception:  # noqa: BLE001
        logging.debug("[整理] 不再提供的程式清理失敗", exc_info=True)
    try:
        out["moved_logs"] = move_root_logs(app_dir)
    except Exception:  # noqa: BLE001
        logging.debug("[整理] log 搬移失敗", exc_info=True)
    try:
        cap_logs(app_dir)
    except Exception:  # noqa: BLE001
        logging.debug("[整理] log 縮小失敗", exc_info=True)
    return out
