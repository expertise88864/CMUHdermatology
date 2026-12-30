# -*- coding: utf-8 -*-
"""向院方的醫師掛號頁（reg52）預約一節門診。

使用者定案（2026-12-23）：點醫師的一節門診，輸入身分證或病歷號和生日，核對後由程式送出。
病人資料只放在送往院方的加密連線裡：不存檔、不寫紀錄、例外訊息也不帶出去。
送出最多一次；沒收到回覆時不知道有沒有掛到，絕不自動重送。
"""
from __future__ import annotations

import html
import http.client
import re
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Callable
from urllib.parse import quote_from_bytes, urlencode, urlsplit

HOST = "appointment.cmuh.org.tw"
PAGE = f"https://{HOST}/cgi-bin/reg52.cgi"
#: 院方查詢、取消掛號的網頁。要勾「我不是機器人」，所以只幫忙打開，由使用者自己查和取消，不由程式送
RECORDS_PAGE = "https://www.cmuh.cmu.edu.tw/OnlineAppointment/RegQuery?flag=second"
_SEND = {"台中": f"https://{HOST}/cgi-bin/reg02.cgi", "東區": f"https://{HOST}/cgi-bin/fh1/reg02.cgi"}
_SESSIONS = {"上午": "1", "下午": "2", "晚上": "3"}
#: 院方網頁選那一節時會先跳的提醒。不認得的（例如視訊診）要多填資料，這裡不做
_PLAIN, _PAID = "NoTelemedicine", "confirmAesthetic"
_TIMEOUT = 25

_BROKEN = (OSError, ValueError, http.client.HTTPException)

Get = Callable[[str], str]


class NotBooked(Exception):
    """確定沒有送出；訊息可以直接給使用者看。"""


class Unreachable(NotBooked):
    """連不上，或讀不到院方網頁：等一下再問，可能就可以了。"""


class Unsure(Exception):
    """已經送出，但不知道有沒有掛到。"""


@dataclass(frozen=True)
class Slot:
    """院方網頁上可以掛的一節。"""
    value: str      # 例：1151228#1#D28592
    location: str   # 台中 / 東區
    paid: bool      # 自費美容門診


@dataclass(frozen=True)
class Reply:
    """院方網頁的回覆。`more`：網頁還要再填或再按一次，這裡沒辦法接著做。"""
    text: str
    more: bool


@dataclass(frozen=True)
class Ticket:
    """院方明確說掛到的一節。"""
    number: str     # 掛號號碼
    room: str       # A101診
    place: str      # 第一醫療大樓1樓
    patient: str    # 院方遮過的姓名和病歷號，給使用者核對有沒有掛錯人


def page_address(doc_no: str) -> str:
    return f"{PAGE}?{urlencode({'DocNo': doc_no})}"


# ── 檢查輸入 ─────────────────────────────────────────────────────────
_LETTERS = {letter: n for n, letter in enumerate("ABCDEFGHJKLMNPQRSTUVXYWZIO", 10)}


