# -*- coding: utf-8 -*-
"""chromedriver 清理:列舉子行程失敗、某個行程砍不掉時,其他該砍的仍要砍。

全部用假行程;不列舉也不結束這台電腦上的任何真實行程。
"""
import logging
import os
import sys

import psutil
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import autoclock  # noqa: E402
from cmuh_common import driver_cleanup, program_launcher  # noqa: E402

DEAD_PARENT = 999_999


class FakeProc:
    def __init__(self, pid, *, ppid=DEAD_PARENT, name="chromedriver.exe",
                 children=(), list_error=None, kill_error=None):
        self.pid, self.killed = pid, False
        self.info = {"pid": pid, "name": name}
        self._parent = ppid
        self._children, self._list_error, self._kill_error = (
            children, list_error, kill_error)

    def ppid(self):
        assert "chromedriver" in self.info["name"], "每個程式都問父程式要好幾秒，只能問 chromedriver"
        return self._parent

    def children(self, recursive=False):
        assert recursive, "要連孫行程(Chrome renderer)一起列"
        assert not self.killed, "主行程死後就查不到子行程,必須先列再砍"
        if self._list_error is not None:
            raise self._list_error
        return list(self._children)

    def kill(self):
        if self._kill_error is not None:
            raise self._kill_error
        self.killed = True


@pytest.fixture
def processes(monkeypatch):
    """讓 psutil 只看得到指定的假行程;DEAD_PARENT 不存在,其他 PID 都還活著。"""
    def install(*procs):
        monkeypatch.setattr(psutil, "process_iter", lambda _attrs=None: iter(procs))
        monkeypatch.setattr(psutil, "pids", lambda: [os.getpid(), 77])
        monkeypatch.setattr(psutil, "pid_exists", lambda pid: pid != DEAD_PARENT)
    return install


def _release():
    pool = autoclock._persistent_driver_pool
    with pool["lock"]:
        saved = pool["driver"]
    try:
        autoclock._release_persistent_clock_driver()
    finally:
        with pool["lock"]:
            pool["driver"] = saved


CLEANERS = [
    pytest.param(_release, os.getpid(), id="autoclock-exit"),
    pytest.param(autoclock._cleanup_orphan_chromedrivers_at_startup, DEAD_PARENT,
                 id="autoclock-startup"),
    pytest.param(program_launcher.kill_orphan_chromedriver, DEAD_PARENT,
                 id="main-exit-orphan"),
    pytest.param(program_launcher.kill_orphan_chromedriver, os.getpid(),
                 id="main-exit-own"),
]


@pytest.mark.parametrize("error", [
    OSError("listing failed"), psutil.AccessDenied(1)], ids=["oserror", "denied"])
@pytest.mark.parametrize("clean, ppid", CLEANERS)
def test_listing_children_fails_but_every_driver_is_killed(processes, clean, ppid, error):
    first = FakeProc(1, ppid=ppid, list_error=error)
    child = FakeProc(3, ppid=2, name="chrome.exe")
    second = FakeProc(2, ppid=ppid, children=(child,))
    processes(first, second)
    clean()
    assert first.killed and second.killed and child.killed


@pytest.mark.parametrize("clean, ppid", CLEANERS)
def test_one_unkillable_process_does_not_save_the_others(processes, clean, ppid):
    stuck_child = FakeProc(3, kill_error=OSError("denied"))
    child = FakeProc(4)
    first = FakeProc(1, ppid=ppid, children=(stuck_child, child),
                     kill_error=OSError("denied"))
    second = FakeProc(2, ppid=ppid)
    processes(first, second)
    clean()
    assert child.killed and second.killed


@pytest.mark.parametrize("clean, ppid", CLEANERS)
def test_other_programs_are_left_alone(processes, clean, ppid):
    someone_elses = FakeProc(1, ppid=77)
    not_a_driver = FakeProc(2, ppid=ppid, name="chrome.exe")
    processes(someone_elses, not_a_driver)
    clean()
    assert not someone_elses.killed and not not_a_driver.killed


def test_startup_log_only_claims_what_was_really_killed(processes, caplog):
    processes(FakeProc(11, kill_error=psutil.AccessDenied(11)), FakeProc(12))
    with caplog.at_level(logging.INFO):
        autoclock._cleanup_orphan_chromedrivers_at_startup()
    claimed = [r.getMessage() for r in caplog.records if "啟動清掃孤兒" in r.getMessage()]
    assert len(claimed) == 1 and "pid=12" in claimed[0]


def test_failure_is_visible_but_an_already_gone_process_is_not_an_alarm(caplog):
    with caplog.at_level(logging.WARNING):
        gone = psutil.NoSuchProcess(21)
        assert driver_cleanup.kill_driver_tree(
            FakeProc(21, list_error=gone, kill_error=gone)) is False
        assert not caplog.records
        assert driver_cleanup.kill_driver_tree(
            FakeProc(22, kill_error=psutil.AccessDenied(22))) is False
    assert "pid=22" in caplog.text
