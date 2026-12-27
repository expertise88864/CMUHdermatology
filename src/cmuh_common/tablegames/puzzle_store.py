# -*- coding: utf-8 -*-
"""數獨、數織的本機紀錄(settings/puzzles.json):每日一題的完成時間、各難度/大小的最佳時間。

用了提示的那一盤不列入最佳時間與每日紀錄(但「我的戰績」照樣算完成一盤)。檔案暫時讀不到時不寫,以免蓋掉。
"""
from __future__ import annotations

import logging

KEEP_DAYS = 60


def _f(v) -> float:
    try:
        return max(0.0, round(float(v), 1))
    except (TypeError, ValueError):
        return 0.0


class PuzzleStore:
    def __init__(self, path: str) -> None:
        self.path = path
        self.data, self.can_save = self._load()

    def _load(self) -> tuple:
        from ..atomic_io import safe_load_json_ex
        data, status = safe_load_json_ex(self.path, None)
        if status == "error":
            logging.warning("[數字謎題] 紀錄檔暫時讀不到，本次不存")
            return {}, False
        out: dict = {}
        for game, d in (data.items() if isinstance(data, dict) else []):
            if not isinstance(d, dict):
                continue
            raw_b, raw_d = d.get("best"), d.get("daily")
            best: dict = raw_b if isinstance(raw_b, dict) else {}
            daily: dict = raw_d if isinstance(raw_d, dict) else {}
            out[str(game)] = {"best": {str(k): _f(v) for k, v in best.items() if _f(v) > 0},
                              "daily": {str(k): _f(v) for k, v in daily.items() if _f(v) > 0}}
            pics = d.get("pics")
            if isinstance(pics, dict):
                out[str(game)]["pics"] = {str(k): str(v) for k, v in pics.items()}
        return out, True

    def _game(self, game: str) -> dict:
        return self.data.setdefault(game, {"best": {}, "daily": {}})

    def best(self, game: str, key: str) -> float:
        return self._game(game)["best"].get(key, 0.0)

    def daily_time(self, game: str, day: str) -> float:
        return self._game(game)["daily"].get(day, 0.0)

    def pictures(self, game: str) -> dict[str, str]:
        """收集到的圖案：代號 → 第一次完成的日期。"""
        return self._game(game).get("pics", {})

    def collect(self, game: str, key: str, day: str) -> bool:
        """把圖案收進畫冊；回傳是不是新的一張。"""
        latest, ok = self._load()
        if not ok:
            logging.warning("[數字謎題] 紀錄檔暫時讀不到，這張圖沒有收進畫冊")
            return False
        self.data = latest
        pics = self._game(game).setdefault("pics", {})
        if key in pics:
            return False
        pics[key] = day
        self._write()
        return True

    def finish(self, game: str, key: str, secs: float, *, day: str = "") -> bool:
        """記一盤完成;回傳是不是新的最佳時間。先重讀檔案再合併(外審:數獨、數織同時開著時不能互相蓋掉)。"""
        latest, ok = self._load()
        if not ok:                                # 讀不到最新的:這次不寫,免得用舊快照蓋掉別的視窗剛存的(外審第 2 輪)
            logging.warning("[數字謎題] 紀錄檔暫時讀不到，這盤的時間沒有記")
            return False
        self.data = latest
        g = self._game(game)
        secs = _f(secs)
        if day and day not in g["daily"]:
            g["daily"][day] = secs
            self._prune(g["daily"])
        old = g["best"].get(key, 0.0)
        new_best = not old or secs < old
        if new_best:
            g["best"][key] = secs
        self._write()
        return new_best

    @staticmethod
    def _prune(daily: dict) -> None:
        """每個模式各留最近 KEEP_DAYS 天(鍵是「日期」或「模式|日期」,照日期排,外審第 1 輪)。"""
        groups: dict = {}
        for k in daily:
            mode, _sep, day = k.rpartition("|")
            groups.setdefault(mode, []).append((day, k))
        for items in groups.values():
            for _day, k in sorted(items)[:-KEEP_DAYS]:
                del daily[k]

    def _write(self) -> None:
        """只由 finish() 在重讀合併之後呼叫(不能拿開視窗時的舊快照直接寫)。"""
        if not self.can_save:
            return
        try:
            from ..atomic_io import atomic_write_json
            atomic_write_json(self.path, self.data)
        except Exception:  # noqa: BLE001
            logging.warning("[數字謎題] 存紀錄失敗", exc_info=True)