def _id_adds_up(text: str) -> bool:
    first = _LETTERS[text[0]]
    digits = [first // 10, first % 10, *map(int, text[1:])]
    return sum(d * w for d, w in zip(digits, (1, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1), strict=True)) % 10 == 0


def clean_patient(typed: str) -> tuple[str, str]:
    """(要送出的字, 種類)。格式不對時說明哪裡不對。"""
    text = re.sub(r"[\s-]", "", typed.translate(str.maketrans("０１２３４５６７８９", "0123456789"))).upper()
    if not text:
        raise NotBooked("請輸入身分證字號或病歷號碼。")
    if re.fullmatch(r"\d{1,10}", text, re.ASCII):
        return text, "病歷號碼"
    if re.fullmatch(r"[A-Z][1289]\d{8}", text, re.ASCII):
        if not _id_adds_up(text):
            raise NotBooked("身分證字號的檢查碼不對，請再看一次有沒有打錯。")
        return text, "身分證字號"
    if re.fullmatch(r"[A-Z][A-D]\d{8}", text, re.ASCII):
        return text, "居留證號碼"
    raise NotBooked("身分證字號是 1 個英文字加 9 個數字；病歷號碼只有數字，最多 10 位。")


def clean_birthday(month: str, day: str) -> tuple[str, str]:
    try:
        found = date(2000, int(month), int(day))        # 2000 年有 2/29
    except (ValueError, OverflowError):
        raise NotBooked("請輸入生日的月和日，例如 1 月 5 日。") from None
    return f"{found.month:02d}", f"{found.day:02d}"


def clean_birth_date(year: str, month: str, day: str, today: date) -> tuple[str, str, str]:
    """(民國年, 月, 日)。查詢頁要整個生日；四位數當成西元年。"""
    try:
        typed = int(year)
        found = date(typed if typed > 999 else typed + 1911, int(month), int(day))
    except (ValueError, OverflowError):
        raise NotBooked("請輸入完整的生日，例如 65 年 10 月 9 日。") from None
    if not 1911 < found.year or found > today:
        raise NotBooked("生日的年不對，請再看一次。")
    return str(found.year - 1911), f"{found.month:02d}", f"{found.day:02d}"


# ── 取消的期限 ───────────────────────────────────────────────────────
# 院方「如何掛號」頁（2026-12-24 查）：開診前才能取消；預約未到三次只能現場掛號。
_STARTS = {"上午": time(8, 30), "下午": time(13, 30), "晚上": time(18, 30)}
CANCEL_RULE = "開診前才能取消：上午 8:30、下午 1:30、晚上 6:30。\n沒取消也沒去滿三次，之後只能現場掛號。"
PHONE = "也可以打人工掛號 04-22056631，週一到週五 8:00–17:00，週六到 12:00。"


def cancel_note(day: date, session: str, now: datetime) -> str:
    """剛才點的這一節還來不來得及取消。"""
    start = _STARTS.get(session)
    if start is None:
        return ""
    which = f"{day.month}/{day.day} {session}這一節"
    if now >= datetime.combine(day, start):
        return f"{which}已經過了取消時間。"
    return f"{which}，最晚要在 {day.month}/{day.day} {start:%H:%M} 以前取消。"


# ── 院方網頁 ─────────────────────────────────────────────────────────
def _place_of(tag: str) -> str:
    found = re.search(r"""\blocation\s*=\s*["']?([^\s"'>]+)""", tag, re.IGNORECASE)
    return found[1] if found else ""


def _same_doctor(one: str, other: str) -> bool:
    """「D12345」「12345」是同一位；六個數字的就是完整代號。"""
    plain = [code.strip().upper().removeprefix("D").lstrip("0") for code in (one, other)]
    return plain[0] == plain[1] and (len(one.strip()) < 6 or len(other.strip()) < 6 or one.strip().upper() == other.strip().upper())


def find_slot(page: str, day: date, session: str, east: bool = False, doc_no: str = "") -> Slot:
    """在院方剛給的網頁裡找這一節；找不到、已停止或這裡不能處理時說明原因。"""
    wanted = f'value="{day.year - 1911}{day:%m%d}#{_SESSIONS.get(session, "?")}#'
    tags = [tag for tag in re.findall(r"<input\b[^>]*>", page, re.IGNORECASE)
            if re.search(r"""name=["']?sResult\b""", tag) and wanted in tag
            and (_place_of(tag) == "東區") == east]
    if 'name="CrtIdno"' not in page:
        raise Unreachable("院方掛號網頁現在打不開，或格式改了。請改用院方網頁。")
    if not tags:
        raise NotBooked("院方網頁上沒有這一節，可能休診或還沒開放。")
    if len(tags) > 1:
        raise NotBooked("這個時段有兩個以上的診，請到院方網頁選。")
    tag = tags[0]
    if re.search(r"\bdisabled\b", tag, re.IGNORECASE):
        raise NotBooked("這一節已經停止網路掛號（額滿、止掛或時間已過）。")
    location = _place_of(tag)
    asks = re.search(r"onclick=\"(\w+)\(", tag, re.IGNORECASE)
    if location not in _SEND or not asks or asks[1] not in (_PLAIN, _PAID):
        raise NotBooked("這一節要在院方網頁多填資料，請到院方網頁掛。")
    value = re.search(r'value="([^"]+)"', tag)
    assert value is not None
    if doc_no and not _same_doctor(value[1].split("#")[2], doc_no):
        raise NotBooked("院方網頁上這一節寫的是另一位醫師，請到院方網頁確認。")
    return Slot(value[1], location, asks[1] == _PAID)


def read_reply(page: str) -> Reply:
    more = bool(re.search(r"<input\b[^>]*type=[\"']?(?:submit|text|radio|checkbox|password)", page, re.IGNORECASE))
    text = re.sub(r"(?is)<(script|style|head)\b.*?</\1\s*>|<!--.*?-->", " ", page)
    said = re.findall(r"""alert\(\s*["'](.*?)["']\s*\)""", page)
    text = re.sub(r"(?i)<(?:br|/p|/div|/tr|/h\d|/li)\b[^>]*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text)).replace("\xa0", " ")
    lines = [re.sub(r"\s+", " ", line).strip() for line in [*said, *text.split("\n")]]
    return Reply("\n".join(line for line in lines if line)[:1200], more)


def ticket(reply: Reply, slot: Slot) -> Ticket | None:
    """回覆說「預約掛號成功」，而且日期、時段、醫師都是剛才送出的那一節，才算掛到；差一項就是 None，讓使用者自己看原文。"""
    lines = [re.sub(r"\s", "", line).translate(str.maketrans("０１２３４５６７８９：", "0123456789:")) for line in reply.text.split("\n")]
    said = {name: value for name, colon, value in (line.partition(":") for line in reversed(lines)) if colon}
    day, session, doc_no = slot.value.split("#")
    date_said = re.fullmatch(r"(\d{3})年(\d{1,2})月(\d{1,2})日", said.get("日期", ""))
    number = re.match(r"\d+", said.get("掛號", ""))
    if (reply.more or not any("預約掛號成功" in line for line in lines) or not date_said or not number
            or f"{date_said[1]}{int(date_said[2]):02d}{int(date_said[3]):02d}" != day
            or _SESSIONS.get(said.get("時段", "")) != session or not said.get("醫師", "").endswith(f"({doc_no})")):
        return None
    patient = "　".join(filter(None, (said.get("姓名"), f"病歷號 {said['病歷號']}" if said.get("病歷號") else "")))
    return Ticket(number[0], said.get("診間", ""), said.get("看診地點", ""), patient)


def refusal(reply: Reply) -> str:
    """院方說「掛號失敗」時的原因，例如「重複掛號」；不是失敗就是空字串。"""
    found = re.search(r"掛號失敗[^\n]*?(?:錯誤)?原因\s*[:：]\s*([^\n]+)", reply.text)
    if found:
        return found[1].strip(" .…。!！") or "院方沒有說明原因"
    return "院方沒有說明原因" if "掛號失敗" in reply.text else ""


class _StayHere(urllib.request.HTTPRedirectHandler):
    """只跟著院方同一台主機轉址，不把資料帶到別的地方。"""

    moved = False               # 院方已經回覆過（要我們換一頁）

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        there = urlsplit(newurl)
        if there.scheme != "https" or there.hostname != HOST:
            raise urllib.error.HTTPError(HOST, code, "redirected away", headers, fp)
        self.moved = True
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url: str) -> str:
    """一定驗證對方是院方的憑證。不用 requests：它的除錯紀錄會寫出整個網址。"""
    stay = _StayHere()
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()), stay)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": PAGE})
    try:
        with opener.open(request, timeout=_TIMEOUT) as answer:
            return answer.read(2_000_000).decode("cp950", "replace")
    except _BROKEN:
        if stay.moved:          # 第一次已經送到院方，是換頁之後才斷線：不能說「沒有送出」
            raise ConnectionAbortedError("lost after the hospital answered") from None
        raise


