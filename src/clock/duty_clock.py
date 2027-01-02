"""值班定時打卡：照 `duty_plan` 的規則打一個班，打完自動關閉。

不能放寬的規則（和平常的自動打卡一樣）：
  * 按之前先存檔。按了以後不確定有沒有成功時，先重讀網頁紀錄 10 分鐘；讀得到網頁、
    確定沒有這張才再按，同一張最多按 3 次；
  * 讀不到網頁紀錄就不打卡；
  * 時間以打卡網頁的為準：按之前再量一次網頁的時間，還沒到就再等（使用者 2026-12-26）；
  * 按之前重新登入，選好就按，和平常的自動打卡一樣。停在網頁上將近一分鐘，
    它就會說閒置太久而登出，按了也沒有用（使用者 2026-12-23 第一次值班就這樣沒打到）；
  * 帳號密碼不對就停止，不重試；
  * 固定的自動打卡優先，見 `duty_plan.must_wait`。
打卡過程不跳通知（使用者 2026-12-23），07:00 前補不完的組數只寫 log；
帳密不對、按了一直沒有紀錄、下班卡已經不能補的時候才通知。
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timedelta
from pathlib import Path

from cmuh_common.atomic_io import atomic_write_json, safe_load_json, safe_load_json_ex
from cmuh_common.cross_process_claim import exclusive_claim
from cmuh_common.debug_privacy import install_log_secret_filter
from cmuh_common.dpapi_seal import is_sealed, seal_text, unseal_text

from .duty_plan import IN, LEAD, LEAST_REST, LEAST_WORK, OUT, REST, WORK, Duty, Regular, day_text, must_wait, tail
from .duty_portal import DutyPortal, DutyRefused, NotPressed, Swipe
from .trouble import plain

_READY = timedelta(seconds=60)              # 提早多久登入，先看時間差和紀錄
_FRESH = timedelta(seconds=12)              # 提早多久重新登入，選好就按
_UNSURE = timedelta(minutes=10)             # 按了以後找多久的紀錄才當作沒打到
_NEAR = timedelta(minutes=3)                # 紀錄的時間和按下去的時間差這麼多以內，才是這一張
MOST_TRIES = 3
_RETRY = 20.0


def web_clock_text(ahead: timedelta | None) -> str:
    if ahead is None:
        return "量不到打卡網頁的時間，會晚 1 分半打卡，間隔從看到紀錄的時候算"
    seconds = round(ahead.total_seconds())
    return f"打卡網頁比電腦{'快' if seconds > 0 else '慢'} {abs(seconds)} 秒" if seconds else "打卡網頁和電腦時間一樣"


class DutyClock:
    def __init__(self, state_file: Path, session: Callable[[], AbstractContextManager[DutyPortal]],
                 notify: Callable[[str, list[str]], None],
                 regular: Callable[[str, datetime], list[Regular]] = lambda _user, _now: [], changed: Callable[[], None] = lambda: None,
                 now: Callable[[], datetime] = datetime.now, sleep: Callable[[float], None] = time.sleep,
                 last_file: Path | None = None) -> None:
        self._file, self._session, self._notify, self._changed = state_file, session, notify, changed
        self._regular = regular
        self._now, self._sleep = now, sleep
        self._duty: Duty | None = None
        self._password = ""
        self._ahead: timedelta | None = None
        self._said = ""                     # 上一次按下去網頁跳出來的訊息
        self.trouble: tuple[datetime, str] | None = None        # 最近一次沒有成功的時間和原因；成功就清掉
        self._last_file = last_file or state_file.with_name("duty_last.json")
        self.last = self._read_last()       # 上一班的結果：(做到哪裡, 為什麼結束)
        self._guard = threading.RLock()     # 「還開著嗎」到「按下去」之間不能被關掉
        self._wake = threading.Event()
        self._worker: threading.Thread | None = None

    # ── 開、關、重開程式後接著做 ─────────────────────────────────────
    @property
    def duty(self) -> Duty | None:
        return self._duty

    @property
    def free(self) -> bool:
        """可以給別的帳號用了：停掉之後，舊的那條執行緒可能還卡在等瀏覽器。"""
        return self._duty is None and not (self._worker is not None and self._worker.is_alive())

    def check(self, username: str, password: str) -> timedelta | None:
        """登入一次確認帳號，並量網頁和電腦的時間差。不會打卡。"""
        install_log_secret_filter(username)                 # 帳號不寫進紀錄檔
        with self._session() as portal:
            portal.login(username, password)
            portal.swipes()
            return portal.ahead(self._now)

    def start(self, duty: Duty, password: str) -> None:
        with self._guard:
            if self._duty is not None:
                raise RuntimeError("值班定時打卡已經開著")
            self._duty, self._password, self.trouble = duty, password, None
            try:
                self._save()
            except Exception:
                self._duty, self._password = None, ""
                raise
        self._run_in_background(duty)

    def stop(self, why: str = "已經由使用者停止", only: Duty | None = None) -> bool:
        """`only`：現在開著的是這一班才停；已經換成別班時什麼都不做，回 False。"""
        with self._guard:
            duty = self._duty
            if only is not None and duty is not only:
                return False
            self._duty, self._password = None, ""
            self._forget()
            if duty is not None:
                self._keep_last(duty, why)
        self._wake.set()
        self._changed()
        return True

    def resume(self) -> None:
        """程式重新啟動時呼叫；上次開著就接著做。"""
        for _again in range(6):
            data, how = safe_load_json_ex(str(self._file))
            if how != "error":
                break
            self._sleep(1)                  # 防毒、備份鎖住一下子：檔案還在，再讀
        if how == "error":
            logging.error("[值班打卡] 進度檔一直讀不到，沒有接著做")
            self._notify("值班打卡沒有接著做", ["讀不到上次的進度（檔案可能被防毒軟體鎖住）。", "請關掉打卡程式再開一次；還是不行的話，請自己到打卡網頁打卡。"])
            return
        if not data and how != "corrupt":
            return
        data = data or {}                   # 壞掉的檔：下面缺欄位，照「讀不出來」處理
        try:
            password, readable = unseal_text(data["password"])
            duty = Duty.from_dict(data["duty"])
            if not (is_sealed(data["password"]) and readable and password):
                raise ValueError("密碼解不開")
        except (KeyError, TypeError, ValueError):
            logging.exception("[值班打卡] 上次的進度讀不出來")
            self._forget()
            self._notify("值班打卡已停止", ["上次的進度讀不出來，請重新啟動，並到打卡網頁確認紀錄。"])
            return
        self._duty, self._password = duty, password
        self._run_in_background(duty)

    def press_time(self) -> datetime | None:
        """下一張卡，電腦幾點會按。"""
        duty = self._duty
        return None if duty is None or duty.clicked else duty.press_at(self._ahead)

    def _keep_last(self, duty: Duty, why: str) -> None:
        """留下這一班的結果給使用者看；不留密碼，帳號只留末兩碼，好分辨是誰的。"""
        self.last = duty, why
        try:
            atomic_write_json(str(self._last_file), {"why": why, "duty": {**duty.to_dict(), "username": tail(duty.username)}})
        except Exception:                   # 只是給人看的，不能擋住「停止」
            logging.warning("[值班打卡] 這一班的結果存不起來", exc_info=True)

    def _read_last(self) -> tuple[Duty, str] | None:
        try:
            data = safe_load_json(str(self._last_file), default=None)
            return (Duty.from_dict(data["duty"]), str(data["why"])) if data else None
        except (KeyError, TypeError, ValueError):
            logging.warning("[值班打卡] 上一班的結果讀不出來", exc_info=True)
            return None

    def text(self) -> str:
        """給系統列圖示用的一行狀態；沒有開著時是空的。"""
        duty = self._duty
        if duty is None:
            return ""
        kind, due = duty.next()
        number = duty.place(min(duty.done, duty.count - 1))[0]
        return f"值班打卡 {duty.done}/{duty.count} 組" + (f"（第 {number} 段）" if duty.parts else "") + "，" + (
            f"{duty.clicked:%H:%M} 已按{kind}，網頁還沒有紀錄" + (f"（{self._said[:30]}）" if self._said else "")
            if duty.clicked else f"下一張 {self._when(due)} {kind}")

    def _when(self, due: datetime) -> str:
        return f"{due:%H:%M}" if due - self._now() < timedelta(hours=12) else f"{day_text(due)} {due:%H:%M}"

    def _run_in_background(self, duty: Duty) -> None:
        install_log_secret_filter(duty.username)
        self._wake.clear()
        self._changed()
        self._worker = threading.Thread(target=self._run, args=(duty,), name="DutyClock", daemon=True)
        self._worker.start()

    def _run(self, duty: Duty) -> None:
        while self._duty is duty:
            try:
                pause = self.step()
            except DutyRefused:
                self._give_up("帳號或密碼不對", duty)
                return
            except Exception as problem:
                logging.warning("[值班打卡] 這次沒有成功，稍後再試", exc_info=True)
                trouble, pause = (self._now(), plain(problem)), _RETRY
            else:
                trouble = None
            with self._guard:
                if self._duty is not duty:
                    return
                self.trouble = trouble
            self._wake.wait(pause)

    def _log_in(self, portal: DutyPortal, duty: Duty) -> bool:
        """等瀏覽器的時候可能已經停掉、換成別的帳號：帳號和密碼要是同一班的，不然不登入。"""
        with self._guard:
            if self._duty is not duty:
                return False
            password = self._password
        portal.login(duty.username, password)
        return True

    # ── 一步：該打卡就打，回下一步要等幾秒 ───────────────────────────
    def step(self) -> float:
        duty = self._duty
        if duty is None:
            return 0
        if duty.done >= duty.count:         # 打完最後一張、還沒收尾就被關掉：不能再打
            self._finish(duty)
            return 0
        kind, due = duty.next()
        if duty.clicked is not None:
            return self._look_again(duty, kind, due)
        now, press_at = self._now(), duty.press_at(self._ahead)
        at = max(due, self._if_pressed_now())
        if kind == IN and at + WORK > duty.end:
            self._finish(duty)
            return 0
        if now < press_at - _READY:
            return min(30.0, (press_at - _READY - now).total_seconds())
        if must_wait(kind, at, self._regular(duty.username, now)):
            return _RETRY
        with self._session() as portal, exclusive_claim(f"autoclock|{duty.username}|duty") as mine:
            if not mine or must_wait(kind, max(due, self._if_pressed_now()), self._regular(duty.username, self._now())):
                return _RETRY                               # 等別的帳號用完瀏覽器時，可能已經到了固定打卡的時間
            if not self._log_in(portal, duty):
                return 0
            self._measure(portal)
            logging.info("[值班打卡] 準備打 %s 卡（%s）；%s", kind, due.strftime("%H:%M"), web_clock_text(self._ahead))
            swipes = portal.swipes()
            if self._must_not_press(duty, kind, due, swipes):
                return 1
            press_at = duty.press_at(self._ahead)
            if press_at - self._now() > 2 * _READY:         # 網頁慢很多：先放開瀏覽器，晚點再來
                return 30
            if press_at - self._now() > _FRESH:
                portal.leave()
            if not self._wait_until(duty, press_at - _FRESH) or not self._log_in(portal, duty):
                return 0
            swipes = portal.swipes()
            if self._must_not_press(duty, kind, due, swipes):
                return 1
            self._measure(portal)                           # 電腦的時鐘可能剛校正過，前面量的不算數
            press_at = duty.press_at(self._ahead)
            if press_at - self._now() > 2 * _FRESH:         # 在網頁上等太久會被登出：重來
                portal.leave()
                return 1
            portal.prepare(kind)
            if not self._wait_until(duty, press_at):
                return 0
            if kind == IN and self._if_pressed_now() + WORK > duty.end:     # 登入太久，或電腦睡著過
                self._finish(duty)
                return 0
            with self._guard:
                if self._duty is not duty:
                    return 0
                before = duty.expected, duty.before
                duty.clicked = self._now()
                duty.expected = duty.clicked + (self._ahead or timedelta(0))
                duty.before = [at.isoformat() for at, what in swipes if what == kind]
                try:
                    self._save()
                except Exception:
                    duty.clicked, (duty.expected, duty.before) = None, before     # 存不了就不按：重開後會不知道按過
                    raise
            try:
                self._said = portal.press()
            except NotPressed as told:
                logging.warning("[值班打卡] %s 沒有打到，馬上重來：%s", kind, told)
                duty.clicked, (duty.expected, duty.before) = None, before
                self._save_if_open(duty)
                return 1
            logging.info("[值班打卡] 按了 %s；網頁訊息：%s", kind, self._said[:80] or "沒有")
            until = self._now() + timedelta(seconds=20)
            while not self._recorded(duty, kind, portal.swipes()):
                if self._now() >= until:
                    logging.warning("[值班打卡] 按了 %s，還沒看到紀錄；先重讀網頁確認", kind)
                    self._changed()
                    return _RETRY
                self._sleep(2)
        return 1

    def _measure(self, portal: DutyPortal) -> None:
        """量網頁和電腦差多少；這次量不到就沿用上一次的。"""
        ahead = portal.ahead(self._now)
        self._ahead = self._ahead if ahead is None else ahead

    def _if_pressed_now(self) -> datetime:
        """現在打的話，網頁上大約是幾點。"""
        return self._now() + (-LEAD if self._ahead is None else self._ahead)       # 量到剛好 0 也是量到

    def _wait_until(self, duty: Duty, when: datetime) -> bool:
        """等到 `when`；中途被關掉就回 False。"""
        while (left := (when - self._now()).total_seconds()) > 0:
            if self._duty is not duty:
                return False
            self._sleep(min(0.2, left))
        return True

    def _must_not_press(self, duty: Duty, kind: str, due: datetime, swipes: list[Swipe]) -> bool:
        """按之前先看網頁上最新的紀錄。"""
        if duty.tries and self._recorded(duty, kind, swipes):
            return True                                     # 上次按的那張，紀錄晚了很久才出現
        if made := self._made_by_hand(duty, kind, due, swipes):
            logging.info("[值班打卡] 網頁上已經有 %s 的 %s，不再打一次", made.strftime("%H:%M"), kind)
            latest_press = made + timedelta(seconds=59) + LEAD              # 不知道是幾秒按的，算最晚
            self._done(duty, kind, made, min(latest_press, self._now()), by_hand=True)
            return True
        if kind == OUT:
            # 又上了別的班：現在打會變成那一班的下班。這一班還沒結束時，半小時內的是同一張按了兩次
            after = duty.last_in + (LEAST_REST if self._now() <= duty.end else timedelta(0)) if duty.last_in else duty.end
            if later := [at for at, what in swipes if what == IN and at > after]:
                duty.newer_in = max(later)
                self._give_up(f"補打下班之前，{duty.newer_in:%H:%M} 已經有新的上班紀錄", duty)
                return True
            again = max((at for at, what in swipes if what == IN and duty.last_in and at > duty.last_in), default=None)
            if again is None or again + WORK <= due:
                return False
            duty.earliest = again + WORK                    # 同一張上班記了兩次：從後面那一次算
            self._save_if_open(duty)
            logging.info("[值班打卡] %s 又有一筆上班，下班延到 %s", again.strftime("%H:%M"), duty.earliest.strftime("%H:%M"))
            return True
        last_out = max((at for at, what in swipes if what == OUT), default=None)
        if last_out is None or last_out + REST <= due:
            return False
        duty.earliest = last_out + REST
        self._save_if_open(duty)
        logging.info("[值班打卡] 上次下班是 %s，延到 %s 再打上班",
                     last_out.strftime("%H:%M"), duty.earliest.strftime("%H:%M"))
        self._changed()
        return True

    def _made_by_hand(self, duty: Duty, kind: str, due: datetime, swipes: list[Swipe]) -> datetime | None:
        """使用者自己先打了這一張；再打就會重複。"""
        if kind == OUT:
            if (last_in := duty.last_in) is None:
                return None
            made = min((at for at, what in swipes if what == OUT and at > last_in), default=None)
            # 值班結束以後才自己打的下班也算；中間又有上班的，是別的班的下班
            return None if made is None or made > duty.end and any(what == IN and last_in < at < made for at, what in swipes) else made
        after = due if due == duty.start else due - (REST - LEAST_REST)      # 自己打的剛好滿 30 分鐘也算
        return min((at for at, what in swipes if what == IN and after <= at <= duty.end - WORK), default=None)

    def _look_again(self, duty: Duty, kind: str, due: datetime) -> float:
        """按過了、還不確定：重讀紀錄。讀不到網頁就一直等，不會因此再按。"""
        assert duty.clicked is not None
        with self._session() as portal:
            if not self._log_in(portal, duty):
                return 0
            if self._recorded(duty, kind, portal.swipes()):
                return 1
        if self._duty is duty and self._now() - duty.clicked > _UNSURE:
            if duty.tries + 1 >= MOST_TRIES:
                self._give_up(f"{due:%H:%M} 的{kind}按了 {MOST_TRIES} 次，網頁上都沒有紀錄", duty)
                return 0
            logging.warning("[值班打卡] 確定沒有 %s 的紀錄，再打一次", kind)
            duty.clicked, duty.tries = None, duty.tries + 1
            self._save_if_open(duty)
            return 1
        return 60

    def _recorded(self, duty: Duty, kind: str, swipes: list[Swipe]) -> bool:
        """網頁上有沒有剛才按的那一張；時間差太多的是別的打卡，不算。

        上班例外：沒打到、使用者自己去網頁補打的，也算這一張，不會再打第二張。"""
        if duty.expected is None:
            return False
        latest = duty.end if kind == IN else duty.expected + _NEAR
        new = [at for at, what in swipes if what == kind and at.isoformat() not in duty.before
               and duty.expected - _NEAR <= at <= latest]
        if not new:
            return False
        self._done(duty, kind, min(new), duty.clicked, by_hand=min(new) > duty.expected + _NEAR)
        return True

    def _done(self, duty: Duty, kind: str, recorded: datetime, pressed: datetime | None, by_hand: bool = False) -> None:
        """網頁上有紀錄了。下一張卡從網頁記錄的時間往後算。"""
        with self._guard:
            duty.clicked, duty.expected, duty.before, duty.tries = None, None, [], 0
            duty.pressed, duty.earliest, self._said = pressed, None, ""
            duty.seen = self._now()
            before = duty.last_in if kind == OUT else duty.last_out
            duty.cards.append([recorded.isoformat(), "hand" if by_hand else ""])
            if kind == IN:
                duty.last_in = recorded
            else:
                duty.last_out, duty.done = recorded, duty.done + 1
            self._save_if_open(duty)
        logging.info("[值班打卡] %s 已記錄 %s（第 %d 次）", kind, recorded.strftime("%H:%M"),
                     duty.done + (kind == IN))
        least = LEAST_WORK if kind == OUT else LEAST_REST
        if before is not None and recorded - before < least:
            self._notify("值班打卡請確認", [
                f"{recorded:%H:%M} 的{kind}離 {before:%H:%M} 的{IN if kind == OUT else OUT}不到 {least.seconds // 60} 分鐘，這一組可能不算。",
                f"程式不會重複打{kind}，會照時間繼續打下一張。"])
        if self._duty is not duty:                          # 按下去之後使用者關掉了
            if self.last and self.last[0] is duty:
                self._keep_last(duty, self.last[1])         # 存下來的結果還寫著「沒有看到紀錄」
            return
        if duty.done >= duty.count:
            self._finish(duty)
        else:
            self._changed()

    # ── 結束 ─────────────────────────────────────────────────────────
    def _finish(self, duty: Duty) -> None:
        """全部打完，或再打一組就會超過 07:00。"""
        if self._duty is duty:
            logging.info("[值班打卡] 結束，完成 %d/%d 組", duty.done, duty.count)
            self.stop("全部打完" if duty.done >= duty.count else f"{duty.end:%H:%M} 以前來不及再打一組", only=duty)

    def _give_up(self, why: str, duty: Duty | None = None) -> None:
        duty = duty or self._duty
        if duty is None or not self.stop(why, only=duty):
            return
        lines = [f"{why}。", f"已完成 {duty.done} 組，後面不會再打。"]
        if duty.clicked is not None:
            lines.append(f"{duty.next()[1]:%H:%M} 的{duty.next()[0]}已經按了，不確定有沒有成功。")
        elif duty.newer_in is not None and duty.last_in is not None:
            lines.append(f"{duty.last_in:%H:%M} 的上班沒有下班紀錄。現在不要打下班，會變成新那一班的下班；請用補登的方式處理。")
        elif duty.waiting_out and duty.last_in is not None:
            lines.append(f"{duty.last_in:%H:%M} 的上班還沒有下班紀錄，請自己打下班卡。")
        if self._said and (duty.clicked is not None or duty.tries):
            lines.append(f"網頁最後說：「{self._said[:60]}」")
        logging.error("[值班打卡] 停止：%s", why)
        self._notify("值班打卡已停止，請到打卡網頁確認", lines)

    def _save_if_open(self, duty: Duty) -> None:
        with self._guard:
            if self._duty is duty:
                self._save()

    def _save(self) -> None:
        assert self._duty is not None
        atomic_write_json(str(self._file), {"password": seal_text(self._password), "duty": self._duty.to_dict()})

    def _forget(self) -> None:
        """帳號密碼只留到這一班結束。"""
        try:
            self._file.unlink(missing_ok=True)
        except OSError:                     # 刪不掉就清空，否則重開程式又會自己打起來
            logging.warning("[值班打卡] 進度檔刪不掉，改成清空", exc_info=True)
            atomic_write_json(str(self._file), {})
