"""小遊戲的進度：下到一半收起來或關掉，下次打開接著玩（settings/game_saves.json，只存在這台電腦）。

遊戲視窗繼承 `Resumable`：開窗的人呼叫 `keep_progress(路徑)` 之後，每幾秒看一次，盤面有變就存；收起、關窗
和主程式結束時也會存。下完的局不留。Esc 一律馬上收起視窗（有人靠近時），計時跟著停。

規則引擎都是一般的 Python 物件，所以用同一套轉換存成 JSON（`pack`／`unpack`）。讀不出來，或引擎改版後欄位對不上，
就當作沒有進度、開新局，不讓舊存檔弄壞遊戲。
"""
from __future__ import annotations

import json
import logging
import random
import time
from typing import Any, Optional

FILE = "game_saves.json"
REV = 1                                             # 引擎規則改到舊局不能接著下時加 1
EVERY_MS = 4000


def pack(value: Any) -> Any:
    """引擎的狀態 → JSON。list 照舊，其他容器和物件包成 {種類: 內容}；亂數產生器不存，讀回來換新的。"""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return [pack(v) for v in value]
    if isinstance(value, tuple):
        return {"tuple": [pack(v) for v in value]}
    if isinstance(value, (set, frozenset)):
        return {type(value).__name__: sorted((pack(v) for v in value), key=json.dumps)}
    if isinstance(value, dict):
        return {"dict": [[pack(k), pack(v)] for k, v in value.items()]}
    if isinstance(value, random.Random):
        return {"random": 0}
    return {"object": type(value).__name__, "fields": {k: pack(v) for k, v in vars(value).items()}}


def unpack(value: Any, types: dict[str, type]) -> Any:
    """`pack` 的反向；只認得 `types` 裡的類別。"""
    if isinstance(value, list):
        return [unpack(v, types) for v in value]
    if not isinstance(value, dict):
        return value
    if "object" in value:
        thing = object.__new__(types[value["object"]])
        for name, field in value["fields"].items():
            object.__setattr__(thing, name, unpack(field, types))       # 牌是凍結的 dataclass，不能直接指定
        return thing
    (kind, body), = value.items()
    if kind == "random":
        return random.Random()
    if kind == "dict":
        return {unpack(k, types): unpack(v, types) for k, v in body}
    return {"tuple": tuple, "set": set, "frozenset": frozenset}[kind](unpack(v, types) for v in body)


# ── 存檔 ────────────────────────────────────────────────────────────
def _load(path: str) -> Optional[dict]:
    """全部的進度；檔案暫時讀不到時是 None（這時不能寫，以免蓋掉）。"""
    from .atomic_io import safe_load_json_ex
    for wait in (.05, .05, 0):                      # 防毒軟體常常只鎖一下子
        try:
            data, status = safe_load_json_ex(path, None)
        except Exception:  # noqa: BLE001
            data, status = None, "error"
        if status != "error":
            return data if isinstance(data, dict) else {}
        time.sleep(wait)
    return None


#: 從月曆補做以前某一天的題目（`PuzzleWindow.CATCH_UP`）：存著的 `day` 是那一天，過了今天還能接著做。
#: 後面接日期，一天一格（`sudoku:past:2026-12-26`）；沒有日期的是舊版存的
CATCH_UP = ("sudoku:past", "nonogram:p10", "nonogram:p15")


def saved(path: str) -> list[tuple[str, dict]]:
    """還沒下完的局，最近玩的在前面：[(遊戲或「遊戲:模式」, {at, note, state})]。"""
    return rows_of(_load(path) or {})


def rows_of(data: dict) -> list[tuple[str, dict]]:
    """讀出來的內容裡，像樣的那幾格（同 `saved`）。"""
    rows = [(slot, row) for slot, row in data.items()
            if isinstance(row, dict) and row.get("rev") == REV and isinstance(row.get("state"), dict)
            and isinstance(row.get("at"), (int, float))]
    return sorted(rows, key=lambda r: -r[1]["at"])


def _store(path: str, slot: str, row: Optional[dict], gone: str = "") -> bool:
    """寫進這一格（`row` 是 None 就刪掉），`gone` 那一格同一次拿掉；沒有寫成是 False，檔案不變，下次再試。"""
    data = _load(path)
    if data is None:
        return False
    if row is None and slot not in data:
        return True
    if row is None:
        del data[slot]
    else:
        data[slot] = row
        data.pop(gone, None)
    try:
        from .atomic_io import atomic_write_json
        atomic_write_json(path, data)
    except Exception:  # noqa: BLE001 — 存不了進度不能影響正在玩的這一局
        logging.warning("[小遊戲進度] 存檔失敗", exc_info=True)
        return False
    return True


