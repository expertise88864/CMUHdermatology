"""照光醫囑裡的日期：認得哪些寫法、哪一個才是上次照光日、寫回時照原本的寫法。

由 `uvb_dose.py` 使用（2026-12-25 從那裡搬出來，規則沒有改）。認得西元 2026/12/23、20261223，
民國 (115/12/23)、1151223；看起來像日期卻讀不出來的，一律交給醫師，不可以當成沒寫日期。
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

_COMPACT_DATE = r"(?:20\d{2}|1[0-4]\d)(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?!\d|\s*m\s*[jg])"
_ANY_DATE = r"(?:" + _COMPACT_DATE + r"|(?:(?:19|20)\d{2}|1[0-4]\d)[-/.]\d{1,2}[-/.]\d{1,2}(?!\d))"
_DATE_THEN = r"(?:[\(（]?\s*" + _ANY_DATE + r"\s*[\)）]?[\s,，:：]*)"
# [v20.11] 接受帶 paren 跟不帶 paren 兩種:
#   (2026/05/24) — group 1-3
#    2026/05/24  — group 4-6
# [v20.15] 新增民國年支援:
#   (115/05/24)   — group 7-9   (ROC 3-digit year + slash/dash)
#   (1150524)     — group 10-12 (ROC 7-digit concatenated YYYMMDD)
# year 100-150 視為民國年 (對應 AD 2011-2061)
# [2026-12-25] 新增沒有分隔符、也可以沒有括號的寫法 20261223 / 1151223 — group 13-15。
#   以前認不出來，整行被當成「沒寫日期」→ 不看間隔幾天就直接加量，也不更新日期。
_UVB_DATE_RE = re.compile(
    r"[\(（]\s*(\d{4})[-/](\d{1,2})[-/](\d{1,2})\s*[\)）]"     # AD paren
    r"|"
    r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b"                    # AD bare
    r"|"
    r"[\(（]\s*(\d{3})[-/](\d{1,2})[-/](\d{1,2})\s*[\)）]"     # ROC paren slash
    r"|"
    r"[\(（]\s*(\d{3})(\d{2})(\d{2})\s*[\)）]"                  # ROC concat
    r"|"
    r"(?<![A-Za-z\d/.-])(20\d{2}|1[0-4]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d|\s*m\s*[jg])"   # 連寫
)


def _resolve_date_match(date_m) -> Optional[tuple]:
    """[v20.15] _UVB_DATE_RE 有 5 個 alternative，回 (year_ad, month, day) 或 None。

    Group layout:
        1-3:  AD paren  (\\d{4}/\\d{1,2}/\\d{1,2})
        4-6:  AD bare    \\d{4}/\\d{1,2}/\\d{1,2}
        7-9:  ROC paren slash  (\\d{3}/\\d{1,2}/\\d{1,2})    民國年 + 1911
        10-12: ROC concat       (\\d{3}\\d{2}\\d{2})         民國年 + 1911
        13-15: 連寫、沒有括號    20261223（西元）或 1151223（民國）
    """
    g = date_m.groups()
    is_ad = False
    # AD slashed (paren or bare)
    if g[0]:    # AD paren
        y, m, d = int(g[0]), int(g[1]), int(g[2])
        is_ad = True
    elif g[3]:  # AD bare
        y, m, d = int(g[3]), int(g[4]), int(g[5])
        is_ad = True
    elif g[6]:  # ROC paren slash (3-digit)
        roc_y = int(g[6])
        if not (60 <= roc_y <= 200):  # 民國 60-200 = AD 1971-2111
            return None
        y, m, d = roc_y + 1911, int(g[7]), int(g[8])
    elif g[9]:  # ROC concat 7-digit
        roc_y = int(g[9])
        if not (60 <= roc_y <= 200):
            return None
        y, m, d = roc_y + 1911, int(g[10]), int(g[11])
    elif g[12]:
        y, m, d = int(g[12]) + (1911 if len(g[12]) == 3 else 0), int(g[13]), int(g[14])
    else:
        return None
    # [2026-06-23] 4 位數「西元年」< 1911 不是真實病歷的西元年:幾乎都是補零的民國年
    # (例 '0115' = 民國 115 = 2026)。在民國合理範圍就換算成西元;否則視為無法解析(回 None,
    # 呼叫端當『無日期』處理)→ 絕不把當前治療的日期誤判成上古而誤丟(Codex 第 9 輪指出)。
    if is_ad and y < 1911:
        if 60 <= y <= 200:
            y += 1911
        else:
            return None
    return y, m, d


# [UC-02 2026-07-10] 「日期形狀殘跡」偵測 —— 比 _UVB_DATE_RE 寬,用來抓「看起來像日期但沒被
# 解析成功」的殘跡(裸民國 115/7/9、點分隔 2026.7.9、括號 7-8 位純數字/病歷號連寫日期)。有這種
# 殘跡就【不是】真正無日期的 first-time,而是『日期存在但解析不出』→ 走 first-time 會繞過
# TOO_CLOSE/decay/stale 全部間隔防線(昨天照過也照樣 +increase)。
# [codex P2] 限縮到「合理日期範圍」避免誤判量測值:年只收西元 1900-2099 或民國 100-199(_UVB_DATE_RE
#  /_resolve_date_match 實際支援的範圍)、月 1-12、日 1-31。這樣血壓 'BP 120/80/70'(月 80 超範圍)、
#  檢驗 'lab 500/10/20'(年 500 非合理年)都不會被當日期而誤 PARSE_FAIL。
_UNPARSED_DATE_SHAPE_RE = re.compile(
    r"\b(?:(?:19|20)\d{2}|1\d{2})"           # 年:西元 1900-2099 或民國 100-199
    r"[./-](?:0?[1-9]|1[0-2])"                # 月 1-12
    r"[./-](?:0?[1-9]|[12]\d|3[01])\b"        # 日 1-31
    r"|[(（]\s*\d{7,8}\s*[)）]"                 # 括號 7-8 位連寫(日期/病歷號)
    r"|(?<!\d)(?:20\d{6}|1[0-4]\d{5})(?!\d)")    # 沒有括號的連寫,月日不對(20261323)也算


def _has_unparsed_date_shape(segment: str) -> bool:
    """segment 內是否含『看起來像日期但沒被 _UVB_DATE_RE 解析成功』的殘跡。[UC-02]"""
    return bool(_UNPARSED_DATE_SHAPE_RE.search(segment))


def _first_resolvable_date(segment: str, dose_off: int):
    """[UC-02] 回 (date_m, last_date):用 finditer 逐一試,回第一個能解析成合法日期者;優先『劑量
    之後』的日期(典型 'dose (count) on (date)')。原本只試第一個【形狀】match、resolve 失敗就整段
    放棄 → 7-8 位病歷號 (1234567)/壞日期會讓真正合法的 (2026/7/9) 被跳過、整段誤當『無日期』走
    first-time。找不到任何可解析日期回 (None, None)。

    [codex P1] 劑量之後若【出現過】日期形狀但都不可解析(如 'on (2026/2/30)' 二月卅日)→ 不可退回用
    劑量【之前】的日期(那可能是 'since 起始日' 等不相關日期,會把治療時序算錯);安全 fail 交醫師。
    只有劑量之後【完全沒有】任何日期形狀時,才用劑量之前的(罕見 '(date) UVB ...' 寫法)。"""
    post_dose_shape_seen = False
    best_before = None
    for m in _UVB_DATE_RE.finditer(segment):
        after_dose = m.start() >= dose_off
        if after_dose:
            post_dose_shape_seen = True
        ymd = _resolve_date_match(m)
        d = None
        if ymd is not None:
            try:
                d = date(*ymd)
            except (ValueError, TypeError):
                d = None
        if d is None:
            continue
        if after_dose:
            return m, d            # 劑量之後、可解析 → 直接用(最典型)
        if best_before is None:
            best_before = (m, d)   # 劑量之前第一個可解析的,僅在「劑量之後完全無日期形狀」時才用
    if post_dose_shape_seen:
        return None, None          # 劑量之後有(被 _UVB_DATE_RE 認出的)日期形狀但都壞 → 安全 fail
    # [codex P1-2] 劑量之後即使 _UVB_DATE_RE 沒認出(不支援格式:點分隔 2026.7.9、裸民國),仍可能
    #  有日期 → 用更寬的形狀偵測;有 → 不可退回劑量【之前】的日期(那可能是 since 起始日,會把治療
    #  時序算錯)。安全 fail 交醫師。
    if _UNPARSED_DATE_SHAPE_RE.search(segment, dose_off):
        return None, None
    return best_before if best_before else (None, None)


# [2026-12-25 使用者實機] 日期寫在最後：「UVB: 330 mj/cm2, add 30 each time, MAX: 1000 mj/cm2 (日期)」。
#   以前只讀到 MAX 的數字為止 → 當成沒寫日期：直接加量、不看間隔，日期也留著舊的。
#   MAX 和日期之間只能有單位、次數和 on／last 這類字；寫別的（回診日、檢查日）就不是照光日期。
_BEFORE_LAST_DATE_RE = re.compile(
    r"\s*(?:m\s*j(?:\s*/\s*cm\s*(?:\^?\s*2|²)?)?)?[\s,，.;；]*(?:[(（]\s*\d{1,3}\s*[)）])?[\s,，]*"
    r"(?:(?:on|at|last(?:\s+(?:time|dose|date))?|date|日期|上次)\b)?[\s:：]*", re.IGNORECASE)
_NEXT_TREATMENT_RE = re.compile(r"excimer|\bUVB|phototherapy|\bUV\b|\bPDT\b|laser|雷射", re.IGNORECASE)


def _with_date_after_max(text: str, dose_start: int, max_end: int, line_end: int) -> int:
    """劑量到 MAX 之間沒有日期、MAX 後面緊接著日期時，回那個日期的結尾；否則原樣回 max_end。"""
    if _UVB_DATE_RE.search(text, dose_start, max_end) or _UNPARSED_DATE_SHAPE_RE.search(text, dose_start, max_end):
        return max_end
    lead = _BEFORE_LAST_DATE_RE.match(text, max_end, line_end)
    found = _UVB_DATE_RE.match(text, lead.end() if lead else max_end, line_end)
    return found.end() if found and _first_resolvable_date(found.group(0), 0)[0] else max_end


def _date_left_unread(text: str, max_end: int, today: date) -> bool:
    """當成「沒寫日期」之前再看一次：同一行 MAX 後面還有今天以前、或看不懂的日期 → 不能當沒寫。

    以後的日期（回診、下次）不算；換成別的治療之後的日期也不算。"""
    line_end = text.find("\n", max_end)
    rest = text[max_end:line_end if line_end >= 0 else len(text)]
    following = _NEXT_TREATMENT_RE.search(rest)
    rest = rest[:following.start()] if following else rest
    for found in _UVB_DATE_RE.finditer(rest):
        try:
            if date(*(_resolve_date_match(found) or (0, 0, 0))) > today:
                rest = rest[:found.start()] + " " * len(found.group(0)) + rest[found.end():]
                continue
        except ValueError:
            pass
        return True
    return _has_unparsed_date_shape(rest)


def _today_in_format(today: date, sample_text: str) -> str:
    """[v20.15] 把 today 格式化成跟 sample_text 一樣的 format。

    sample_text 是 _UVB_DATE_RE 的原 match (e.g. "(115/05/24)" / "(1150524)" /
    "(2026/05/24)" / "2026/5/24")。

    支援格式:
      - AD slashed: 2026/5/24 → 2026/05/26
      - AD paren: (2026/5/24) → (2026/05/26)
      - ROC slashed: (115/05/24) → (115/05/26)
      - ROC concat 7-digit: (1150524) → (1150526)
      - AD concat 8-digit: 20260524 → 20260526
      - 全形 paren: （115/05/24）→（115/05/26）
    """
    stripped = sample_text.strip()
    has_paren_full = stripped.startswith("（")
    has_paren_half = stripped.startswith("(")
    inner = stripped.strip("()（）").strip()
    sep = "-" if "-" in inner else "/"

    if "-" not in inner and "/" not in inner:
        # 連寫：8 位是西元 YYYYMMDD，7 位是民國 YYYMMDD
        year = f"{today.year}" if len(inner) == 8 else f"{today.year - 1911:03d}"
        body = f"{year}{today.month:02d}{today.day:02d}"
    else:
        year_part = inner.split(sep)[0]
        if len(year_part) == 3:
            # ROC slashed (3-digit year)
            roc_y = today.year - 1911
            body = f"{roc_y:03d}{sep}{today.month:02d}{sep}{today.day:02d}"
        else:
            # AD slashed (4-digit year)
            body = f"{today.year}{sep}{today.month:02d}{sep}{today.day:02d}"

    if has_paren_full:
        return f"（{body}）"
    if has_paren_half:
        return f"({body})"
    return body
