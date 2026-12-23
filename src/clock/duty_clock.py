"""值班定時打卡：照 `duty_plan` 的規則打一個班，打完自動關閉。

不能放寬的規則（和平常的自動打卡一樣）：
  * 按之前先存檔。按了以後不確定有沒有成功時，先重讀網頁紀錄 10 分鐘；讀得到網頁、
    確定沒有這張才再按，同一張最多按 3 次；
  * 讀不到網頁紀錄就不打卡；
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

from cmuh_common.atomic_io import atomic_write_json, safe_load_json
from cmuh_common.cross_process_claim import exclusive_claim
from cmuh_common.debug_privacy import install_log_secret_filter
from cmuh_common.dpapi_seal import is_sealed, seal_text, unseal_text

from .duty_plan import IN, LEAD, OUT, REST, WORK, Duty, Regular, day_text, must_wait
from .duty_portal import DutyPortal, DutyRefused, Swipe

_READY = timedelta(seconds=60)              # 提早多久登入，時間一到就能按
_UNSURE = timedelta(minutes=10)             # 按了以後找多久的紀錄才當作沒打到
_NEAR = timedelta(minutes=3)                # 紀錄的時間和按下去的時間差這麼多以內，才是這一張
_MOST_TRIES = 3
_RETRY = 20.0


def web_clock_text(ahead: timedelta | None) -> str:
    if ahead is None:
        return "量不到打卡網頁的時間，會用電腦時間晚 1 分鐘打卡"
    seconds = round(ahead.total_seconds())
    return f"打卡網頁比電腦{'快' if seconds > 0 else '慢'} {abs(seconds)} 秒" if seconds else "打卡網頁和電腦時間一樣"


class DutyClock:
    def __init__(self, state_file: Path, session: Callable[[], AbstractContextManager[DutyPortal]],
                 notify: Callable[[str, list[str]], None],
                 regular: Callable[[str, datetime], list[Regular]] = lambda _user, _now: [], changed: Callable[[], None] = lambda: None,
                 now: Callable[[], datetime] = datetime.now, sleep: Callable[[float], None] = time.sleep) -> None:
        self._file, self._session, self._notify, self._changed = state_file, session, notify, changed
        self._regular = regular
        self._now, self._sleep = now, sleep
        self._duty: Duty | None = None
        self._password = ""
        self._ahead: timedelta | None = None
        self._guard = threading.RLock()     # 「還開著嗎」到「按下去」之間不能被關掉
        self._wake = threading.Event()

    # ── 開、關、重開程式後接著做 ─────────────────────────────────────
    @property
    def duty(self) -> Duty | None:
        return self._duty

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
            self._duty, self._password = duty, password
            try:
                self._save()
            except Exception:
                self._duty, self._password = None, ""
                raise
        self._run_in_background(duty)

    def stop(self) -> None:
        with self._guard:
            self._duty, self._password = None, ""
            self._forget()
        self._wake.set()
        self._changed()

    def resume(self) -> None:
        """程式重新啟動時呼叫；上次開著就接著做。"""
        data = safe_load_json(str(self._file), default=None)
        if not data:
            return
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

    def text(self) -> str:
        """給系統列圖示用的一行狀態；沒有開著時是空的。"""
        duty = self._duty
        if duty is None:
            return ""
        kind, due = duty.next()
        return f"值班打卡 {duty.done}/{duty.count} 組，" + ("確認紀錄中" if duty.clicked else f"下一張 {self._when(due)} {kind}")

    def _when(self, due: datetime) -> str:
        return f"{due:%H:%M}" if due - self._now() < timedelta(hours=12) else f"{day_text(due)} {due:%H:%M}"

    def _run_in_background(self, duty: Duty) -> None:
        install_log_secret_filter(duty.username)
        self._wake.clear()
        self._changed()
        threading.Thread(target=self._run, args=(duty,), name="DutyClock", daemon=True).start()

    def _run(self, duty: Duty) -> None:
        while self._duty is duty:
            try:
                pause = self.step()
            except DutyRefused:
                self._give_up("帳號或密碼不對")
                return
            except Exception:
                logging.warning("[值班打卡] 這次沒有成功，稍後再試", exc_info=True)
                pause = _RETRY
            if self._duty is duty:
                self._wake.wait(pause)

    # ── 一步：該打卡就打，回下一步要等幾秒 ───────────────────────────
    def step(self) -> float:
        duty = self._duty
        if duty is None:
            return 0
        kind, due = duty.next()
        if duty.clicked is not None:
            return self._look_again(duty, kind, due)
        now, press_at = self._now(), duty.press_at(self._ahead)
        at = max(due, now + (self._ahead or -LEAD))         # 現在打的話，網頁上大約是幾點
        if kind == IN and at + WORK > duty.end:
            self._finish(duty)
            return 0
        if now < press_at - _READY:
            return min(30.0, (press_at - _READY - now).total_seconds())
        if must_wait(kind, at, self._regular(duty.username, now)):
            return _RETRY
        with self._session() as portal, exclusive_claim(f"autoclock|{duty.username}|duty") as mine:
            if not mine:
                return _RETRY
            portal.login(duty.username, self._password)
            self._ahead = portal.ahead(self._now)
            logging.info("[值班打卡] 準備打 %s 卡（%s）；%s", kind, due.strftime("%H:%M"), web_clock_text(self._ahead))
            swipes = portal.swipes()
            if self._must_not_press(duty, kind, due, swipes):
                return 1
            press_at = duty.press_at(self._ahead)
            if press_at - self._now() > 2 * _READY:         # 網頁慢很多：先放開瀏覽器，晚點再來
                return 30
            portal.prepare(kind)
            while (left := (press_at - self._now()).total_seconds()) > 0:
                if self._duty is not duty:
                    return 0
                self._sleep(min(0.2, left))
            with self._guard:
                if self._duty is not duty:
                    return 0
                duty.clicked = self._now()
                duty.expected = duty.clicked + (self._ahead or timedelta(0))
                duty.before = [at.isoformat() for at, what in swipes if what == kind]
                try:
                    self._save()
                except Exception:
                    duty.clicked, duty.expected, duty.before = None, None, []    # 存不了就不按：重開後會不知道按過
                    raise
            said = portal.press()
            if said:
                logging.info("[值班打卡] 網頁訊息：%s", said[:80])
            until = self._now() + timedelta(seconds=20)
            while not self._recorded(duty, kind, portal.swipes()):
                if self._now() >= until:
                    logging.warning("[值班打卡] 按了 %s，還沒看到紀錄；先重讀網頁確認", kind)
                    return _RETRY
                self._sleep(2)
        return 1

    def _must_not_press(self, duty: Duty, kind: str, due: datetime, swipes: list[Swipe]) -> bool:
        """按之前先看網頁上最新的紀錄。"""
        if duty.tries and self._recorded(duty, kind, swipes):
            return True                                     # 上次按的那張，紀錄晚了很久才出現
        if kind == OUT:
            later = [at for at, what in swipes if what == IN and duty.last_in is not None and at > duty.last_in]
            if later and self._now() > duty.end:            # 這一班早就結束，又上了別的班：現在打會變成那一班的下班
                self._give_up(f"補打下班之前，{max(later):%H:%M} 已經有新的上班紀錄")
                return True
            return False
        last_out = max((at for at, what in swipes if what == OUT), default=None)
        if last_out is None or last_out + REST <= due:
            return False
        duty.earliest = last_out + REST
        self._save_if_open(duty)
        logging.info("[值班打卡] 上次下班是 %s，延到 %s 再打上班",
                     last_out.strftime("%H:%M"), duty.earliest.strftime("%H:%M"))
        self._changed()
        return True

    def _look_again(self, duty: Duty, kind: str, due: datetime) -> float:
        """按過了、還不確定：重讀紀錄。讀不到網頁就一直等，不會因此再按。"""
        assert duty.clicked is not None
        with self._session() as portal:
            portal.login(duty.username, self._password)
            if self._recorded(duty, kind, portal.swipes()):
                return 1
        if self._duty is duty and self._now() - duty.clicked > _UNSURE:
            if duty.tries + 1 >= _MOST_TRIES:
                self._give_up(f"{due:%H:%M} 的{kind}按了 {_MOST_TRIES} 次，網頁上都沒有紀錄")
                return 0
            logging.warning("[值班打卡] 確定沒有 %s 的紀錄，再打一次", kind)
            duty.clicked, duty.tries = None, duty.tries + 1
            self._save_if_open(duty)
            return 1
        return 60

    def _recorded(self, duty: Duty, kind: str, swipes: list[Swipe]) -> bool:
        """網頁上有沒有剛才按的那一張；時間差太多的是別的打卡，不算。"""
        new = [at for at, what in swipes if what == kind and at.isoformat() not in duty.before
               and duty.expected is not None and abs(at - duty.expected) <= _NEAR]
        if not new:
            return False
        self._done(duty, kind, min(new), duty.clicked)
        return True

    def _done(self, duty: Duty, kind: str, recorded: datetime, pressed: datetime | None) -> None:
        """網頁上有紀錄了。下一張卡從網頁記錄的時間往後算。"""
        with self._guard:
            duty.clicked, duty.expected, duty.before, duty.tries = None, None, [], 0
            duty.pressed, duty.earliest = pressed, None
            if kind == IN:
                duty.last_in = recorded
            else:
                duty.last_out, duty.done = recorded, duty.done + 1
            self._save_if_open(duty)
        logging.info("[值班打卡] %s 已記錄 %s（第 %d 次）", kind, recorded.strftime("%H:%M"),
                     duty.done + (kind == IN))
        if self._duty is not duty:                          # 按下去之後使用者關掉了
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
            self.stop()

    def _give_up(self, why: str) -> None:
        duty = self._duty
        if duty is None:
            return
        self.stop()
        lines = [f"{why}。", f"已完成 {duty.done} 組，後面不會再打。"]
        if duty.clicked is not None:
            lines.append(f"{duty.next()[1]:%H:%M} 的{duty.next()[0]}已經按了，不確定有沒有成功。")
        elif duty.waiting_out and duty.last_in is not None:
            lines.append(f"{duty.last_in:%H:%M} 的上班還沒有下班紀錄，請自己打下班卡。")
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