def bookmark(path: str, slot: str, note: str) -> bool:
    """進度存在別處的（戀愛小說有自己的存檔槽）：這裡只記看到哪裡，讓「繼續上次」列得出來。`note` 空白就拿掉。"""
    return _store(path, slot, {"rev": REV, "at": round(time.time()), "note": note, "state": {}} if note else None)


class Resumable:
    """遊戲視窗共用的進度與收起。子類別要有 `win`、`game_id`、`game`（有 `over`）。"""
    game_id = ""
    SAVE_FIELDS: tuple[str, ...] = ("game",)        # 視窗上要一起存的屬性
    SAVE_TYPES: tuple[type, ...] = ()               # `SAVE_FIELDS` 裡會出現的類別
    SAVE_NEW: tuple[str, ...] = ()                  # 後來才加的（視窗或引擎的欄位）：舊存檔沒有就用新局的，不丟掉舊局

    win: Any
    game: Any
    _saves = ""
    _saved_slot = ""
    _saved_text = ""
    _unopened = False                               # 開窗時進度檔讀不到：讀得到了再接回來
    _spared: frozenset[str] = frozenset()           # 來不及接回來的那幾格：還沒打開過，不能蓋掉
    _touched: Any = None
    _save_job: Optional[str] = None
    _aside: Optional[dict] = None                   # 開新局之前下到一半的那一局
    _put_by: Any = None                             # 上面那一份是哪一局的

    # ── 子類別可以改的 ──
    def save_slot(self) -> str:
        return self.game_id

    def progress(self) -> Optional[dict]:
        """現在這一局；還沒動過或已經下完是 None。"""
        if self._touched is not self.game or not self.started() or self.finished():
            return None
        return {name: pack(getattr(self, name)) for name in self.SAVE_FIELDS}

    def started(self) -> bool:
        """真的走過一步（只是點了一下、看一看的不用留）。"""
        return True

    def finished(self) -> bool:
        """這一局下完了，不用再留。"""
        return self.game.over

    def progress_note(self) -> str:
        """「繼續上次」上面寫的一句話。"""
        return ""

    def restore(self, state: dict) -> None:
        """把 `progress` 存的放回視窗並重畫。"""
        values = self.values_of(state)
        self.stop_turn()
        for name, value in values.items():
            setattr(self, name, value)
        self._touched = self.game
        self.resumed()

    def values_of(self, state: dict) -> dict:
        """`progress` 存的 → 視窗上的屬性；缺了東西或引擎的欄位改過，就丟例外。"""
        types = {t.__name__: t for t in self.SAVE_TYPES}
        values = {name: unpack(state[name], types) for name in self.SAVE_FIELDS if name in state or name not in self.SAVE_NEW}
        for name in self.SAVE_NEW:
            if name in vars(self.game) and name not in vars(values["game"]):
                setattr(values["game"], name, getattr(self.game, name))
        if vars(values["game"]).keys() != vars(self.game).keys():
            raise ValueError("引擎的欄位改過了")
        return values

    def stop_turn(self) -> None:
        """停掉還在等的電腦回合。"""

    def resumed(self) -> None:
        """放回去之後重畫，接著輪到誰就誰。"""

    def pause_clock(self, paused: bool) -> None:
        """收起來時計時要停的遊戲用。"""

    # ── 給開窗的人 ──
    def keep_progress(self, path: str) -> None:
        """開始自動存進度，並接回上次沒下完的那一局。"""
        self._saves = path
        self._open_last()
        self.win.bind("<Destroy>", self._window_gone, add="+")
        self._save_later()

    def _open_last(self) -> None:
        """接回最近玩的那一局。"""
        data = _load(self._saves)
        self._unopened = data is None
        own = [(slot, row) for slot, row in rows_of(data or {}) if slot.split(":")[0] == self.game_id]
        for slot, row in own[:1]:
            self.load_slot(slot, row)

    def _open_late(self, final: bool) -> bool:
        """開窗時讀不到進度檔，現在再看一次；還不能存是 False。

        還沒動過就接回上次那一局（視窗收著的話等叫回來，免得牌友自己打起來）。已經開始玩了就不換掉眼前這一局，
        但檔案裡那一局也不蓋掉：這個視窗之後不寫那一格，除非把它打開過。"""
        if not self.taken_up():
            if not final and self.win.state() not in ("withdrawn", "iconic"):
                self._open_last()
            return not self._unopened
        data = _load(self._saves)
        if data is None:
            return False
        self._unopened = False
        self._spared = frozenset(slot for slot, row in rows_of(data) if slot.split(":")[0] == self.game_id and self.can_open(slot, row))
        return True

    def taken_up(self) -> bool:
        """使用者已經在玩眼前這一局。"""
        return self._touched is not None and self._touched is getattr(self, "game", None)

    def can_open(self, slot: str, row: dict) -> bool:
        """這一格接得回來（看得出壞掉的不用護著）。"""
        return True

    def _window_gone(self, event: Any) -> None:
        if event.widget is self.win and self._save_job is not None:
            self.win.after_cancel(self._save_job)
            self._save_job = None
            self.save_progress(final=True)

    def load_slot(self, slot: str, row: Optional[dict] = None) -> bool:
        """接回這一格的進度；沒有或接不回來是 False。"""
        if not self._saves:
            return False
        row = row or dict(saved(self._saves)).get(slot)
        if row is None:
            return False
        self._spared -= {slot}
        aside, self._aside = self._aside, None      # 換到別的一局，「復原」就不能再跳回更早的那一局
        try:
            self.restore(row["state"])
        except Exception:  # noqa: BLE001 — 壞掉或舊版的存檔：丟掉，照常開新局
            self._aside = aside
            logging.info("[小遊戲進度] %s 的進度接不回來，開新局", slot, exc_info=True)
            _store(self._saves, slot, None)
            return False
        self._saved_slot = slot
        return True

    def switch_to(self, slot: str) -> None:
        """換成另一格的進度；現在這一局先存好。"""
        if slot != self.save_slot():
            self.save_progress()
            self.load_slot(slot)

    # ── 按錯「新局」拿得回來 ──
    def set_aside(self) -> None:
        """要開新的一局了：下到一半的這一局先留著。改難度這類設定要在改之前叫，同一局只留第一次。"""
        game = getattr(self, "game", None)
        if game is None or game is self._put_by:
            return
        self._put_by = game
        try:
            if self.worth_keeping():
                self._aside = self.progress() or self._aside
        except Exception:  # noqa: BLE001 — 留不住也要能開新局
            logging.warning("[小遊戲進度] 這一局留不住", exc_info=True)

    def worth_keeping(self) -> bool:
        """只有電腦先走了一步的不算下過。"""
        return True

    def bring_back(self) -> bool:
        """新的一局還沒動：回到開新局之前那一局。沒有可以回去的是 False。"""
        state, self._aside = self._aside, None
        if state is None:
            return False
        try:
            self.restore(state)
        except Exception:  # noqa: BLE001
            logging.warning("[小遊戲進度] 回不去上一局", exc_info=True)
            return False
        return True

    # ── 存 ──
    def touch(self) -> None:
        """使用者在這一局動過了：從現在起才值得存。"""
        self._touched = self.game

    def _save_later(self) -> None:
        self._save_job = self.win.after(EVERY_MS, self._save_tick)

    def _save_tick(self) -> None:
        self.save_progress()
        self._save_later()

    def save_progress(self, final: bool = False) -> None:
        """盤面有變才寫檔；`final`（收起、關窗）連用掉的秒數也一起更新。"""
        if not self._saves:
            return
        if self._unopened and not self._open_late(final):
            return
        try:
            slot, state = self.save_slot(), self.progress()
            note = self.progress_note() if state else ""
        except Exception:  # noqa: BLE001
            logging.warning("[小遊戲進度] 整理不出進度", exc_info=True)
            return
        if slot in self._spared:
            return
        if state is None:
            if self._saved_slot == slot and _store(self._saves, slot, None):      # 下完了，或放棄這一局開了新的
                self._saved_slot = self._saved_text = ""
            return
        text = f"{slot} {json.dumps({k: v for k, v in state.items() if k != 'secs'}, ensure_ascii=False)}"
        if text != self._saved_text or (final and "secs" in state):
            if _store(self._saves, slot, {"rev": REV, "at": round(time.time()), "note": note, "state": state}):
                self._saved_slot, self._saved_text = slot, text

    # ── 收起、叫回 ──
    _asleep = False

    def let_go(self) -> None:
        """收起來很久了：畫布和圖先放掉，盤面都在 `game` 裡，叫回來時整個重畫。"""
        canvas, hover = getattr(self, "cv", None), getattr(self, "hover", None)
        if canvas is None or hover is None or not hasattr(self, "render") or not hasattr(self, "_card_photos"):
            return
        self._asleep = True
        self.hits = []
        hover.clear()
        canvas.delete("all")
        self._card_photos = self._felt = None

    def wake(self) -> None:
        """叫回來之前先畫好，才不會看到一片空白。"""
        if self._asleep:
            self._asleep = False
            self.render()       # type: ignore[attr-defined]  # 能睡的視窗才有（見 let_go）

    def hide(self) -> None:
        """馬上收起來（Esc）；休閒模式再按一次同一個遊戲就回來。"""
        self.win.withdraw()
        self.pause_clock(True)
        self.save_progress(final=True)

    def present(self) -> None:
        self.pause_clock(False)
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        if self._unopened:
            self.save_progress()
