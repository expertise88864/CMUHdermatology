# -*- coding: utf-8 -*-
"""「套件已核對過」的紀錄:每支程式各留一筆,下次啟動不必從頭核對。

為什麼要有這個檔:六支程式需要的套件清單不同,以前卻共用一格紀錄。啟動 A 會蓋掉 B 的,
於是幾乎每次啟動都走完整核對(把每個套件真的載入一次),幾支一起開時還要互相等修復鎖。

紀錄裡有兩層,各自回答不同的問題:
  * `matches()`     這支程式、這份清單、這個 Python 是否核對過(腳本更新過就不算)。
  * `unchanged()`   核對之後,安裝套件的資料夾有沒有任何變動。沒變 = 版本不可能變,
                    可以省掉逐一讀版本;有變 = 不知道變了什麼,交回呼叫端重新比對版本。

只用標準庫,任何讀不懂、讀不到的情況都回「沒有紀錄」,呼叫端就會照完整流程核對。
"""
import json
import os
import sys
from typing import Any, Iterable

from cmuh_common.atomic_io import atomic_write_text

# 六支程式 × (python.exe / pythonw.exe),再多就是舊清單留下的
MAX_RECORDS = 12


def _stat(path: str) -> list:
    """[路徑, 修改時間, 大小];不存在 → 時間與大小為 None(之後出現也算變動)。"""
    try:
        info = os.stat(path)
    except FileNotFoundError:
        return [path, None, None]
    # 資料夾的大小沒有意義,各檔案系統的給法也不同
    return [path, info.st_mtime_ns, None if os.path.isdir(path) else info.st_size]


def _search_folders(cache: str) -> list[str]:
    """Python 找套件的資料夾,不含紀錄檔自己所在的那一個:寫紀錄就會改到它的時間,而套件不裝在那裡。"""
    own = os.path.normcase(os.path.dirname(os.path.abspath(cache)))
    folders = dict.fromkeys(os.path.abspath(entry) for entry in sys.path)
    return [folder for folder in folders if os.path.normcase(folder) != own]


def snapshot(distributions: Iterable[str], cache: str) -> list | None:
    """目前安裝狀態的指紋;有任何一個套件找不到、或拿不到它的位置 → None。

    資料夾的修改時間會在底下新增、刪除、改名時更新,而 pip 的安裝、升級、移除一定會動到
    `套件-版本.dist-info` 這一層。再加上各套件 METADATA 本身,涵蓋就地修改版本的情況。
    ★要在核對「之前」拍★:核對途中有人改動,下次就會對不起來而重新核對。
    """
    import importlib.metadata
    try:
        state = [_stat(folder) for folder in _search_folders(cache)]
        for name in distributions:
            # 套件的實際資料夾沒有公開的取得方式;拿不到就不走捷徑
            folder = getattr(importlib.metadata.distribution(name), "_path", None)
            if folder is None:
                return None
            entry = _stat(os.path.join(str(folder), "METADATA"))
            if entry[1] is None:
                return None
            state.append(entry)
        return state
    except Exception:  # noqa: BLE001  拍不成只是少一條捷徑
        return None


def unchanged(record: dict, cache: str) -> bool:
    """核對之後安裝套件的地方是否完全沒動過。看不出來一律 False。"""
    state = record.get("installed")
    if not isinstance(state, list) or not state:
        return False
    try:
        folders = _search_folders(cache)
        if [entry[0] for entry in state[:len(folders)]] != folders:
            return False                 # 搜尋順序不同,同名套件可能換成另一份
        return all(_stat(entry[0]) == entry for entry in state)
    except Exception:  # noqa: BLE001
        return False


def _load(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            records = json.load(f)["records"]
        return [r for r in records if isinstance(r, dict)]
    except (OSError, ValueError, KeyError, TypeError):
        return []                        # 沒有、壞掉、或是舊版的單行格式


def find(path: str, fingerprint: str, script: str) -> dict | None:
    """這支程式核對過這份清單、而且之後腳本沒有更新過 → 那筆紀錄。"""
    try:
        script_mtime = os.stat(script).st_mtime_ns
    except OSError:
        return None
    for record in _load(path):
        if (record.get("fingerprint") == fingerprint
                and record.get("script") == script
                and record.get("script_mtime_ns") == script_mtime):
            return record
    return None


def save(path: str, fingerprint: str, script: str, installed: list | None) -> bool:
    """把這支程式的紀錄放到最前面,其他程式的保留。★呼叫端要持有修復鎖★(先讀再寫)。"""
    try:
        script_mtime = os.stat(script).st_mtime_ns
    except OSError:
        return False
    record: dict[str, Any] = {
        "fingerprint": fingerprint, "script": script,
        "script_mtime_ns": script_mtime, "installed": installed}
    others = [r for r in _load(path)
              if (r.get("fingerprint"), r.get("script")) != (fingerprint, script)]
    text = json.dumps({"records": [record, *others][:MAX_RECORDS]}, ensure_ascii=False)
    return bool(atomic_write_text(path, text + "\n"))
