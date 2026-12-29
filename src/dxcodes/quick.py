"""讀病歷用的規則有兩千多條，一整天用得到的不到一半；同一份病歷裡，同樣的字又會被問好幾次。

  * `rule(...)` 和 `re.compile(...)` 用法相同，但第一次用到才編譯。
  * `once`：同一份病歷裡同樣的字只算一次；讀完一份就用 `forget` 清掉，病歷的字不留在記憶體裡。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from functools import wraps
from typing import Any, TypeVar

_METHODS = ("search", "match", "fullmatch", "finditer", "findall", "sub", "subn", "split", "groups", "groupindex")
Answer = TypeVar("Answer")


class Rule:
    """第一次用到才編譯的規則。"""
    __slots__ = ("flags", "pattern", "_real", *_METHODS)

    def __init__(self, pattern: str, flags: int = 0) -> None:
        self.pattern, self.flags = pattern, int(flags)

    def __getattr__(self, name: str) -> Any:
        """方法還沒放進來：編譯，之後直接用原本的，不會再經過這裡。"""
        if name not in _METHODS and name != "_real":
            raise AttributeError(name)
        self._real = real = re.compile(self.pattern, self.flags)
        for method in _METHODS:
            object.__setattr__(self, method, getattr(real, method))
        return getattr(real, name) if name != "_real" else real


def rule(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return Rule(pattern, flags)         # type: ignore[return-value]


def change(rows: Iterable[tuple[re.Pattern[str], Any]], text: str, to: str | None = None) -> str:
    """一條一條換掉；有寫 `to` 的話，全部換成那個字。"""
    for find, new in rows:
        text = find.sub(new if to is None else to, text)
    return text


_TOLD: dict[tuple[Any, ...], Any] = {}


def once(work: Callable[..., Answer]) -> Callable[..., Answer]:
    """同一份病歷裡，同樣的字只算一次。只能用在答案只看這幾個字、不會被改動的函式；`forget` 清掉。"""
    @wraps(work)
    def told(*args: Any) -> Answer:
        key = (work, *args)
        if (known := _TOLD.get(key, _TOLD)) is _TOLD:           # `_TOLD` 自己不會是答案：代表還沒算過
            if len(_TOLD) > 20000:                              # 打字搜尋不經過 `forget`，也不要一直長大
                _TOLD.clear()
            known = _TOLD[key] = work(*args)
        return known
    return told


def forget() -> None:
    """讀完一份病歷就清掉，病歷的字不留在記憶體裡。"""
    _TOLD.clear()
