"""值班定時打卡用到的打卡網頁操作。登入和健康宣告沿用 `autoclock` 的做法，由它傳進來。"""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

from selenium.common.exceptions import TimeoutException, UnexpectedAlertPresentException, WebDriverException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from cmuh_common.date_utils import parse_roc_date_str

from .duty_plan import IN

Swipe = tuple[datetime, str]                # (網頁記錄的時間, 上班或下班)

_ROWS = """
var rows = document.querySelectorAll("#Gv_attppre tbody tr"), out = [];
for (var i = 1; i < rows.length; i++) {
    var c = rows[i].querySelectorAll("td");
    if (c.length >= 3) out.push([c[0].innerText, c[1].innerText, c[2].innerText]);
}
return out;"""
_RECEIVED = "return performance.timing.responseEnd;"
_SERVER_DATE = """
var x = new XMLHttpRequest(); x.open("HEAD", location.href, false); x.send();
return x.getResponseHeader("Date");"""


class DutyRefused(Exception):
    """帳號或密碼不對。不可以重試，會把帳號鎖住。"""


class NotPressed(Exception):
    """網頁閒置太久、已經登出，這一下確定沒有打到，可以馬上重來。"""


def web_time(text: str, near: datetime) -> datetime | None:
    """打卡網頁上的時間（例：115年12月23日 18:00:25）。沒有寫到秒就回 None，拿來比對不夠準。"""
    found = re.search(r"(上午|下午)?\s*(\d{1,2})\s*[:時]\s*(\d{1,2})\s*[:分]\s*(\d{1,2})", text)
    if not found:
        return None
    hour = int(found[2])
    if found[1]:
        hour = hour % 12 + (12 if found[1] == "下午" else 0)
    try:
        shown = near.replace(hour=hour, minute=int(found[3]), second=int(found[4]), microsecond=0)
    except ValueError:
        return None
    # 只比時刻：半夜前後兩邊的日期可能差一天
    return min((shown + timedelta(days=n) for n in (-1, 0, 1)), key=lambda t: abs(t - near))


def leave_page(driver: Any) -> None:
    """離開打卡網頁，下一次再重新登入。"""
    for _ in range(2):                      # 訊息已經跳出來時，第一次只會把它關掉
        try:
            driver.get("about:blank")
            return
        except UnexpectedAlertPresentException:
            continue
        except Exception:  # noqa: BLE001  收尾用的，不能因此沒把瀏覽器還回去
            logging.debug("離開打卡網頁失敗", exc_info=True)
            return


def click_to_clock(driver: Any, button: Any) -> None:
    """按「執行刷卡」。網頁已經閒置登出的話，這一下確定沒有打到。"""
    try:
        driver.execute_script("arguments[0].click();", button)
    except UnexpectedAlertPresentException as exc:
        if "閒置" in (exc.alert_text or ""):
            raise NotPressed(exc.alert_text) from exc
        raise


class DutyPortal:
    def __init__(self, driver: Any, wait: Any, login: Callable, health: Callable,
                 find: Callable[[str], tuple[str, str]], refused: type[Exception]) -> None:
        self._driver, self._wait, self._find = driver, wait, find
        self._login, self._health, self._refused = login, health, refused

    def login(self, username: str, password: str) -> None:
        try:
            self._login(self._driver, self._wait, username, password)
        except self._refused as exc:
            raise DutyRefused(str(exc)) from exc
        self._wait.until(EC.presence_of_element_located(self._find("system_time")))

    def ahead(self, now: Callable[[], datetime]) -> timedelta | None:
        """網頁比電腦快多少；量不到回 None。優先用網頁上顯示的時間，沒有秒數時用網站回應的時間。"""
        def label() -> str:
            return self._driver.find_element(*self._find("system_time")).text

        first = label()
        time.sleep(1.1)
        at, text = now(), label()
        if text == first:                   # 時間不會自己走：是網頁送來那一刻的，不是現在的
            try:
                at = datetime.fromtimestamp(self._driver.execute_script(_RECEIVED) / 1000)
            except (WebDriverException, TypeError, ValueError, OSError):
                logging.debug("[值班打卡] 不知道網頁幾點送來的", exc_info=True)
        shown = web_time(text, at)
        if shown is None:
            at = now()
            try:
                sent = self._driver.execute_script(_SERVER_DATE)
                shown = parsedate_to_datetime(sent).astimezone().replace(tzinfo=None)
            except (WebDriverException, TypeError, ValueError):
                return None
        return shown - at

    def swipes(self) -> list[Swipe]:
        """網頁上現有的打卡紀錄。讀不到會丟例外，絕不當成沒有紀錄。"""
        rows = self._driver.execute_script(_ROWS)
        if not isinstance(rows, list):
            raise WebDriverException("讀不到打卡紀錄")
        found = []
        for day_text, clock, kind in rows:
            day, clock = parse_roc_date_str(day_text.strip()), clock.strip()
            if day is None or not re.fullmatch(r"([01]\d|2[0-3])[0-5]\d", clock):
                raise WebDriverException("打卡紀錄的格式和以前不一樣")
            found.append((datetime(day.year, day.month, day.day, int(clock[:2]), int(clock[2:])), kind.strip()))
        return found

    def leave(self) -> None:
        """離開打卡網頁。停在上面將近一分鐘它就會登出，還跳出訊息擋住下一次登入。"""
        leave_page(self._driver)

    def prepare(self, kind: str) -> None:
        """選好上班或下班，停在按下去之前。"""
        radio = self._wait.until(EC.presence_of_element_located(
            self._find("work_on_radio" if kind == IN else "work_off_radio")))
        self._driver.execute_script("arguments[0].click();", radio)
        if kind == IN:
            self._health(self._driver, self._wait, WebDriverWait(self._driver, 5), self._find)
        self._button = self._wait.until(EC.presence_of_element_located(self._find("execute_button")))

    def press(self) -> str:
        """打卡。回網頁跳出來的訊息，沒有就是空的。"""
        click_to_clock(self._driver, self._button)
        try:
            alert = WebDriverWait(self._driver, 5).until(EC.alert_is_present())
        except TimeoutException:
            return ""
        text = (alert.text or "").strip()
        alert.accept()
        if "閒置" in text:
            raise NotPressed(text)
        return text
