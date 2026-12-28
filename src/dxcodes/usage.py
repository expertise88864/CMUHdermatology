"""記住常用與釘選的診斷碼、縮寫科別。只存代碼、次數、日期與科別，沒有任何病人資料。"""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date

from cmuh_common.atomic_io import atomic_write_json, safe_load_json

from . import department

HALF_LIFE = 45          # 這麼多天沒用，分量減半；以前常用、現在不用的會慢慢往後退


class Usage:
    """`name` 是 ICD-10 代碼，或「@」加上部位診斷的字母。"""

    def __init__(self, path: str, today: Callable[[], date] = date.today, older: object = None, place: str = "") -> None:
        """`older`：還沒在快查裡選過科別時用的（以前存在主程式的設定檔）；`place`：主程式現在是哪一科。"""
        self._path, self._today = path, today
        saved = safe_load_json(path, {})
        saved = saved if isinstance(saved, dict) else {}
        pinned, used = saved.get("pinned"), saved.get("used")
        self.pinned: list[str] = [str(name) for name in pinned] if isinstance(pinned, list) else []
        self.specialties = department.chosen(saved, older, place)
        #: 使用者自己選過的；沒選過的不存，才會跟著主程式的科別換
        self._chosen: dict[str, object] = {key: saved[key] for key in ("specialties", "chosen") if key in saved}
        self._used: dict[str, tuple[float, int]] = {}
        for name, value in (used.items() if isinstance(used, dict) else ()):
            try:
                self._used[str(name)] = float(value[0]), int(value[1])
            except (TypeError, ValueError, IndexError, KeyError):
                continue

    def score(self, name: str) -> float:
        if name not in self._used:
            return 0.0
        score, day = self._used[name]
        return score * 0.5 ** (max(0, self._today().toordinal() - day) / HALF_LIFE)

    def add(self, name: str) -> None:
        self._used[name] = round(self.score(name) + 1, 3), self._today().toordinal()
        self._save()

    def most_used(self, count: int) -> list[str]:
        return sorted(self._used, key=self.score, reverse=True)[:count]

    def toggle_pin(self, name: str) -> bool:
        """回傳現在是不是釘選的。"""
        if name in self.pinned:
            self.pinned.remove(name)
        else:
            self.pinned.append(name)
        self._save()
        return name in self.pinned

    def set_specialties(self, names: tuple[str, ...]) -> bool:
        """回傳有沒有存好。"""
        self.specialties = names
        self._chosen = {"specialties": names, "chosen": True}
        return self._save()

    def _save(self) -> bool:
        try:
            atomic_write_json(self._path, {"pinned": self.pinned, "used": self._used, **self._chosen})
        except OSError:
            logging.warning("[診斷碼] 常用紀錄存不起來（不影響查詢）", exc_info=True)
            return False
        return True
