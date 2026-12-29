"""整本官方診斷碼。解開加上整理成好搜尋的樣子不到一秒，放在背景執行緒，視窗先出現。"""
from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Iterable
from functools import cached_property
from typing import Any, NamedTuple

from . import catalog, general, tables, words
from .lookup import Index, index


class Old(NamedTuple):
    """對應的一個 ICD-9。`same`：官方標示意義相等；其他都只是相近。"""
    code: str
    name: str
    same: bool


def visit(code: str) -> str:
    """外傷代碼最後一個字母：A 初次、D 後續、S 後遺症；不分的代碼回空字串。"""
    if len(code) != 8 or not code[7].isalpha():
        return ""
    return "A" if code[7] in "ABC" else "S" if code[7] == "S" else "D"


def only_old(code: str) -> str:
    """「~E850.0」是沒有現行 ICD-10 的舊碼，回傳那個 ICD-9；其他回空字串。"""
    return code[1:] if code.startswith("~") else ""


def _shared(texts: list[str]) -> list[str]:
    """一樣的文字只留一份（七萬多個代碼的 ICD-9 只有一萬多種）。"""
    seen: dict[str, str] = {}
    return [seen.setdefault(text, text) for text in texts]


class More(NamedTuple):
    """公開疾病名稱資料補上的寫法（`tools/diagnosis_codes/synonyms.py`）。`sure`：讀病歷也可以用；其餘只給快查。"""
    name: str
    codes: tuple[str, ...]
    sure: bool


