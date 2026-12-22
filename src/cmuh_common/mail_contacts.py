# -*- coding: utf-8 -*-
"""通知信的收件人名單 —— 以各電腦本機的 `settings/mail_contacts.json` 為準。

[2026-12-22 使用者定案] 個人 email 從程式碼移到本機設定，分兩步，避免中間有電腦收不到通知：
  1. 這一版：每台電腦啟動時，若還沒有本機檔，就把 `_BUILTIN` 寫成本機檔；之後一律讀本機檔。
  2. 確認每台都啟動過新版之後，才從程式碼刪掉 `_BUILTIN` 裡的地址。

這裡只管「預設名單」。使用者在設定頁存過的收件人（止掛提醒、會診）仍以那份設定為準。
"""
from __future__ import annotations

import logging
import os

from cmuh_common.atomic_io import atomic_write_json, safe_load_json_ex
from cmuh_common.paths import get_conf_path

FILENAME = "mail_contacts.json"

_BUILTIN: dict[str, list[str]] = {
    # 系統／自動化故障只寄開發者，不打擾臨床人員（使用者定案 2026-08-02）
    "developer": ["expertise88864@gmail.com"],
    # 止掛達門檻提醒（使用者定案 2026-08-02）
    "stop_signup": [
        "lai.i.chang.58@gmail.com",
        "expertise88864@gmail.com",
        "chilly840724@gmail.com",
        "mbpushowo@gmail.com",
    ],
    # 會診清單
    "consult": [
        "expertise88864@gmail.com",
        "chilly840724@gmail.com",
        "wesjefflee1111@gmail.com",
        "mbpushowo@gmail.com",
    ],
    # 會診「測試寄信」
    "consult_test": ["expertise88864@gmail.com"],
    # 會診信件觸發：比對不到寄件人時的收件人
    "consult_trigger_reply": ["expertise88864@gmail.com"],
    # 會診信件觸發：可以觸發的寄件人白名單
    "consult_trigger_allowed": [
        "expertise88864@gmail.com",
        "chilly840724@gmail.com",
        "wesjefflee1111@gmail.com",
        "mbpushowo@gmail.com",
    ],
}


def builtin(role: str) -> list[str]:
    """程式內建的名單（每次回新 list）。"""
    return list(_BUILTIN[role])


def contacts(role: str) -> list[str]:
    """這個用途的預設收件人（每次回新 list，呼叫端可安全修改）。

    本機檔沒有、讀不到、或這一項是空的 → 用內建名單：這裡是「沒人設定時寄給誰」，
    回空名單等於故障通知無聲消失。
    """
    fallback = builtin(role)
    try:
        data, status = safe_load_json_ex(get_conf_path(FILENAME), None,
                                         backup_on_corrupt=False)
    except Exception:
        logging.warning("[contacts] 讀取本機收件人名單失敗，改用內建名單", exc_info=True)
        return fallback
    if status == "missing":
        return fallback
    if status != "ok" or not isinstance(data, dict):
        logging.warning("[contacts] 本機收件人名單讀不到或格式不對(%s)，改用內建名單", status)
        return fallback
    raw = data.get(role)
    found = [a.strip() for a in raw if isinstance(a, str) and a.strip()] \
        if isinstance(raw, list) else []
    return found or fallback


def ensure_local_file() -> None:
    """還沒有本機名單就建立一份。已經有的（包括壞掉或讀不到的）一律不動。"""
    path = get_conf_path(FILENAME)
    if os.path.exists(path):
        return
    try:
        atomic_write_json(path, {role: list(v) for role, v in _BUILTIN.items()})
        logging.info("[contacts] 已建立本機收件人名單 %s", FILENAME)
    except OSError:
        logging.warning("[contacts] 本機收件人名單寫不進去，下次啟動再試", exc_info=True)
