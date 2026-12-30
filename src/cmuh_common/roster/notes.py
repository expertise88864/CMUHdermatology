"""排班檢查的一句話，另外記著有多要緊、和哪些是同一類。

日排班的警告一直是一般的文字，存檔、報告、比對都照舊；畫面分組時才看後面這幾項。
"""
from __future__ import annotations


class Note(str):
    """`level`：stop 不改不能定案、warn 請看一下、info 只是告訴你。
    `kind` 一樣的合成一列，下面列出每個人（`who`）是哪一天或幾次（`when`）。"""

    level: str = "warn"
    kind: str = ""
    who: str = ""
    when: str = ""


def note(text: str, level: str = "warn", kind: str = "", who: object = "", when: str = "") -> Note:
    made = Note(text)
    made.level, made.kind, made.who, made.when = level, kind, str(who), when
    return made


def blocking(texts: list) -> list:
    """這些會擋定案。哪一類、是誰照原本的留著，同一類才合得起來。"""
    return [note(text, "stop", getattr(text, "kind", ""), getattr(text, "who", ""), getattr(text, "when", "")) for text in texts]
