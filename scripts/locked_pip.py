# -*- coding: utf-8 -*-
"""setup_windows.ps1 用:拿到和程式本身同一把「修復套件」鎖才跑 pip(2026-12-16)。

安裝到大型套件那一步時使用者已經可以開程式;排班程式也會自己裝 OR-Tools
(`deps_runtime.ensure_dependencies`)。兩個 pip 同時寫同一套 Python 會裝壞,所以共用
`settings/.deps_repair.lock`。程式那邊等到鎖之後會重新檢查,已經裝好就不會再裝。

用法:python locked_pip.py <程式資料夾> <pip 的參數…>
只能用標準函式庫(這時候套件都還沒裝)。
"""
import importlib.util
import os
import subprocess
import sys
import time


def _load(name, path):
    """直接載入那一個檔,不經過 cmuh_common 套件。"""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _deps_lock(app_dir):
    """實際在用的那一版的鎖。自動更新只換 versions/<版本>/src,根目錄的 src 可能舊到還沒有這個檔
    (外審第 2 輪);怎麼選版本問啟動器用的 version_pointer.py,不另寫一份。"""
    places = []
    pointer = os.path.join(app_dir, "version_pointer.py")
    if os.path.isfile(pointer):
        places.append(_load("_setup_version_pointer", pointer).resolve_src(app_dir, "setup").src_dir)
    places.append(os.path.join(app_dir, "src"))
    for src in places:
        path = os.path.join(src, "cmuh_common", "deps_lock.py")
        if os.path.isfile(path):
            return _load("_setup_deps_lock", path)
    raise SystemExit("[setup] 找不到 deps_lock.py,程式檔不完整;請執行「第一次執行先點我.bat」修復")


def main(argv):
    app_dir, pip_args = argv[0], argv[1:]
    lock = _deps_lock(app_dir)
    # 檔名與位置要和 deps_runtime._repair_lock_path() 相同(有測試)
    path = os.path.join(app_dir, "settings", ".deps_repair.lock")
    fd = lock.acquire(path)
    if fd is None:
        print("[setup] 另一個程式正在安裝套件,等它完成", flush=True)
        while fd is None:
            time.sleep(1.0)
            fd = lock.acquire(path)
    try:
        # pip 也持有一份鎖:這個視窗被關掉時,還在寫檔的 pip 不會失去保護
        with lock.child_lease(fd) as lease:
            return subprocess.run([sys.executable, "-X", "utf8", "-m", "pip", *pip_args],
                                  stdin=subprocess.DEVNULL, stdout=sys.stdout, stderr=sys.stderr, **lease).returncode
    finally:
        os.close(fd)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