class Book:
    #: 只有搜尋才用到的表；從本機檔案讀回來的（`saved.py`）等第一次搜尋才讀
    FOR_SEARCH = ("aliases", "chinese_text", "latin_text", "plain", "old_text", "skin", "terms", "by_term", "_more", "lookup")
    later: Callable[[], dict[str, Any]] | None = None

    def __getattr__(self, name: str) -> Any:
        """還沒讀進來的表：整段讀進來。"""
        if name in Book.FOR_SEARCH:
            self.prepare()
            if name in vars(self):
                return vars(self)[name]
        raise AttributeError(name)

    def __init__(self) -> None:
        from . import packed
        self.edition = packed.EDITION
        body, old, headings, self._terms = tables.unpack(packed.DATA)
        self.codes, self.chinese, self.english, self._old, self.groups, masks = body
        self._old = _shared(self._old)
        self.sites = [int(mask, 16) if mask else 0 for mask in masks]
        # 分類的名稱（L40 乾癬）本身不能申報，用來找到底下的代碼
        self._headings = list(zip(*headings, strict=True))
        self._old_names = dict(zip(*old, strict=True))
        self.row = {code: n for n, code in enumerate(self.codes)}
        self.members: dict[str, list[int]] = {}
        for n, key in enumerate(self.groups):
            if key:
                self.members.setdefault(key, []).append(n)
        self._index()

    def under(self, prefixes: str) -> Iterable[int]:
        """這幾個開頭底下的所有代碼。"""
        for prefix in prefixes.split():
            yield from range(bisect_left(self.codes, prefix), bisect_left(self.codes, prefix + "~"))

    def _index(self) -> None:
        aliases: dict[int, list[str]] = {}
        for prefixes, text in (*catalog.ALIASES.items(), *general.ALIASES.items()):
            for n in self.under(prefixes):
                aliases.setdefault(n, []).extend(text.split("、"))
        for group in catalog.GROUPS:
            for n in self.members[group.key]:
                aliases.setdefault(n, []).extend([group.name, *filter(None, group.aliases.split("、"))])
        self.aliases = aliases
        # 一列一種寫法：|正式名稱|俗名|俗名||ICD-9 名稱|
        names = self._old_names
        olds = {old: "|".join(names[o.rstrip("=")] for o in old.split()) for old in set(self._old)}     # 很多代碼對應同一組
        self.chinese_text = words.chinese("\n".join(
            f"|{name}|{'|'.join(a for a in aliases[n] if not a.isascii()) if n in aliases else ''}||{olds[old]}|"
            for n, (name, old) in enumerate(zip(self.chinese, self._old, strict=True)))).split("\n")
        self.latin_text = words.latin("\n".join(
            f"|{name}|{'|'.join(aliases[n])}|" if n in aliases else f"|{name}|"
            for n, name in enumerate(self.english))).split("\n")
        self.plain = "\n".join(self.codes).replace(".", "").lower().split("\n")
        self.old_text = _shared((" " + "\n ".join(self._old).replace(".", "").replace("=", "").lower()).split("\n"))
        self.skin = bytearray(len(self.codes))
        everything = " ".join(section.rest for _name, sections in catalog.CHAPTERS for section in sections)
        for n in (*self.under(everything), *self.under(" ".join(catalog.ALIASES)), *(n for rows in self.members.values() for n in rows)):
            self.skin[n] = 1

    def _kept(self, name: str) -> Any:
        """從檔案讀回來的那一份，沒有就是 None。問的這一刻背景可能剛好讀完：`prepare` 先放表、才把 `later` 拿掉，所以拿掉之後再看一次就有。"""
        return self.__getattr__(name) if self.later is not None else vars(self).get(name)

    @cached_property
    def terms(self) -> list[tuple[str, str]]:
        """官方英文索引與包含名稱：病名（同義詞、舊病名都有）→ 沒有寫細節時該用的代碼。前面的優先。"""
        if (kept := self._kept("terms")) is not None:
            return kept
        return list(zip(*self._terms, strict=True))

    @cached_property
    def by_term(self) -> dict[str, str]:
        if (kept := self._kept("by_term")) is not None:           # 有存好的，不重算
            return kept
        return {words.key(term.split()): code for term, code in reversed(self.terms)}         # 前面的優先，所以倒過來放

    @cached_property
    def _more(self) -> list[list[More]]:
        if (kept := self._kept("_more")) is not None:
            return kept
        from . import packed_more
        return [[More(name, tuple(codes.split()), not use) for name, codes, use in zip(*part, strict=True)] for part in tables.unpack(packed_more.DATA)]

    @cached_property
    def lookup(self) -> Index:
        """哪個字在哪幾列：搜尋時不必每一列都看。"""
        if (kept := self._kept("lookup")) is not None:            # 重算要 0.7 秒，畫面會停住
            return kept
        return index(self.latin_text, self.chinese_text, self.old_text, self.sites)

    def prepare(self) -> None:
        """第一次搜尋才會用到的表先準備好，打第一個字就不用等。"""
        later = self.later                      # 背景和打字搜尋可能同時要：各讀一次沒關係。不可以用鎖：背景收垃圾時可能要主執行緒幫忙放掉視窗的東西，會互相等
        if later is not None:
            vars(self).update(later())
            self.later = None
        _ = self.by_term, self._more, self.lookup

    @property
    def more_english(self) -> list[More]:
        return self._more[0]

    @property
    def more_chinese(self) -> list[More]:
        return self._more[1]

    @property
    def more_short(self) -> list[More]:
        """縮寫（大寫）→ 可能的代碼，最常見的在前面。"""
        return self._more[2]

    @cached_property
    def by_more(self) -> dict[str, str]:
        """補上的寫法 → 代碼：英文是和字的順序無關的樣子，中文是整理過的樣子。"""
        return {words.key(one.name.split()): one.codes[0] for one in self.more_english} | {words.clean(one.name): one.codes[0] for one in self.more_chinese}

    @cached_property
    def headings(self) -> list[tuple[str, str]]:
        """分類代碼，和整理成好搜尋的中英文名稱。"""
        chinese = words.chinese("\n".join(row[1] for row in self._headings)).split("\n")
        latin = words.latin("\n".join(row[2] for row in self._headings)).split("\n")
        return [(row[0], zh + en) for row, zh, en in zip(self._headings, chinese, latin, strict=True)]

    def heading_names(self) -> list[tuple[str, str, str]]:
        """分類代碼、英文名稱、中文名稱。"""
        return [(code, english, chinese) for code, chinese, english in self._headings]

    def old(self, n: int) -> list[Old]:
        """對應的 ICD-9；意義相等的排前面。"""
        found = [Old(o.rstrip("="), self._old_names[o.rstrip("=")], o.endswith("=")) for o in self._old[n].split()]
        return sorted(found, key=lambda old: not old.same)
