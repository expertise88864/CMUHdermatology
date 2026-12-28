"""搜尋：每個詞都要對上，再依「對得多準 → 皮膚科 → 常用」排序；全部沒有時才放寬。

一個詞可以是 ICD-10 或 ICD-9 代碼（有沒有點都行）、中文、英文字首、俗名、縮寫，或部位（右腳、鼻子）。
排序是一關一關比：前一關分不出高下才看下一關，所以常用的不會蓋過明明更符合的。
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import zip_longest

from . import catalog, general, places, shorthand, sites, specialty, words
from . import names as reviewed
from .book import Book, only_old, visit
from .notes import Reader

_ICD10 = re.compile(r"[a-z]\d[0-9a-z]?(?:\.?[0-9a-z]{0,4})?")
_ICD9 = re.compile(r"\d{3}(?:\.?\d{0,2})?|v\d{2}(?:\.?\d{0,2})?|e\d{3}(?:\.?\d)?")
_LITTLE = frozenset("of the on in at over a an".split())
_MANY = "這個縮寫有好幾種意思，請確認。"
_AND = re.compile(r"\s*[,+，、＋]\s*|\s+(?:with|and|w/|c)\s+|合併|併", re.I)
#: 符合的代碼這麼多個以上，又沒說部位，就收成一列「選部位」
_COLLAPSE = 4
#: 病名前後表示「還不確定」的寫法
_UNSURE = re.compile(r"(?:^|(?<=[\s,;]))(?:r\s*/\s*o|rule out|susp(?:ect(?:ed)?)?\.?|favou?r|c/w|\d{1,2}[.)](?=\s))\s*:?\s+", re.I)
_UNSURE_END = re.compile(r"\s*[?？]+\s*$")
_SPACED = re.compile(r"\s*([A-Za-z])\s*(\d[0-9A-Za-z])\s*[., ]?\s*([0-9A-Za-z]{0,4})\s*")
_PLAIN = {"燙傷": ("@A", "@B", "@C", "@D")}
_COMMON = {name: n for n, name in enumerate(dict.fromkeys((*catalog.COMMON, *(
    name for _chapter, sections in catalog.CHAPTERS for section in sections for name in section.first.split()),
    *(name for names in catalog.ALIASES for name in names.split()), *general.COMMON,
    *(name for section in general.CHAPTER[1] for name in section.first.split()))))}
_USUAL = frozenset(general.COMMON)
_FIRST = frozenset(catalog.COMMON)
_MEANS = {words.clean(name): code for code, names in general.MEANS.items() for name in names.split("、")} | catalog.MEANS


@dataclass(frozen=True)
class Found:
    """`items`：代碼，或「@」加上部位診斷的字母；`note`：放寬條件時說明做了什麼。"""
    items: list[str]
    total: int
    note: str = ""
    visits: str = ""            # 結果裡有哪幾種外傷照護（A、D、S）
    only: dict[str, frozenset[int]] = field(default_factory=dict)       # 部位診斷只有一部分符合時，是哪幾列（「第二度灼傷」不含其他度數）


class Search:
    def __init__(self, book: Book, score: Callable[[str], float] = lambda _name: 0.0,
                 ticked: Callable[[], Iterable[str]] = lambda: specialty.DEFAULT, reader: Callable[[], Reader | None] = lambda: None) -> None:
        self._book, self._score, self._ticked, self._reader = book, score, ticked, reader

    # ── 一個詞對上哪些代碼 ──
    def _codes(self, token: str) -> dict[int, int]:
        plain, book = token.replace(".", ""), self._book
        found: dict[int, int] = {}
        if _ICD10.fullmatch(token):
            found = {n: int(code != plain) for n, code in enumerate(book.plain) if code.startswith(plain)}
        if _ICD9.fullmatch(token):
            start = " " + plain
            for n, text in enumerate(book.old_text):
                if start in text:
                    found.setdefault(n, 0 if f"{start} " in text + " " else 1)
        return found

    def _latin(self, token: str) -> dict[int, int]:
        start, word, term = f" {token}", f" {token} ", f"| {token} |"
        found = {n: 0 if term in text else 1 if word in text else 2
                 for n, text in enumerate(self._book.latin_text) if start in text}
        if len(token) < 4 and 0 in found.values():              # 「AD」是縮寫，不是 adult、addiction 的開頭
            return {n: far for n, far in found.items() if far < 2}
        return found

    def _chinese(self, token: str) -> dict[int, int]:
        term = f"|{token}|"
        found = {}
        for n, text in enumerate(self._book.chinese_text):
            if token in text:
                own = text[:text.index("||")] + "|"
                found[n] = 0 if term in own else 1 if token in own else 4
        return found

    def _site(self, token: str, wanted: int, main: int) -> dict[int, int]:
        """名稱有寫部位的看部位（「右手」不會找到右手肘），沒寫的才看有沒有這個字。"""
        found = {}
        for n, (mask, text) in enumerate(zip(self._book.sites, self._book.chinese_text, strict=True)):
            if mask & wanted:
                found[n] = 2 if not mask & main else 0 if token in text else 1
            elif not mask and token in text:
                found[n] = 1
        return found

    def _one(self, token: str) -> dict[int, int]:
        if not "一" <= token[0] <= "鿿":
            found = self._codes(token)
            if len(token) > 2 and found:
                return found
            return {n: far + 2 * bool(found) for n, far in self._latin(token).items()} | found      # 「C7」也可能是第七頸椎
        wanted, main = sites.from_word(token)
        return self._site(token, wanted, main) if wanted else self._chinese(token)

    def known_as(self, name: str, query: str) -> str:
        """是用哪個俗名找到的；正式名稱裡就有的回空字串。`name` 同 `Found.items`。"""
        book = self._book
        n = book.members[name[1:]][0] if name.startswith("@") else book.row[name]
        own = f"{words.clean(book.chinese[n])} {book.english[n].lower()}"
        if name.startswith("@"):
            own += words.clean(catalog.GROUP[name[1:]].name)
        for token in words.tokens(query):
            if token not in own and not sites.from_word(token)[0]:
                found = [alias for alias in book.aliases.get(n, ()) if token in words.clean(alias)]
                if found:
                    return min(found, key=len)
        return ""

    # ── 官方英文索引 ──
    @cached_property
    def _term_lines(self) -> list[tuple[str, str]]:
        return [(f" {term}", code) for term, code in self._book.terms] + [(f" {one.name} ", one.codes[0]) for one in self._book.more_english]

    def _abbreviated(self, query: str) -> list[str]:
        """縮寫可能的意思，皮膚科的在前面。"""
        name = query.strip().upper()
        ours = (*catalog.SHORT.get(name, ()), *shorthand.everywhere(query, self._ticked()), *shorthand.everywhere(query))
        others = (code for code in self._short.get(name, ()) if code not in ours)
        return [*dict.fromkeys(ours), *sorted(others, key=lambda code: not self._book.skin[self._book.row[code]])]

    def _is_called(self, name: str, query: str) -> bool:
        """俗名表裡就有這個寫法（不是剛好開頭一樣）。"""
        return query.strip().lower() in (alias.lower() for alias in self._book.aliases.get(self._first_row(name), ()))

    @cached_property
    def _short(self) -> dict[str, tuple[str, ...]]:
        return {one.name: one.codes for one in self._book.more_short}

    @cached_property
    def _reviewed(self) -> dict[str, tuple[str, ...]]:
        """逐條審過的病名 → 代碼（要看部位的是那一組）；有好幾種意思的全部列出來。"""
        book = self._book
        found = {words.clean(name): tuple(codes.split()) for name, codes in reviewed.many().items()}
        for code, said in reviewed.rows():
            group = book.groups[book.row[code]]
            found |= dict.fromkeys(map(words.clean, said), (f"@{group}" if group else code,))
        return found

    def _listed(self, tokens: list[str]) -> dict[int, int]:
        """用索引裡的同義詞、舊病名找；打到一半也行。多出來的字越少越準。"""
        starts = [f" {words.latin(token).strip()}" for token in tokens]
        found: dict[int, int] = {}
        for text, code in self._term_lines:
            if all(start in text for start in starts):
                n = self._book.row[code]
                found[n] = min(found.get(n, 99), 1 + text.count(" ") - len(starts))
        return found

    def _english_site(self, query: str) -> dict[int, int]:
        """「cellulitis of left leg」：病名對上、部位也對上的。"""
        rest, mask = sites.split_english(query)
        found = self._all(words.tokens(rest)) if mask and rest else {}
        on = {n: (self._book.sites[n] & mask).bit_count() for n in found}
        most = max(on.values(), default=0)                      # 打的是腿：整條腿的在前面，腳趾的在後面
        return {n: far + bool(self._book.sites[n] & ~mask) + (on[n] < most) for n, far in found.items() if on[n]}

    # ── 全部的詞 ──
    def _all(self, tokens: Iterable[str]) -> dict[int, int]:
        total: dict[int, int] | None = None
        for token in tokens:
            one = self._one(token)
            total = one if total is None else {n: far + one[n] for n, far in total.items() if n in one}
            if not total:
                return {}
        return total or {}

    def _split(self, token: str) -> list[str]:
        """「右腳蜂窩組織炎」「慢性濕疹」這種黏在一起的，拆成都找得到的兩段。"""
        if not "一" <= token[0] <= "鿿":
            return [token]
        for size in range(len(token) - 1, 0, -1):               # 部位在前或在後
            for site, rest in ((token[:size], token[size:]), (token[-size:], token[:-size])):
                if len(rest) > 1 and sites.from_word(site)[0] and self._all((site, rest)):
                    return [site, rest]
        for cut in sorted(range(2, len(token) - 1), key=lambda n: abs(n - len(token) / 2)):
            if self._all((token[:cut], token[cut:])):
                return [token[:cut], token[cut:]]
        return [token]

    @cached_property
    def _vocabulary(self) -> tuple[list[str], list[str]]:
        """拼錯時拿來比對的字：皮膚科的英文字，以及中文名稱與俗名。"""
        book = self._book
        latin: set[str] = set()
        chinese: set[str] = set()
        for n, skin in enumerate(book.skin):
            if (skin or n in book.aliases) and not book.groups[n]:
                latin.update(book.latin_text[n].split())
                chinese.update(book.chinese_text[n].split("||")[0].split("|"))
        for rows in book.members.values():
            latin.update(book.latin_text[rows[0]].split())
            chinese.update(book.chinese_text[rows[0]].split("||")[0].split("|"))
        return [w for w in latin if len(w) > 3], [w for w in chinese if 1 < len(w) < 13]

    def _similar(self, token: str) -> str:
        han = "一" <= token[0] <= "鿿"
        if len(token) < (2 if han else 4):
            return token
        if not han and len(token) == 4:                         # 四個字母多半是縮寫，只修前後顛倒的
            return next((w for w in self._vocabulary[False] if sorted(w) == sorted(token)), token)
        close = difflib.get_close_matches(token, self._vocabulary[han], 5, 0.6 if han else 0.75)      # 最像的在前面
        if han:
            return min(close, key=lambda word: abs(len(word) - len(token))) if close else token
        return min(close, key=lambda word: word[0] != token[0]) if close else token         # 第一個字母通常不會打錯

    def _unglued(self, token: str) -> str:
        """漏打空格的兩個字：「atopicdermatitis」。"""
        known = set(self._vocabulary[False]) if len(token) > 8 and token.isalpha() else set()
        return next((f"{token[:cut]} {token[cut:]}" for cut in range(len(token) - 4, 3, -1) if token[:cut] in known and token[cut:] in known), "")

    def _named(self, query: str) -> dict[int, int]:
        """照著官方名稱打的（「第7/8胸椎」這種有數字的），或打的是分類的名稱：列出底下的代碼。"""
        book, text = self._book, " ".join(unicodedata.normalize("NFKC", query).split())
        if found := {n: int(name != text) for n, name in enumerate(book.chinese) if text in name}:
            return found
        parts = [part if "一" <= part[0] <= "鿿" else f" {part}" for part in words.tokens(query)]
        match = [code for code, name in book.headings if all(part in name for part in parts)]
        # 同一支只留最上面那一層
        return {n: 1 for code in match if not any(code != other and code.startswith(other) for other in match) for n in book.under(code)}

    def _relaxed(self, typed: dict[str, str]) -> tuple[dict[int, int], str]:
        tokens = [part for token in typed for part in ([token] if self._one(token) else self._split(token))]
        if found := self._all(tokens):
            return found, ""
        fixed = [token if self._one(token) else self._similar(token) for token in tokens]
        if fixed != tokens and (found := self._all(fixed)):
            return found, f"找不到完全一樣的，改找「{' '.join(typed.get(t, t) for t in fixed)}」。"
        known = [token for token in fixed if self._one(token)]
        if len(known) == len(fixed):                            # 每個詞都有，只是沒有同時符合的
            known = min(([t for t in known if t != drop] for drop in known), key=self._too_loose)
        found = self._all(known)
        return found, f"沒有全部符合的，先列出「{' '.join(typed.get(t, t) for t in known)}」。" if found else ""

    def _too_loose(self, tokens: list[str]) -> tuple[bool, bool, int]:
        """拿掉一個詞之後剩下的好不好用：不能只剩部位，要找得到，越少越準。"""
        found = len(self._all(tokens))
        return all(sites.from_word(t)[0] for t in tokens), not found, found

    def find(self, query: str, visits: str = "A", limit: int = 200) -> Found:
        """`visits`：外傷代碼要列哪一種照護；空字串是全部。

        打的是一整個病名時，用讀病歷的同一套規則解讀，兩邊的答案才會一樣；它認得的排最前面，其他照舊列在後面。
        """
        query = self._tidy(query)
        first = self._as_in_a_note(query)
        result = self._find(query, visits, limit, relax=not first)
        if usual := _PLAIN.get(words.clean(query)):             # 名稱裡剛好有這幾個字的病不能排在前面
            result = replace(result, items=[*usual, *(name for name in result.items if name not in usual)][:limit])
        if not first or result.items[:1] == first[:1]:
            return result
        items = [*first, *(name for name in result.items if name not in first)]
        return replace(result, items=items[:limit], total=max(result.total, len(items)), note="" if result.note != _MANY else _MANY)

    def _tidy(self, query: str) -> str:
        """「r/o」「susp」「？」不是病名的一部分；代碼中間多打了空格也認得。"""
        code = _SPACED.fullmatch(query)
        if code and " " in query.strip() and (joined := code[1] + code[2] + (f".{code[3]}" if code[3] else "")) and self._codes(joined.lower()):
            return joined
        short = _UNSURE_END.sub("", _UNSURE.sub(" , ", query)).strip(" ,;")
        return re.sub(r"\s*,[\s,]*", ", ", short) if short else query

    def _as_in_a_note(self, query: str) -> list[str]:
        """把打的字當成病歷上的診斷來讀；審過的寫法、縮寫、代碼照原來的搜尋。"""
        reader, query = self._reader(), query.strip()
        if reader is None or len(query) < 3 or words.clean(query) in self._reviewed or query.upper() in catalog.SHORT or any(_ICD10.fullmatch(t) or _ICD9.fullmatch(t) for t in words.tokens(query)):
            return []
        book, found = self._book, reader.name(query, tuple(self._ticked()))
        placed = places.mentioned(query)
        return list(dict.fromkeys(code if placed or not (group := book.groups[book.row[code]]) else f"@{group}" for code in found))

    def _find(self, query: str, visits: str = "A", limit: int = 200, relax: bool = True) -> Found:
        """`relax`：沒有全部符合的時候，要不要放寬（改拼字、拿掉一個詞）。"""
        typed = words.tokens(query)
        tokens = list(typed)
        if not tokens:
            return Found([], 0)
        found, note = self._all(tokens), ""
        placed = any(sites.from_word(t)[0] or _ICD10.fullmatch(t) or _ICD9.fullmatch(t) for t in tokens)
        if not found:
            found = self._named(query)
        latin = all(token.isascii() for token in tokens)
        said = self._reviewed.get(words.clean(query), ())       # 審過的、自己訂的寫法優先，再來是索引
        meant = said[0] if said else _MEANS.get(words.clean(query))
        exact = meant or (self._book.by_term.get(words.bag(query)) if latin and not placed and words.bag(query) not in general.NOT_FROM_INDEX else None)
        short = self._abbreviated(query)
        if not exact and not short:
            exact = self._book.by_more.get(words.bag(query) if latin else words.clean(query)) if len(query) > 2 else None
        if not found and latin and not exact and (found := self._english_site(query)):
            placed = True
        if not found and latin:
            found = self._listed(tokens)
        if relax and not found and not exact and not short and latin:                   # 拼錯的英文：改對之後重找一次
            fixed = [token if self._one(token) else self._unglued(token) or self._similar(token) for token in tokens]
            if fixed != tokens and (better := self._find(" ".join(fixed), visits, limit)).items and not better.note:
                return replace(better, note=f"找不到完全一樣的，改找「{' '.join(typed.get(t, t) for t in fixed)}」。")
        if relax and not found and not exact and not short and latin and not placed and (several := self._several(query, visits, limit)):
            return several
        if relax and not found and not exact and not short and latin:      # 「AK on forehead」：這個病的代碼不分部位
            rest, mask = sites.split_english(query)
            rest = " ".join(part for part in rest.split() if part.lower() not in _LITTLE)
            if mask and rest and (better := self._find(rest, visits, limit)).items and not better.note:
                return replace(better, note=f"這個診斷的代碼不分部位，改找「{rest}」。")
        if relax and not found and not exact and not short:
            found, note = self._relaxed(typed)
            placed = placed or any(sites.from_word(part)[0] for t in tokens for part in self._split(t))
        book, codes = self._book, self._book.codes
        # 整句就是一個俗名（「hand foot mouth」「帶狀疱疹後神經痛」）最準
        if len(tokens) > 1 and tokens[0].isascii():
            whole = f"| {' '.join(tokens)} |"
            found = {n: 0 if whole in book.latin_text[n] else far + 1 for n, far in found.items()}
        matched: dict[str, set[int]] = {}
        for n in found:
            matched.setdefault(book.groups[n], set()).add(n)
        present = {visit(codes[n]) for n in found}
        typed_full = any(len(token.replace(".", "")) == 7 and _ICD10.fullmatch(token) for token in tokens)
        if visits and not typed_full and visits in present:
            found = {n: far for n, far in found.items() if visit(codes[n]) in ("", visits)}
        items = self._arranged(found, len(tokens) == 1, collapse=not placed)
        if exact:                                               # 索引上就是這個病名：排第一；已經有更常用的在前面就排第二
            items = [name for name in items if name != exact]
            # 使用者自己常用的、第一頁的常用診斷，或俗名表寫的是別類的病：照原來的排第一；自己訂的寫法不讓
            first = [name for name in items[:1] if self._score(name) > self._score(exact) or found.get(self._first_row(name)) == 0
                     and not meant and (name in _FIRST or name[:3] != exact[:3])]
            items = [*first, exact, *items[len(first):]]
        front: list[str] = []
        if ours := catalog.SHORT.get(query.strip().upper()) or (said if len(said) > 1 else None):    # 皮膚科常用的縮寫：先列我們的意思
            front = [name if (name := "@" + book.groups[book.row[code]]) in items else code for code in ours]
            items = [*front, *(name for name in items if name not in front and name not in ours)]
            note = note or (_MANY if len(items) > 1 else "")
        mine = shorthand.everywhere(query, self._ticked())      # 勾選的科別的意思先列
        ours = list(dict.fromkeys((*mine, *shorthand.everywhere(query))))
        if front and mine and specialty.SKIN not in self._ticked():             # 沒有勾皮膚科：勾選的科別在前面
            front = []
        first_is_ours = bool(items) and (items[0] in mine or bool(specialty.of(self._book.codes[self._first_row(items[0])]) & (set(self._ticked()) - {specialty.GENERAL})))
        if ours := [code for code in ours if code not in items[:max(1, len(front))] or mine and not front and not first_is_ours]:     # 其他科的意思接在後面，再來才是「開頭像」的
            n = len(front) or int(bool(items) and (first_is_ours or not mine) and (items[0] == exact or self._is_called(items[0], query)))
            items = [*items[:n], *(code for code in ours if code not in items[:n]), *(name for name in items[n:] if name not in ours)]
            note = note or (_MANY if len(ours) > 1 else "")
        if extra := [code for code in short if code not in items and "@" + book.groups[book.row[code]] not in items]:
            note = note or (_MANY if len(items) + len(extra) > 1 else "")
            items += extra
        only = {name: frozenset(matched[name[1:]]) for name in items[:limit]
                if name[0] == "@" and 0 < len(matched.get(name[1:], ())) < len(book.members[name[1:]])}
        return Found(items[:limit], len(items), note, "".join(v for v in "ADS" if v in present), only)

    def _several(self, query: str, visits: str, limit: int) -> Found | None:
        """「psoriasis with psoriatic arthritis」這種一次打好幾個診斷：每一個都找得到才分開列，輪流放。"""
        spelled = " ".join(words.spelled_out(query.lower().split()))
        if spelled != " ".join(query.lower().split()) and (whole := self._find(spelled, visits, limit)).items and not whole.note:
            return whole
        parts = [part.strip() for part in _AND.split(query) if part.strip()]
        if not 1 < len(parts) < 5:
            return None
        each = [self._find(part, visits, limit) for part in parts]
        if any(not one.items or one.note and one.note != _MANY for one in each):
            return None
        items = list(dict.fromkeys(name for row in zip_longest(*(one.items for one in each)) for name in row if name))
        return Found(items[:limit], len(items), f"分開找「{'」「'.join(parts)}」。", "".join(v for v in "ADS" if any(v in one.visits for one in each)),
                     {name: rows for one in reversed(each) for name, rows in one.only.items()})

    def _first_row(self, name: str) -> int:
        return self._book.members[name[1:]][0] if name[0] == "@" else self._book.row[name]

    def _arranged(self, found: dict[int, int], single: bool, collapse: bool) -> list[str]:
        book, count = self._book, {}
        for n in found:
            count[book.groups[n]] = count.get(book.groups[n], 0) + 1
        score = self._score

        def order(n: int) -> tuple:
            code, group, skin = book.codes[n], "@" + book.groups[n], book.skin[n]
            return (found[n] + (0 if skin or single and not found[n] else 2) + 3 * bool(only_old(code)),
                    0 if code in _USUAL and not found[n] else 2 - skin,
                    -score(code) - (score(group) if collapse else 0),
                    min(_COMMON.get(code, 999), _COMMON.get(group, 999)),
                    ("nspecified" in book.english[n]) == skin,          # 其他科沒說清楚細節時，先給「未明示」的那個
                    len(book.chinese[n]) if not book.groups[n] else 0, "E0Z" + code[3:] if code.startswith("E11") else code)      # 沒說哪一型糖尿病：第二型在前

        items: dict[str, None] = {}
        for n in sorted(found, key=order):
            group = book.groups[n]
            items["@" + group if collapse and group and count[group] >= _COLLAPSE else book.codes[n]] = None
        return list(items)
