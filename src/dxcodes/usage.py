"""記住常用與釘選的診斷碼。只存代碼、次數與日期，沒有任何病人資料。"""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date

from cmuh_common.atomic_io import atomic_write_json, safe_load_json

HALF_LIFE = 45          # 這麼多天沒用，分量減半；以前常用、現在不用的會慢慢往後退


class Usage:
    """`name` 是 ICD-10 代碼，或「@」加上部位診斷的字母。"""

    def __init__(self, path: str, today: Callable[[], date] = date.today) -> None:
        self._path, self._today = path, today
        saved = safe_load_json(path, {})
        saved = saved if isinstance(saved, dict) else {}
        pinned, used = saved.get("pinned"), saved.get("used")
        self.pinned: list[str] = [str(name) for name in pinned] if isinstance(pinned, list) else []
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

    def _save(self) -> None:
        try:
            atomic_write_json(self._path, {"pinned": self.pinned, "used": self._used})
        except OSError:
            logging.warning("[診斷碼] 常用紀錄存不起來（不影響查詢）", exc_info=True)
