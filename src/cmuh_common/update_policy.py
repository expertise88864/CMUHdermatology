# -*- coding: utf-8 -*-
"""Shared auto-update suspension policy for watchdog and updater."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import logging
import math
import os
import time

from cmuh_common.atomic_io import atomic_write_text
from cmuh_common.deps_lock import acquire
from cmuh_common.paths import get_settings_dir

AUTO_UPDATE_SUSPEND_FILENAME = ".auto_update_suspended_until"
# 【2026-06-03】每天只在固定 3 個時間點檢查更新（早上 07:00 / 中午 13:00 / 下午 18:00），
# 不再 08:00–17:00 每 30 分鐘檢查一次。醫院多台電腦共用對外 NAT IP，密集檢查容易撞
# GitHub API 限流（60 次/時/IP），少打才不會 403 → 退回 branch 拿到舊版 → 下載失敗。
AUTO_UPDATE_CHECK_TIMES = ("07:00", "13:00", "18:00")
SPREAD_MINUTES = 20         # 每台電腦固定晚 0–20 分鐘，不會全院同一秒一起問、一起下載；晚上最慢 18:20，早上趕在 07:31 打卡之前


def check_times(computer: str) -> tuple[str, ...]:
    """這台電腦每天幾點檢查更新。同一台永遠一樣。"""
    late = int(hashlib.sha256(computer.encode("utf-8")).hexdigest(), 16) % (SPREAD_MINUTES + 1)
    return tuple(f"{at[:3]}{int(at[3:]) + late:02d}" for at in AUTO_UPDATE_CHECK_TIMES)


def get_auto_update_suspend_path() -> str:
    return os.path.join(get_settings_dir(), AUTO_UPDATE_SUSPEND_FILENAME)


@contextmanager
def _suspension_write_lock(path: str):
    """Serialize cooperating writers; keep the separate lease file permanently."""
    deadline = time.monotonic() + 2.0
    fd = acquire(path + ".lock")
    while fd is None:
        if time.monotonic() >= deadline:
            raise TimeoutError("auto-update suspension writer is busy")
        time.sleep(0.05)
        fd = acquire(path + ".lock")
    try:
        yield
    finally:
        os.close(fd)


def suspend_auto_updates(reason: str, *, duration_sec: float = 3600,
                         now: float | None = None) -> str:
    """Extend a finite suspension without shortening an existing maintenance window.

    An unreadable flag must not be overwritten with an unverified shorter one.
    Expiry and deliberate operator removal remain the existing release paths.
    """
    current = time.time() if now is None else float(now)
    suspend_until = int(current + max(0.0, float(duration_sec)))
    path = get_auto_update_suspend_path()
    with _suspension_write_lock(path):
        try:
            with open(path, encoding="utf-8") as existing:
                previous_until = float(existing.readline().strip())
        except FileNotFoundError:
            previous_until = 0.0
        except ValueError:
            previous_until = 0.0  # Existing corrupt-content repair behavior.
        if not math.isfinite(previous_until):
            previous_until = 0.0
        if previous_until >= suspend_until:
            return path  # Preserve the longer deadline and its maintenance reason.
        content = f"{suspend_until}\nreason: {reason}\n"
        if not atomic_write_text(path, content, encoding="utf-8"):
            raise OSError(f"failed to write auto-update suspension flag: {path}")
    return path


def get_auto_update_suspend_until(*, now: float | None = None) -> float:
    """Return an active suspension timestamp; be conservative on read errors.

    [IE-03 2026-07-10] 這支被 updater/watchdog 拿來決定「要不要抑制自動更新」，誤判會
    直接放行/擋掉線上更新(cmuh_common 五程式共用)，所以三種失敗要分開處理：

    - 檔不存在(FileNotFoundError) → 0.0（沒有抑制，正常放行）。
    - 讀取時 OSError（AV/OneDrive 暫時鎖檔、權限）→【保守】視同「仍在抑制」回 current+300，
      且【不刪檔】。寧可暫緩 5 分鐘也不要因為一次讀不到就當沒抑制、貿然覆蓋檔案。
    - 內容真損壞（非數字）→ 0.0 但不刪檔；下次 suspend 直接覆寫，
      避免舊讀取者刪掉另一行程剛換入的有效旗標。
    - 已過期（suspend_until <= current）→ 回 0.0 但【不刪檔】：避免「這裡讀到過期→準備刪」
      與 watchdog「同一刻寫入新的 suspend 旗標」之間的 TOCTOU 把剛寫好的新旗標誤刪。
      過期本來就不生效、留著無害，下次 suspend 直接覆寫即可。
    """
    current = time.time() if now is None else float(now)
    path = get_auto_update_suspend_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            first_line = f.readline().strip()
    except FileNotFoundError:
        return 0.0
    except OSError as e:
        # 讀不到（暫時鎖檔/權限）→ 保守視同仍抑制，且不刪檔（可能是有效旗標）
        logging.warning(
            "[update-policy] cannot read suspension flag %s, holding conservatively: %s",
            path, e)
        return current + 300.0

    try:
        suspend_until = float(first_line)
    except (TypeError, ValueError) as e:
        # 與過期旗標相同：讀後刪除不是 CAS，可能刪掉新的有效旗標。
        logging.warning("[update-policy] corrupt suspension flag %s: %s", path, e)
        return 0.0

    if not math.isfinite(suspend_until):
        logging.warning("[update-policy] non-finite suspension timestamp; flag kept")
        return 0.0

    if suspend_until > current:
        return suspend_until
    # 已過期 → 不刪（TOCTOU 防護），回 0.0
    return 0.0