def open_slot(doc_no: str, day: date, session: str, east: bool = False, get: Get = _get) -> Slot:
    try:
        page = get(page_address(doc_no))
    except _BROKEN:
        raise Unreachable("連不上院方掛號網頁，請稍後再試。") from None
    return find_slot(page, day, session, east, doc_no)


def _never_left(error: BaseException) -> bool:
    """還沒連上就失敗：院方不可能收到。"""
    cause = getattr(error, "reason", error)
    return isinstance(cause, (socket.gaierror, ConnectionRefusedError, ssl.SSLCertVerificationError))


def book(slot: Slot, patient: str, month: str, day: str, get: Get = _get) -> Reply:
    """送出一次。欄位和順序與院方網頁的表單相同。"""
    fields = {"sResult": slot.value, "CrtIdno": patient, "sMonth": month, "sDay": day,
              "Surebtn": "確   定", "Telemedicine": "", "Ttelno": ""}
    query = "&".join(f"{name}={quote_from_bytes(value.encode('cp950'))}" for name, value in fields.items())
    try:
        page = get(f"{_SEND[slot.location]}?{query}")
    except _BROKEN as error:
        if _never_left(error):
            raise NotBooked("連不上院方，沒有送出。請稍後再試。") from None
        raise Unsure from None
    reply = read_reply(page)
    if not reply.text:
        raise Unsure
    return reply
